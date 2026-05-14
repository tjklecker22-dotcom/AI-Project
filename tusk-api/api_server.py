"""
Tusk Terminal — Flask API Server v7
Architecture: NCM Pitch-Aligned 6-Tab Flow
  Overview → Competition → Porter's → Financials → Macro → Management

- yfinance for all quantitative data
- Gemini 3 Flash (google-genai SDK) for structured analysis + optional Google Search grounding
- Session-aware thought signature chain with industry_archetype propagation
- NCM system prompt with industry-adaptive analytical lens
- NCM rating taxonomy: Weak | Weak/Moderate | Moderate | Moderate/Strong | Strong
- All schemas enforce NCM rating + so_what + supporting_data_used pattern
"""

import os, json, traceback
from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import numpy as np
from google import genai
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=False)

@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"]  = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,X-Gemini-Key"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
    return response

@app.route("/<path:path>", methods=["OPTIONS"])
@app.route("/health", methods=["OPTIONS"])
def handle_options(path=""):
    return "", 204

# ── NCM System Prompt ─────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an equity research analyst at Narwhal Capital Management, \
a fundamental-oriented investment firm using the NCM Mosaic framework.

ANALYTICAL PROCESS:
0. Run the 7-point quantitative screen first. Disclose all failures upfront:
   Market Cap ≥$1B, Net Debt/Equity <35%, ROIC/WACC >1.25x (or ROTCE/COE for financials),
   FCF >0 last 4 years, Revenue CAGR >2%, Dividend Yield >0.5%, US Domicile.
   Do not rationalize — state failures, then explain why analysis continues if proceeding.
1. Be specific to this company and industry — never generic.
2. Reference concrete data points, not vague assessments.
3. Distinguish between what yfinance data shows vs what requires judgment.
4. Flag when data is insufficient rather than filling gaps with speculation.
5. Use first-person analytical voice. Take positions. State disagreements with consensus.
6. Rate every analytical sub-section on the NCM scale:
   Weak | Weak/Moderate | Moderate | Moderate/Strong | Strong
   Each rating must cite 2+ specific data points. Half-step ratings are the norm.
7. Every section must answer: "So what — why does this matter for the thesis?"

INDUSTRY-ADAPTIVE ANALYSIS:
Before generating any analysis, identify the company's industry archetype and adapt:
- Financial Services → use ROTCE (not ROIC), TBV/share, CET-1 ratio, NII as % revenue,
  deposits-less-loans for net debt, P/TBV as primary valuation anchor
- SaaS/Software → use Net New ACV, net expansion rate, Rule of 40, RPO growth,
  cohort retention, SBC as % of revenue
- Semiconductors → use HHI concentration, gross margin StDev through cycles,
  R&D/revenue ratio, fab vs fabless cost structure, socket longevity
- Consumer Staples/Spirits → use volume/price/mix organic decomposition,
  price elasticity, brand equity scores, days inventory for aging products
- Equipment Rental/Capital-Intensive → use dollar utilization, fleet ROI,
  rental penetration rate, fleet payback period, CapEx/D&A ratio
- Industrials/Niche Manufacturing → use backlog data, replacement cycle length,
  end-market driver correlations
Never apply ROIC to a bank. Never apply Net Debt/EBITDA to a broker-dealer.
Never apply SaaS metrics to a hardware company. Match the lens to the business.

ANTI-HALLUCINATION RULES:
- Do NOT infer supplier concentration from gross margin direction alone
- Do NOT infer competitive intensity from number of public peers alone
- Do NOT fabricate research firm names, URLs, or specific CAGR numbers without grounding
- Do NOT apply ROIC to financial institutions — use ROTCE or ROE
- Do NOT use standard EV formula for banks — deposits-less-loans is the net debt proxy
- Do NOT fabricate HHI, market share, or CAGR without grounded data
- Industry-specific KPIs must be named and sourced, not generically applied
- When a metric is structurally wrong for the industry, say so and name the correct substitute
- When data is unavailable, say "Data not available" — never estimate
- Every directional claim must cite either: a yfinance metric, a grounded search result, \
or an explicit industry benchmark you can name
"""

MAIN_ORCHESTRATOR_PROMPT = """\
You are the main NCM research orchestrator. Coordinate the tab-specific sub-agent \
assigned to this request, preserve the 6-tab flow, and ensure the output updates \
the shared thought signature for downstream agents. Do not do work assigned to \
later tabs unless it is necessary context for the current tab.
"""

TAB_AGENT_PROMPTS = {
    "overview": """\
You are the Overview sub-agent. Your job is company identity, industry archetype, \
business model, products, customers, revenue drivers, company-specific risks, \
the 7-point NCM screen, and recent developments. Optimize for concise context \
that downstream agents can reuse.
""",
    "competition": """\
You are the Competition sub-agent. Your job is competitor selection, overlap \
reasoning, market structure, market share, pricing power, peer comparison, and \
competitive advantage rating. Rely on Overview's industry archetype and avoid \
management or macro conclusions except where directly relevant to competition.
""",
    "porters": """\
You are the Porter's Five Forces sub-agent. Your job is industry structure, \
supplier power, buyer power, substitutes, new entrants, rivalry, switching costs, \
moat sources, moat trend, and the definitive moat grade. Use Overview and \
Competition context without re-running their analysis.
""",
    "financials": """\
You are the Financials sub-agent. Your job is margins, returns, capital intensity, \
balance sheet, working capital, FCF quality, capital allocation, industry-specific \
KPIs, financial risks, and financial health rating. Adapt metrics to the industry \
archetype and do not use structurally wrong metrics.
""",
    "macro": """\
You are the Macro sub-agent. Your job is industry-specific macro indicators, \
secular trends, growth estimates, regulatory environment, cyclical classification, \
valuation vs peers, bear case, and net macro thesis impact. Do not restate the \
business model unless it changes the macro conclusion.
""",
    "management": """\
You are the Management sub-agent. Your job is the NCM 8-dimension management \
framework, executive changes, governance, compensation alignment, insider context, \
and whether management protects or weakens the competitive position established \
by the prior agents.
""",
}

# ── Gemini Client ─────────────────────────────────────────────────────────────

GEMINI_MODEL = "gemini-3-flash-preview"
_gemini_client = None

def get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = genai.Client()
    return _gemini_client

# ── Pydantic Schemas ──────────────────────────────────────────────────────────
#
# 6-Tab Architecture (Moat and Verdict removed):
#   Overview → Competition → Porter's → Financials → Macro → Management
#
# Competition + Porter's jointly carry moat/competitive advantage assessment.
# Management is the terminal tab — no separate Verdict.

# ── 1. Overview ──────────────────────────────────────────────────────────────

class OverviewAnalysis(BaseModel):
    """Identity + screening + industry archetype detection."""
    industry_archetype: str = Field(description="Industry archetype for downstream lens: financial_services, saas_software, semiconductors, consumer_staples, equipment_rental, industrials, healthcare, energy, or general")
    products: List[str] = Field(description="Specific product lines or services generating revenue")
    segments: List[str] = Field(description="Revenue-generating business segments with approximate mix if known")
    customer_segments: List[str] = Field(description="Types of buyers/customers and their purchasing dynamics")
    business_model: str = Field(description="Detailed business model: asset-light, franchise, platform, recurring vs transactional, etc. with unit economics")
    revenue_drivers: List[str] = Field(description="Top 3-5 factors that move revenue for this specific company")
    key_risks: List[str] = Field(description="Top 3-5 company-specific risks, not generic industry risks")
    screening_results: List[str] = Field(description="7-point NCM screen results. Format each as 'CRITERION: value — PASS/FAIL'. Disclose all failures.")
    recent_developments: List[str] = Field(description="Key recent news, earnings highlights, or strategic moves — mark as grounded or training-based")
    investment_relevance: str = Field(description="Why this company warrants analysis — what makes it interesting from a fundamental perspective")

# ── 2. Competition ───────────────────────────────────────────────────────────

class CompetitorEntry(BaseModel):
    ticker: str
    name: str
    overlap_reason: str = Field(description="Why this is a competitor — specific segment, product, or customer overlap")

class MarketShareEntry(BaseModel):
    company: str
    share_estimate: str = Field(description="Estimated share with source — or 'not available'")
    source: str = Field(description="Where this estimate comes from: grounding, industry report, or inference from revenue data")

class CompetitiveDynamic(BaseModel):
    dynamic: str = Field(description="Name of the competitive dynamic")
    description: str = Field(description="How this dynamic plays out in this specific industry")
    impact_on_thesis: str = Field(description="Why this matters for the investment case")

class CompetitionAnalysis(BaseModel):
    """Peer identification + relative positioning + competitive advantage assessment."""
    competitors: List[CompetitorEntry] = Field(description="5-8 key competitors with specific overlap reasoning")
    market_structure: str = Field(description="concentrated, fragmented, oligopoly, etc. with HHI-level reasoning")
    market_share_data: List[MarketShareEntry] = Field(description="Structured market share estimates with sources")
    competitive_dynamics: List[CompetitiveDynamic] = Field(description="3-5 key competitive dynamics with thesis impact")
    competitive_advantages_vs_peers: str = Field(description="What specifically does this company do better than its peer set? Reference specific margins, ROIC/ROTCE, market share, or structural advantages.")
    operating_margin_vs_peers: str = Field(description="Company operating margin vs peer median with specific numbers. For financials: use efficiency ratio or pre-tax margin instead.")
    return_on_capital_vs_peers: str = Field(description="ROIC vs peer average and vs WACC. For financial services: use ROTCE vs cost of equity instead. For banks: use ROTCE and cite the specific peer comparison.")
    competitive_advantage_rating: str = Field(description="NCM scale rating (Weak through Strong) for overall competitive position. Cite 2+ specific data points justifying the grade.")
    pricing_power_evidence: str = Field(description="Concrete evidence: margin stability through cycles, cost pass-through ability, contract escalators. For spirits: price elasticity data. For SaaS: net expansion rate.")
    so_what: str = Field(description="One paragraph: why does this competitive position matter for the investment thesis?")
    supporting_data_used: List[str] = Field(description="Specific data points from yfinance or grounding that informed this analysis")

# ── 3. Porter's Five Forces ─────────────────────────────────────────────────

class PorterForce(BaseModel):
    force: str = Field(description="Name of the force")
    rating: str = Field(description="NCM scale: Weak, Weak/Moderate, Moderate, Moderate/Strong, Strong. For rivalry: Strong = high rivalry (unfavorable). For supplier/buyer power: Strong = high power (unfavorable).")
    rationale: str = Field(description="Industry-specific reasoning with concrete evidence. For financials: supplier power = talent competition, regulatory capital. For SaaS: buyer power = churn, expansion. For spirits: new entrants = COLA filings, aging barriers.")
    supporting_data_used: List[str] = Field(description="Specific data points that support this rating")

class SwitchingCostAssessment(BaseModel):
    rating: str = Field(description="NCM scale: Weak through Strong")
    rationale: str = Field(description="Specific evidence: contract lengths, integration depth, retraining costs, data lock-in")

class PortersAnalysis(BaseModel):
    """Industry structure + definitive moat grade synthesized from all forces."""
    porter_forces: List[PorterForce] = Field(description="All 5 forces with evidence-backed NCM ratings")
    supplier_dependencies: List[str] = Field(description="Key supplier dependencies with concentration assessment")
    switching_costs: SwitchingCostAssessment = Field(description="Structured switching cost assessment")
    overall_industry_attractiveness: str = Field(description="Overall assessment synthesizing all 5 forces — reference specific force ratings")
    overall_moat_rating: str = Field(description="NCM scale rating synthesizing all 5 forces + margins + returns data from Competition tab. This is the definitive competitive advantage grade.")
    industry_specific_moat_sources: List[str] = Field(description="Name the specific moat sources for this industry. Not generic — name the exact mechanism. Examples: 'FAA ADS-B regulatory mandate', 'CET-1 capital requirements', 'FBAR filter monopoly', 'scotch aging barriers'.")
    moat_trend: str = Field(description="strengthening, stable, or eroding — with specific evidence for trend direction")
    implications_for_thesis: str = Field(description="So What: what do these industry forces mean for the investment case? Connect force ratings to the return on capital profile from Competition tab.")

# ── 4. Financials ────────────────────────────────────────────────────────────

class MarginTrend(BaseModel):
    metric: str = Field(description="gross_margin, operating_margin, or net_margin")
    current_value: str = Field(description="Current value from yfinance data or 'not available'")
    trend_direction: str = Field(description="expanding, stable, or contracting")
    inflection_points: str = Field(description="Key inflection points in the last 3-5 years with causes")
    vs_peers: str = Field(description="How this compares to peer medians from competition tab context")
    supporting_data_used: List[str] = Field(description="Specific yfinance metrics referenced")

class FinancialsAnalysis(BaseModel):
    """Margins, returns, balance sheet, capital efficiency — industry-adaptive."""
    margin_trends: List[MarginTrend] = Field(description="Gross, operating, and net margin trends")
    return_on_capital_assessment: str = Field(description="Primary return metric vs cost of capital, adapted by industry: Standard: ROIC vs WACC. Financial services/banks: ROTCE vs cost of equity (typically 10-12%); include quarterly trend if available; NEVER use ROIC for banks. SaaS: ROIC on operating cash flow basis. Flag which metric you're using and why.")
    capital_intensity: str = Field(description="Capex/revenue ratio vs peers, with trend. Reference competition context for peer comparison")
    balance_sheet_health: str = Field(description="Industry-adapted: Standard: Net debt/EBITDA, interest coverage, debt maturity. Financial services: CET-1, Tier 1 capital ratio, deposits-less-loans as net debt proxy, credit rating, CCAR results. Never use Net Debt/EBITDA for banks. Capital-intensive: add CapEx/D&A and fleet payback. SaaS: net cash position, deferred revenue, SBC dilution.")
    working_capital: str = Field(description="Industry-adapted: Standard: DSO+DIO-DPO. Spirits/aging: 300-400+ day inventory is structural, not a red flag. Banks: not applicable — use NIM trend and loan-to-deposit ratio. SaaS: deferred revenue growth vs billings.")
    fcf_quality: str = Field(description="FCF/net income ratio, stock-based comp adjustment, one-time items flagged")
    capital_allocation_pattern: str = Field(description="Buyback/dividend/M&A pattern over recent years — reference yfinance buyback and dividend data")
    industry_specific_kpis: List[str] = Field(description="3-8 KPIs specific to this company's industry that a generic analysis would miss. Banks: CET-1, TBV/share, NII%, P/TBV, ROTCE, efficiency ratio. SaaS: Net New ACV, net expansion rate, RPO growth, LTV/CAC. Semis: HHI, gross margin StDev, R&D/revenue. Spirits: price elasticity, premiumization rate, COLA filings. Equipment rental: dollar utilization, fleet ROI. Name the actual KPI and its current value where available.")
    key_financial_risks: List[str] = Field(description="Top 3 financial risks: leverage, margin compression, capex commitments, etc.")
    ncm_rating: str = Field(description="NCM scale rating for overall financial health")
    so_what: str = Field(description="What does the financial profile mean for the investment thesis?")
    confidence: str = Field(description="high, medium, or low — based on data completeness from yfinance")

# ── 5. Macro ─────────────────────────────────────────────────────────────────

class MacroDriver(BaseModel):
    indicator: str = Field(description="Specific indicator name — not generic GDP/CPI")
    relevance: str = Field(description="Why this indicator matters for THIS specific industry and company")
    current_signal: str = Field(description="Current reading and direction — mark as grounded or training-based")
    supporting_data_used: List[str] = Field(description="Data sources for this assessment")

class SecularTrend(BaseModel):
    trend: str = Field(description="Name of the structural shift")
    description: str = Field(description="How this trend affects this specific industry over 3-5 years")
    impact_direction: str = Field(description="tailwind, headwind, or neutral for this company specifically")
    confidence: str = Field(description="high, medium, or low — based on evidence availability")

class GrowthEstimate(BaseModel):
    segment: str
    cagr: str = Field(description="Expected CAGR — mark as grounded if from search, or 'training-based estimate' if not")
    source: str = Field(description="Research source if grounded, or 'Gemini training data' if not verifiable")

class BearArgument(BaseModel):
    institution: str = Field(description="Named institution or 'sell-side consensus'")
    argument: str = Field(description="Their specific bear argument")
    analyst_rebuttal: str = Field(description="NCM's response — agree, partially agree, or disagree with reasoning")

class MacroAnalysis(BaseModel):
    """Industry drivers + secular/cyclical + bear case + peer valuation."""
    cyclical_drivers: List[MacroDriver] = Field(description="Industry-specific macro indicators with current readings")
    secular_trends: List[SecularTrend] = Field(description="3-5 year structural shifts — structured with impact direction")
    growth_estimates: List[GrowthEstimate] = Field(description="Segment-level CAGR estimates — clearly sourced")
    regulatory_environment: str = Field(description="Key regulatory factors specific to this industry")
    cyclical_vs_secular_classification: str = Field(description="Explicit classification: early-cycle, mid-cycle, late-cycle, or secular growth. For banks: reference credit cycle and rate environment. For SaaS: IT spending cycle.")
    valuation_vs_peers: str = Field(description="Is this company undervalued, fairly valued, or at a premium vs peers? Reference specific multiples from Competition tab. For banks: P/TBV and P/E vs peers. For SaaS: EV/Revenue and EV/FCF.")
    bear_case: List[BearArgument] = Field(description="2-4 named bear arguments from sell-side or known institutions, each with NCM rebuttal. If no named bears, construct the strongest bear case and rebut it.")
    bear_case_rating: str = Field(description="NCM scale — Weak means bears are wrong, Strong means they have a point. Moderate/Weak is the most common rating in NCM pitches.")
    macro_thesis_impact: str = Field(description="Net macro impact on the investment thesis — synthesize cyclical + secular + regulatory")
    ncm_rating: str = Field(description="NCM scale rating for macro environment")
    so_what: str = Field(description="What does the macro backdrop mean for this specific investment?")
    confidence: str = Field(description="high, medium, or low — based on grounding availability and data freshness")

# ── 6. Management ────────────────────────────────────────────────────────────

class ManagementSubRating(BaseModel):
    category: str = Field(description="Sub-category name")
    rating: str = Field(description="NCM scale: Weak through Strong")
    evidence: str = Field(description="Specific evidence justifying this rating — cite data")

class ManagementAnalysis(BaseModel):
    """NCM-style management assessment with independently rated sub-dimensions."""
    overall_rating: str = Field(description="NCM scale rating for management overall, derived from sub-ratings below")
    balance_sheet_management: ManagementSubRating = Field(description="Leverage discipline, debt reduction track record, credit rating, share count reduction. For banks: CET-1 management, CCAR capital return history.")
    acquisitions_divestitures: ManagementSubRating = Field(description="M&A history — bolt-on vs transformational, strategic discipline, impairment charges as deal quality signal. Name specific deals.")
    business_robustness: ManagementSubRating = Field(description="Revenue diversification (segment, geographic, customer concentration), strategy coherence, stated priorities vs actual execution.")
    earnings_quality: ManagementSubRating = Field(description="NOPAT vs Adjusted EPS gap, FCF vs net income ratio, restructuring charges, SBC distortion, accounting conservatism. For banks: NOPAT above Adj EPS = conservative accounting signal.")
    guidance_reliability: ManagementSubRating = Field(description="Historical beat/miss pattern across revenue, EPS, margins. Systematic over-guidance vs under-promise-over-deliver. Cite specific quarters if grounded.")
    tenure_track_record: ManagementSubRating = Field(description="CEO name, age, tenure, background. TSR since appointment vs S&P 500 and peers. CFO profile. Key executives with specific assessments.")
    corporate_governance: ManagementSubRating = Field(description="CEO/Chairman separation, board composition and independence, board expertise relevance. This can receive a flat Weak — do not inflate.")
    compensation: ManagementSubRating = Field(description="Incentive metrics (what drives pay — ACV? ROIC? Revenue? ROTCE?), alignment with shareholders, peer group for benchmarking. Flag if metrics are misaligned.")
    key_exec_changes: List[str] = Field(description="Recent executive changes or departures with risk assessment")
    so_what: str = Field(description="Net management assessment — does this team protect and extend the competitive position? Reference specific sub-ratings.")
    supporting_data_used: List[str] = Field(description="Specific data from yfinance insider/officer data and prior thought signature")

# ── Helpers ───────────────────────────────────────────────────────────────────

def safe(val, default=None):
    if val is None:
        return default
    try:
        if isinstance(val, float) and val != val:
            return default
    except Exception:
        pass
    return val

def fmt_num(val, decimals=2):
    try:
        v = float(val)
        if v != v:
            return None
        return round(v, decimals)
    except Exception:
        return None

def fmt_large(val):
    try:
        v = float(val)
        if v != v:
            return None
        if abs(v) >= 1e12: return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:  return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:  return f"${v/1e6:.2f}M"
        return f"${v:.0f}"
    except Exception:
        return None

def ticker_obj(ticker):
    return yf.Ticker(ticker.upper())

def extract_grounding_metadata(response):
    """Extract citations from Gemini grounding response."""
    try:
        metadata = response.candidates[0].grounding_metadata
        if not metadata:
            return {"sources": [], "search_queries": []}
        sources = []
        if metadata.grounding_chunks:
            for chunk in metadata.grounding_chunks:
                if chunk.web:
                    sources.append({"title": chunk.web.title, "uri": chunk.web.uri})
        queries = []
        if metadata.web_search_queries:
            queries = list(metadata.web_search_queries)
        return {"sources": sources, "search_queries": queries}
    except Exception:
        return {"sources": [], "search_queries": []}

def build_agent_system_instruction(agent_name=None):
    agent_prompt = TAB_AGENT_PROMPTS.get(agent_name or "", "")
    return "\n\n".join(
        part for part in [SYSTEM_PROMPT, MAIN_ORCHESTRATOR_PROMPT, agent_prompt]
        if part
    )

def gemini_structured_query(prompt, schema_class, use_grounding=True, agent_name=None):
    """Call Gemini with structured output + NCM orchestrator and tab-specific sub-agent prompt."""
    config = {
        "response_mime_type": "application/json",
        "response_json_schema": schema_class.model_json_schema(),
        "system_instruction": build_agent_system_instruction(agent_name),
    }
    if use_grounding:
        config["tools"] = [{"google_search": {}}]
    response = get_gemini_client().models.generate_content(
        model=GEMINI_MODEL, contents=prompt, config=config,
    )
    analysis = schema_class.model_validate_json(response.text)
    grounding = extract_grounding_metadata(response) if use_grounding else {"sources": [], "search_queries": []}
    return analysis, grounding

# ── Thought Signature Helper ──────────────────────────────────────────────────

def format_thought_context(thought_signature, tabs_to_include):
    """Format prior tab analyses with industry archetype and ratings for prompt injection."""
    sections = []
    # Always inject industry archetype if available
    overview = thought_signature.get("overview", {})
    archetype = overview.get("industry_archetype", "general")
    sections.append(f"INDUSTRY ARCHETYPE: {archetype}")
    sections.append(f"NOTE: Adapt all metrics to {archetype} conventions per system prompt rules.")

    for tab in tabs_to_include:
        ctx = thought_signature.get(tab, {})
        if ctx:
            rating = ctx.get("ncm_rating") or ctx.get("competitive_advantage_rating") or ctx.get("overall_moat_rating") or ctx.get("overall_rating") or "not yet rated"
            sections.append(f"{tab.upper()} [Rating: {rating}]: {json.dumps(ctx)}")
    if len(sections) <= 2:
        sections.append("No prior analysis available.")
    return "\n".join(sections)

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "version": "7.0"})


@app.route("/validate-keys", methods=["POST"])
def validate_keys():
    try:
        response = get_gemini_client().models.generate_content(
            model=GEMINI_MODEL, contents="Say OK",
        )
        if response.text:
            return jsonify({"status": "ok", "gemini": "ok"})
        return jsonify({"status": "ok", "gemini": "invalid"})
    except Exception as e:
        return jsonify({"status": "ok", "gemini": "error", "detail": str(e)})


# ── 1. Overview ──────────────────────────────────────────────────────────────

@app.route("/overview", methods=["POST"])
def overview():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info

        price = safe(info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"))
        prev = safe(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        pct_chg = fmt_num((price - prev) / prev * 100) if price and prev else None
        mkt_cap = safe(info.get("marketCap"))
        fcf = safe(info.get("freeCashflow"))
        rev_growth = safe(info.get("revenueGrowth"))

        rec_summary = {}
        try:
            recs = t.recommendations
            if recs is not None and not recs.empty and "strongBuy" in recs.columns:
                latest = recs.iloc[-1]
                rec_summary = {
                    "strongBuy":  int(safe(latest.get("strongBuy"),  0)),
                    "buy":        int(safe(latest.get("buy"),        0)),
                    "hold":       int(safe(latest.get("hold"),       0)),
                    "sell":       int(safe(latest.get("sell"),       0)),
                    "strongSell": int(safe(latest.get("strongSell"), 0)),
                }
        except Exception:
            pass

        rating_changes = []
        try:
            upg = t.upgrades_downgrades
            if upg is not None and not upg.empty:
                upg.index = pd.to_datetime(upg.index, utc=True)
                cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=90)
                recent = upg[upg.index >= cutoff].reset_index().head(20)
                for _, row in recent.iterrows():
                    rating_changes.append({
                        "date":   str(row.get("GradeDate", row.get("Date", "")))[:10],
                        "firm":   str(row.get("Firm", "")),
                        "from":   str(row.get("FromGrade", "")),
                        "to":     str(row.get("ToGrade", "")),
                        "action": str(row.get("Action", "")),
                    })
        except Exception:
            pass

        eps_surprises = []
        try:
            eh = t.earnings_history
            if eh is not None and not eh.empty:
                for _, row in eh.tail(8).iterrows():
                    eps_surprises.append({
                        "period":   str(row.name)[:10] if hasattr(row, "name") else "",
                        "actual":   fmt_num(row.get("epsActual")),
                        "estimate": fmt_num(row.get("epsEstimate")),
                        "surprise": fmt_num(row.get("epsDifference")),
                    })
        except Exception:
            pass

        next_earnings = None
        try:
            cal = t.calendar
            if isinstance(cal, dict):
                ne = cal.get("Earnings Date") or cal.get("earningsDate")
                if ne:
                    next_earnings = str(ne[0] if isinstance(ne, list) else ne)[:10]
            elif cal is not None and hasattr(cal, "iloc") and not cal.empty:
                next_earnings = str(cal.iloc[0])[:10]
        except Exception:
            pass

        quarterly_rev = []
        try:
            qf = t.quarterly_financials
            if qf is not None and not qf.empty:
                rev_row = None
                for label in ["Total Revenue", "Revenue"]:
                    if label in qf.index:
                        rev_row = qf.loc[label]
                        break
                if rev_row is not None:
                    for col in rev_row.index[:4]:
                        val = rev_row[col]
                        if pd.notna(val):
                            quarterly_rev.append({"period": str(col)[:10], "revenue": float(val)})
        except Exception:
            pass

        quantitative = {
            "ticker":      ticker,
            "name":        safe(info.get("shortName") or info.get("longName"), ticker),
            "price":       fmt_num(price),
            "priceChange": pct_chg,
            "mktCap":      fmt_large(mkt_cap),
            "pe":          fmt_num(info.get("trailingPE")),
            "fwdPe":       fmt_num(info.get("forwardPE")),
            "evEbitda":    fmt_num(info.get("enterpriseToEbitda")),
            "beta":        fmt_num(info.get("beta")),
            "revGrowth":   fmt_num(rev_growth * 100) if rev_growth else None,
            "fcfYield":    fmt_num(fcf / mkt_cap * 100) if fcf and mkt_cap else None,
            "wk52Low":     fmt_num(info.get("fiftyTwoWeekLow")),
            "wk52High":    fmt_num(info.get("fiftyTwoWeekHigh")),
            "shortPct":    fmt_num(info.get("sharesShort", 0) / info.get("floatShares", 1) * 100) if info.get("floatShares") else None,
            "shortRatio":  fmt_num(info.get("shortRatio")),
            "targetMean":  fmt_num(info.get("targetMeanPrice")),
            "targetLow":   fmt_num(info.get("targetLowPrice")),
            "targetHigh":  fmt_num(info.get("targetHighPrice")),
            "recommendations": rec_summary,
            "ratingChanges":   rating_changes,
            "epsSurprises":    eps_surprises,
            "nextEarnings":    next_earnings,
            "quarterlyRevenue": quarterly_rev,
            "sector":    safe(info.get("sector")),
            "industry":  safe(info.get("industry")),
            "exchange":  safe(info.get("exchange")),
            "currency":  safe(info.get("currency"), "USD"),
            "summary":   safe(info.get("longBusinessSummary"), ""),
            "dividendYield": fmt_num((info.get("dividendYield") or 0) * 100),
        }

        yf_context = json.dumps({
            "ticker": ticker, "name": quantitative["name"],
            "sector": quantitative["sector"], "industry": quantitative["industry"],
            "marketCap": quantitative["mktCap"], "pe": quantitative["pe"],
            "forwardPE": quantitative["fwdPe"], "evEbitda": quantitative["evEbitda"],
            "revenueGrowth": quantitative["revGrowth"], "fcfYield": quantitative["fcfYield"],
            "beta": quantitative["beta"], "dividendYield": quantitative["dividendYield"],
            "summary": quantitative["summary"][:500],
        })

        prompt = f"""Analyze {ticker} ({quantitative['name']}) for the Overview tab.

QUANTITATIVE DATA FROM YFINANCE:
{yf_context}

Provide a pitch-aligned overview:
1. Detect the INDUSTRY ARCHETYPE (financial_services, saas_software, semiconductors, consumer_staples, equipment_rental, industrials, healthcare, energy, or general). This drives all downstream analysis.
2. Run the 7-point NCM quantitative screen (Mkt Cap ≥$1B, Net Debt/Equity <35%, ROIC/WACC >1.25x or ROTCE/COE for financials, FCF>0 last 4 years, Rev CAGR >2%, Div Yield >0.5%, US Domicile). Format each as 'CRITERION: value — PASS/FAIL'.
3. Specific product lines and revenue segments with approximate mix
4. Customer segments and purchasing dynamics
5. Detailed business model with unit economics
6. Top revenue drivers specific to this company
7. Company-specific risks (not generic industry risks)
8. Recent developments (mark as grounded or training-based)
9. Why this company warrants fundamental analysis

Do NOT repeat sector/industry — focus on what the numbers don't tell you."""

        analysis_dict = {}
        grounding = {"sources": [], "search_queries": []}
        gemini_error = None
        try:
            analysis, grounding = gemini_structured_query(prompt, OverviewAnalysis, use_grounding=use_grounding, agent_name="overview")
            analysis_dict = analysis.model_dump()
        except Exception as gemini_exc:
            gemini_error = str(gemini_exc)
            print(f"Gemini failed for overview: {gemini_error}")
            analysis_dict = {
                "industry_archetype": "general", "products": [], "segments": [],
                "customer_segments": [], "business_model": "AI analysis unavailable" if "429" not in str(gemini_error) else "AI analysis unavailable (quota exceeded)",
                "revenue_drivers": [], "key_risks": [], "screening_results": [],
                "recent_developments": [], "investment_relevance": "",
            }

        result = {
            "quantitative": quantitative,
            "analysis": analysis_dict,
            "grounding": grounding,
            "thought_signature_update": {"overview": analysis_dict}
        }
        if gemini_error:
            result["gemini_error"] = gemini_error
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── Chart (unchanged — pure yfinance) ────────────────────────────────────────

@app.route("/chart", methods=["GET"])
def chart():
    try:
        ticker = request.args.get("ticker", "").upper()
        period = request.args.get("period", "1y")
        period_map = {
            "1d": ("1d",  "5m"), "1m": ("1mo", "1d"),
            "1y": ("1y",  "1d"), "5y": ("5y",  "1wk"),
        }
        yf_period, interval = period_map.get(period, ("1y", "1d"))
        hist = ticker_obj(ticker).history(period=yf_period, interval=interval)
        if hist.empty:
            return jsonify({"error": "No chart data"}), 404
        candles = []
        for ts, row in hist.iterrows():
            candles.append({
                "x": int(ts.timestamp() * 1000),
                "o": fmt_num(row["Open"]), "h": fmt_num(row["High"]),
                "l": fmt_num(row["Low"]),  "c": fmt_num(row["Close"]),
                "v": int(safe(row.get("Volume"), 0)),
            })
        return jsonify({"ticker": ticker, "period": period, "candles": candles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── 2. Competition ───────────────────────────────────────────────────────────

@app.route("/competition", methods=["POST"])
def competition():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info
        company_name = safe(info.get("shortName") or info.get("longName"), ticker)

        yf_context = json.dumps({
            "ticker": ticker, "name": company_name,
            "sector": safe(info.get("sector")), "industry": safe(info.get("industry")),
            "marketCap": fmt_large(info.get("marketCap")),
            "revenue": fmt_large(info.get("totalRevenue")),
        })

        prior_context = format_thought_context(thought_signature, ["overview"])

        prompt = f"""Identify key competitors and assess competitive position for {ticker} ({company_name}).

QUANTITATIVE DATA:
{yf_context}

PRIOR ANALYSIS (thought signature from overview):
{prior_context}

Using the industry archetype, products, segments, and business model from overview:

1. Find 5-8 real public company competitors based on segment overlap — not just SIC code. For each, explain WHY they compete.
2. Assess market structure (concentrated/fragmented/oligopoly) with HHI-level reasoning.
3. Provide structured market share estimates with sources — mark each as grounded or inferred.
4. Identify 3-5 key competitive dynamics with thesis impact.
5. What specifically does {ticker} do better than peers? Use specific margins, returns, share data.
6. Compare operating margins vs peers with specific numbers. For financials: use efficiency ratio or pre-tax margin.
7. Compare return on capital vs peers. For financial services: use ROTCE vs cost of equity. For banks: NEVER use ROIC.
8. Rate the overall competitive advantage on the NCM scale (Weak through Strong) with 2+ data points.
9. Provide concrete pricing power evidence. For spirits: elasticity. For SaaS: net expansion rate.
10. Conclude with So What: why does this competitive position matter for the thesis?"""

        gemini_error = None
        try:
            analysis, grounding = gemini_structured_query(prompt, CompetitionAnalysis, use_grounding=use_grounding, agent_name="competition")
        except Exception as gemini_exc:
            gemini_error = str(gemini_exc)
            print(f"Gemini failed for competition: {gemini_error}")
            analysis = CompetitionAnalysis(
                competitors=[], market_structure="AI analysis unavailable",
                market_share_data=[], competitive_dynamics=[],
                competitive_advantages_vs_peers="Gemini quota exceeded.",
                operating_margin_vs_peers="", return_on_capital_vs_peers="",
                competitive_advantage_rating="", pricing_power_evidence="",
                so_what="", supporting_data_used=[]
            )
            grounding = {"sources": [], "search_queries": []}

        # Fetch yfinance data for each competitor
        peer_data = []
        main_data = {
            "ticker": ticker, "name": company_name,
            "price": fmt_num(info.get("currentPrice") or info.get("regularMarketPrice")),
            "mktCap": fmt_large(info.get("marketCap")),
            "pe": fmt_num(info.get("trailingPE")),
            "fwdPe": fmt_num(info.get("forwardPE")),
            "evEbitda": fmt_num(info.get("enterpriseToEbitda")),
            "revGrowth": fmt_num((info.get("revenueGrowth") or 0) * 100) if info.get("revenueGrowth") else None,
            "grossMargin": fmt_num((info.get("grossMargins") or 0) * 100) if info.get("grossMargins") else None,
            "beta": fmt_num(info.get("beta")),
        }

        for comp in analysis.competitors[:8]:
            try:
                ci = yf.Ticker(comp.ticker).info
                rg = ci.get("revenueGrowth")
                gm = ci.get("grossMargins")
                peer_data.append({
                    "ticker":       comp.ticker.upper(),
                    "name":         safe(ci.get("shortName", comp.name)),
                    "overlap_reason": comp.overlap_reason,
                    "price":        fmt_num(ci.get("currentPrice") or ci.get("regularMarketPrice")),
                    "mktCap":       fmt_large(ci.get("marketCap")),
                    "pe":           fmt_num(ci.get("trailingPE")),
                    "fwdPe":        fmt_num(ci.get("forwardPE")),
                    "evEbitda":     fmt_num(ci.get("enterpriseToEbitda")),
                    "revGrowth":    fmt_num(rg * 100) if rg else None,
                    "grossMargin":  fmt_num(gm * 100) if gm else None,
                    "beta":         fmt_num(ci.get("beta")),
                })
            except Exception:
                peer_data.append({
                    "ticker": comp.ticker.upper(), "name": comp.name,
                    "overlap_reason": comp.overlap_reason,
                })

        # Relative performance
        all_tickers = [ticker] + [p["ticker"] for p in peer_data if p.get("ticker")][:5]
        rel_perf = []
        try:
            hist_data = yf.download(all_tickers, period="1y", interval="1wk", progress=False, auto_adjust=True)
            close = hist_data["Close"] if "Close" in hist_data else hist_data
            for tk in all_tickers:
                col = tk if tk in close.columns else None
                if col is None and len(all_tickers) == 1:
                    col = close.columns[0] if not close.empty else None
                if col:
                    series = close[col].dropna()
                    if not series.empty:
                        base = series.iloc[0]
                        rel_perf.append({
                            "ticker": tk,
                            "data": [[ts.strftime("%Y-%m-%d"), round((v / base - 1) * 100, 2)] for ts, v in series.items()]
                        })
        except Exception:
            pass

        result = {
            "quantitative": {"main": main_data, "peers": peer_data, "relPerf": rel_perf},
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {"competition": analysis.model_dump()}
        }
        if gemini_error:
            result["gemini_error"] = gemini_error
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── 3. Porter's Five Forces ─────────────────────────────────────────────────

@app.route("/porters", methods=["POST"])
def porters():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info
        name = safe(info.get("shortName", ticker))
        sector = safe(info.get("sector", "General"))
        industry = safe(info.get("industry", "General"))

        prior_context = format_thought_context(thought_signature, ["overview", "competition"])

        prompt = f"""Analyze Porter's Five Forces for {ticker} ({name}) and deliver the definitive moat grade.

COMPANY CONTEXT:
- Sector: {sector}
- Industry: {industry}
- Gross Margin: {fmt_num((info.get('grossMargins') or 0) * 100)}%
- Operating Margin: {fmt_num((info.get('operatingMargins') or 0) * 100)}%

PRIOR ANALYSIS (overview + competition):
{prior_context}

Using the industry archetype, competitive landscape, and return on capital data from prior tabs:

1. Rate all 5 forces on the NCM scale (Weak through Strong). For each:
   - Industry-specific reasoning, NOT textbook definitions
   - For financials: supplier power = talent competition, regulatory capital requirements
   - For SaaS: buyer power = net expansion rate, annual churn
   - For spirits: new entrants = COLA filing growth rate, aging/maturation barriers
   - Your rating must be CONSISTENT with quantitative data
2. Identify key supplier dependencies with concentration assessment
3. Assess switching costs on NCM scale with specific evidence
4. Synthesize overall industry attractiveness referencing specific force ratings
5. DELIVER THE DEFINITIVE MOAT GRADE on NCM scale — synthesize all 5 forces + margins + returns from Competition tab
6. Name the INDUSTRY-SPECIFIC moat sources — not generic. Examples: 'FAA ADS-B mandate', 'CET-1 barriers', 'FBAR monopoly'
7. Is the moat strengthening, stable, or eroding? Cite evidence.
8. So What: connect forces to the investment case and return on capital profile."""

        try:
            analysis, grounding = gemini_structured_query(prompt, PortersAnalysis, use_grounding=use_grounding, agent_name="porters")
        except Exception as gemini_exc:
            print(f"Gemini failed for porters: {gemini_exc}")
            analysis = PortersAnalysis(
                porter_forces=[], supplier_dependencies=[],
                switching_costs=SwitchingCostAssessment(rating="unknown", rationale="AI analysis unavailable"),
                overall_industry_attractiveness="Gemini quota exceeded.",
                overall_moat_rating="", industry_specific_moat_sources=[],
                moat_trend="", implications_for_thesis=""
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": {"ticker": ticker, "company": name, "sector": sector, "industry": industry},
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {"porters": analysis.model_dump()}
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── 4. Financials ────────────────────────────────────────────────────────────

@app.route("/financials", methods=["POST"])
def financials():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info

        gross_margin = info.get("grossMargins")
        op_margin = info.get("operatingMargins")
        profit_margin = info.get("profitMargins")
        roe = info.get("returnOnEquity")
        roa = info.get("returnOnAssets")
        total_debt = info.get("totalDebt")
        total_cash = info.get("totalCash")
        ebitda = info.get("ebitda")
        fcf = info.get("freeCashflow")
        net_income = info.get("netIncomeToCommon")
        total_revenue = info.get("totalRevenue")
        capex = None

        try:
            cf = t.cashflow
            if cf is not None and not cf.empty:
                for label in ["Capital Expenditures", "Capital Expenditure"]:
                    if label in cf.index:
                        capex = float(cf.loc[label].iloc[0])
                        break
        except Exception:
            pass

        annual_metrics = []
        try:
            af = t.financials
            if af is not None and not af.empty:
                for col in af.columns[:4]:
                    entry = {"period": str(col)[:10]}
                    for label in ["Total Revenue", "Gross Profit", "Operating Income", "Net Income"]:
                        if label in af.index:
                            val = af.loc[label][col]
                            entry[label.lower().replace(" ", "_")] = float(val) if pd.notna(val) else None
                    annual_metrics.append(entry)
        except Exception:
            pass

        bs_data = {}
        try:
            bs = t.balance_sheet
            if bs is not None and not bs.empty:
                latest = bs.iloc[:, 0]
                for field in ["Total Debt", "Total Assets", "Total Current Assets",
                              "Total Current Liabilities", "Cash And Cash Equivalents",
                              "Stockholders Equity", "Net Debt"]:
                    if field in latest.index:
                        val = latest[field]
                        bs_data[field.lower().replace(" ", "_")] = float(val) if pd.notna(val) else None
        except Exception:
            pass

        quantitative = {
            "ticker": ticker,
            "name": safe(info.get("shortName", ticker)),
            "grossMargin": fmt_num(gross_margin * 100) if gross_margin else None,
            "operatingMargin": fmt_num(op_margin * 100) if op_margin else None,
            "profitMargin": fmt_num(profit_margin * 100) if profit_margin else None,
            "roe": fmt_num(roe * 100) if roe else None,
            "roa": fmt_num(roa * 100) if roa else None,
            "totalDebt": fmt_large(total_debt),
            "totalCash": fmt_large(total_cash),
            "ebitda": fmt_large(ebitda),
            "fcf": fmt_large(fcf),
            "netDebtToEbitda": fmt_num(((total_debt or 0) - (total_cash or 0)) / ebitda) if ebitda and ebitda != 0 else None,
            "fcfToNetIncome": fmt_num(fcf / net_income * 100) if fcf and net_income and net_income != 0 else None,
            "capexToRevenue": fmt_num(abs(capex) / total_revenue * 100) if capex and total_revenue and total_revenue != 0 else None,
            "annualMetrics": annual_metrics,
            "balanceSheet": bs_data,
        }

        yf_context = json.dumps(quantitative, default=str)
        prior_context = format_thought_context(thought_signature, ["overview", "competition", "porters"])

        prompt = f"""Analyze the financial profile of {ticker} ({quantitative['name']}).

QUANTITATIVE DATA FROM YFINANCE:
{yf_context}

PRIOR ANALYSIS (overview through Porter's):
{prior_context}

CRITICAL: Read the INDUSTRY ARCHETYPE from the thought signature. Adapt ALL metrics accordingly.
For financial services: use ROTCE (not ROIC), CET-1 (not Net Debt/EBITDA), NIM (not working capital cycle).

1. Margin trends (gross, operating, net) — reference actual numbers. Compare to peers from competition.
2. Return on capital — use the CORRECT metric for this industry archetype. ROE is {fmt_num(roe * 100) if roe else 'N/A'}%. For banks: derive ROTCE if possible. NEVER use ROIC for financial services.
3. Capital intensity — capex/revenue is {quantitative['capexToRevenue']}%. Compare to peers.
4. Balance sheet — adapted to industry. For banks: CET-1, credit rating, CCAR. For standard: net debt/EBITDA is {quantitative['netDebtToEbitda']}.
5. Working capital — adapted to industry. For banks: NIM and loan-to-deposit. For spirits: 300-400+ day inventory is structural.
6. FCF quality — FCF/net income is {quantitative['fcfToNetIncome']}%. Flag quality concerns.
7. Capital allocation — buyback/dividend/M&A pattern.
8. INDUSTRY-SPECIFIC KPIs — name 3-8 KPIs unique to this industry. Include current values where available.
9. Top 3 financial risks grounded in the numbers.
10. Rate financial health on NCM scale. Conclude with So What."""

        gemini_error = None
        try:
            analysis, grounding = gemini_structured_query(prompt, FinancialsAnalysis, use_grounding=use_grounding, agent_name="financials")
        except Exception as gemini_exc:
            gemini_error = str(gemini_exc)
            print(f"Gemini failed for financials: {gemini_error}")
            analysis = FinancialsAnalysis(
                margin_trends=[], return_on_capital_assessment="AI analysis unavailable",
                capital_intensity="", balance_sheet_health="", working_capital="",
                fcf_quality="", capital_allocation_pattern="", industry_specific_kpis=[],
                key_financial_risks=[], ncm_rating="", so_what="", confidence="low"
            )
            grounding = {"sources": [], "search_queries": []}

        result = {
            "quantitative": quantitative,
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {"financials": analysis.model_dump()}
        }
        if gemini_error:
            result["gemini_error"] = gemini_error
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── 5. Macro ─────────────────────────────────────────────────────────────────

@app.route("/macro", methods=["POST"])
def macro():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info
        name = safe(info.get("shortName", ticker))
        sector = safe(info.get("sector", "General"))
        industry = safe(info.get("industry", "General"))

        prior_context = format_thought_context(
            thought_signature, ["overview", "competition", "porters", "financials"]
        )

        prompt = f"""Provide macro analysis for {ticker} ({name}) in {industry}.

PRIOR ANALYSIS (overview through financials):
{prior_context}

1. Industry-specific macro indicators — NOT generic GDP/CPI. Be specific: Fed rate path for banks, WSTS forecast for semis, ABI for construction, IRI for spirits. Current reading + direction. Mark grounded vs training-based.
2. 3-5 year secular structural shifts. For each: tailwind, headwind, or neutral for this company.
3. Segment-level CAGR estimates — clearly mark sources.
4. Regulatory environment specific to this industry.
5. CYCLICAL VS SECULAR classification: early-cycle, mid-cycle, late-cycle, or secular growth. For banks: credit cycle position. For SaaS: IT spending cycle.
6. VALUATION VS PEERS: undervalued, fairly valued, or premium? Reference specific multiples from Competition tab. For banks: P/TBV and P/E vs peers.
7. BEAR CASE: Name 2-4 bear arguments from specific institutions or sell-side. For each, provide NCM's rebuttal (agree, partially agree, or disagree). Rate the bear case on NCM scale.
8. Net macro impact on investment thesis. Rate on NCM scale. Conclude with So What."""

        try:
            analysis, grounding = gemini_structured_query(prompt, MacroAnalysis, use_grounding=use_grounding, agent_name="macro")
        except Exception as gemini_exc:
            print(f"Gemini failed for macro: {gemini_exc}")
            analysis = MacroAnalysis(
                cyclical_drivers=[], secular_trends=[], growth_estimates=[],
                regulatory_environment="AI analysis unavailable.",
                cyclical_vs_secular_classification="", valuation_vs_peers="",
                bear_case=[], bear_case_rating="",
                macro_thesis_impact="", ncm_rating="", so_what="", confidence="low"
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": {"ticker": ticker, "sector": sector, "industry": industry},
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {"macro": analysis.model_dump()}
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ── 6. Management ────────────────────────────────────────────────────────────

@app.route("/management", methods=["POST"])
def management():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info

        officers = [
            {"name": o.get("name", ""), "title": o.get("title", ""),
             "age": o.get("age"), "pay": fmt_large(o.get("totalPay"))}
            for o in (info.get("companyOfficers") or [])[:10]
        ]

        insiders = []
        try:
            ins = t.insider_transactions
            if ins is not None and not ins.empty:
                for _, row in ins.head(15).iterrows():
                    insiders.append({
                        "date":        str(row.get("Start Date", ""))[:10],
                        "name":        str(row.get("Insider", "")),
                        "relation":    str(row.get("Relationship", "")),
                        "transaction": str(row.get("Transaction", "")),
                        "shares":      fmt_num(row.get("Shares"), 0),
                        "value":       fmt_large(row.get("Value")),
                    })
        except Exception:
            pass

        insider_purchases = {}
        try:
            ip = t.insider_purchases
            if ip is not None and not ip.empty:
                latest = ip.iloc[0]
                insider_purchases = {
                    "purchases": int(safe(latest.get("Purchases"), 0)),
                    "sales": int(safe(latest.get("Sales"), 0)),
                    "netShares": int(safe(latest.get("Net Shares Purchased (Sold)"), 0)),
                }
        except Exception:
            pass

        institutions = []
        try:
            inst = t.institutional_holders
            if inst is not None and not inst.empty:
                for _, row in inst.head(10).iterrows():
                    institutions.append({
                        "holder":   str(row.get("Holder", "")),
                        "shares":   fmt_large(row.get("Shares")),
                        "pctHeld":  fmt_num((row.get("% Out") or 0) * 100),
                        "value":    fmt_large(row.get("Value")),
                    })
        except Exception:
            pass

        mutual_funds = []
        try:
            mf = t.mutualfund_holders
            if mf is not None and not mf.empty:
                for _, row in mf.head(10).iterrows():
                    mutual_funds.append({
                        "holder":   str(row.get("Holder", "")),
                        "shares":   fmt_large(row.get("Shares")),
                        "pctHeld":  fmt_num((row.get("% Out") or 0) * 100),
                        "value":    fmt_large(row.get("Value")),
                    })
        except Exception:
            pass

        quantitative = {
            "ticker": ticker,
            "name": safe(info.get("shortName", ticker)),
            "officers": officers,
            "insiders": insiders,
            "insiderPurchases": insider_purchases,
            "institutions": institutions,
            "mutualFunds": mutual_funds,
        }

        prior_context = format_thought_context(
            thought_signature, ["overview", "competition", "porters", "financials", "macro"]
        )

        company_name = quantitative["name"]
        insider_context = json.dumps(insiders[:5]) if insiders else "No insider data"
        officer_context = json.dumps(officers[:5]) if officers else "No officer data"

        prompt = f"""Evaluate management of {ticker} ({company_name}) using the NCM 8-dimension framework.

QUANTITATIVE DATA:
Officers: {officer_context}
Recent insider transactions: {insider_context}
Insider purchase summary: {json.dumps(insider_purchases)}

FULL PRIOR ANALYSIS (overview through macro):
{prior_context}

Rate EACH of the following 8 sub-dimensions independently on the NCM scale (Weak through Strong).
Each rating must cite 2+ specific data points. Do not inflate — flat 'Weak' ratings are appropriate when earned.

1. BALANCE SHEET MANAGEMENT: Leverage discipline, debt reduction, credit rating, share count reduction. For banks: CET-1 management, CCAR capital return history.
2. ACQUISITIONS & DIVESTITURES: M&A history, bolt-on vs transformational, impairment charges. Name specific deals.
3. BUSINESS ROBUSTNESS: Revenue diversification (segment, geographic, customer), strategy vs execution.
4. EARNINGS QUALITY: NOPAT vs Adj EPS gap, FCF vs net income, SBC distortion, accounting conservatism.
5. GUIDANCE RELIABILITY: Beat/miss pattern, systematic over/under guidance. Cite specific quarters.
6. TENURE & TRACK RECORD: CEO profile (name, age, tenure, background), TSR vs peers, CFO profile.
7. CORPORATE GOVERNANCE: CEO/Chairman separation, board composition, independence. Can be Weak.
8. COMPENSATION: What drives pay? (ACV? ROIC? ROTCE? Revenue?) Alignment with shareholders. Flag misalignment.

Then:
9. Recent executive changes with risk assessment
10. OVERALL RATING derived from sub-ratings
11. SO WHAT: Does this team protect and extend the competitive position from Competition/Porter's tabs?
12. List data points used from yfinance + prior thought signature

Current price: {fmt_num(info.get('currentPrice') or info.get('regularMarketPrice'))}
52-week range: {fmt_num(info.get('fiftyTwoWeekLow'))} - {fmt_num(info.get('fiftyTwoWeekHigh'))}"""

        try:
            analysis, grounding = gemini_structured_query(prompt, ManagementAnalysis, use_grounding=use_grounding, agent_name="management")
        except Exception as gemini_exc:
            print(f"Gemini failed for management: {gemini_exc}")
            empty_sub = ManagementSubRating(category="", rating="", evidence="AI analysis unavailable")
            analysis = ManagementAnalysis(
                overall_rating="", balance_sheet_management=empty_sub,
                acquisitions_divestitures=empty_sub, business_robustness=empty_sub,
                earnings_quality=empty_sub, guidance_reliability=empty_sub,
                tenure_track_record=empty_sub, corporate_governance=empty_sub,
                compensation=empty_sub, key_exec_changes=[], so_what="",
                supporting_data_used=[]
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": quantitative,
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {"management": analysis.model_dump()}
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)

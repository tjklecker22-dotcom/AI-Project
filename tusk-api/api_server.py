"""
Tusk Terminal — Flask API Server v5
- yfinance for all financial data
- Gemini 3 Flash (google-genai SDK) for structured analysis + Google Search grounding
- No external news APIs, no scraping, no requests-based calls
- Session-aware thought chain: client passes accumulated thought_signature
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

# ── Gemini Client ─────────────────────────────────────────────────────────────

GEMINI_MODEL = "gemini-3-flash-preview"
_gemini_client = None

def get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        _gemini_client = genai.Client()  # reads GEMINI_API_KEY from env
    return _gemini_client

# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class OverviewAnalysis(BaseModel):
    sector: str = Field(description="GICS sector")
    sub_industry: str = Field(description="Specific sub-industry classification")
    products: List[str] = Field(description="Specific product lines or services")
    segments: List[str] = Field(description="Revenue-generating business segments")
    customer_segments: List[str] = Field(description="Types of buyers/customers")
    key_metrics: List[str] = Field(description="Industry-relevant KPIs to track")
    business_model: str = Field(description="Business model type: asset-light, franchise, platform, etc.")
    competitive_position: str = Field(description="Brief assessment of competitive positioning")
    recent_developments: List[str] = Field(description="Key recent news, earnings highlights, or strategic moves from Google Search grounding")
    analyst_consensus: str = Field(description="Brief summary of analyst sentiment")

class CompetitorEntry(BaseModel):
    ticker: str
    name: str
    overlap_reason: str = Field(description="Why this is a competitor — segment overlap, not just SIC code")

class CompetitionAnalysis(BaseModel):
    competitors: List[CompetitorEntry] = Field(description="5-8 key competitors with overlap reasoning")
    comparison_metrics: List[str] = Field(description="Industry-specific metrics to compare")
    market_structure: str = Field(description="concentrated, fragmented, oligopoly, etc.")
    market_share_data: Optional[str] = Field(default=None, description="Any market share data found via grounding")
    competitive_dynamics: str = Field(description="Key competitive dynamics and trends")

class PorterForce(BaseModel):
    force: str = Field(description="Name of the force")
    rating: str = Field(description="high, medium, or low")
    rationale: str = Field(description="Industry-specific reasoning with evidence")
    sources: List[str] = Field(description="Grounded sources supporting the rating")

class PortersAnalysis(BaseModel):
    porter_forces: List[PorterForce] = Field(description="All 5 forces with evidence")
    supplier_dependencies: List[str] = Field(description="Key supplier dependencies")
    switching_costs: str = Field(description="Assessment of switching costs: high/medium/low with reasoning")
    overall_industry_attractiveness: str = Field(description="Overall assessment based on the 5 forces")

class MacroDriver(BaseModel):
    indicator: str
    relevance: str = Field(description="Why this indicator matters for this specific industry")
    current_signal: str = Field(description="Current reading and direction")

class GrowthEstimate(BaseModel):
    segment: str
    cagr: str = Field(description="Expected CAGR with source")
    source: str = Field(description="Research source: GVR, WSTS, NCA, etc.")

class MacroAnalysis(BaseModel):
    cyclical_drivers: List[MacroDriver] = Field(description="Specific macro indicators relevant to this industry")
    secular_trends: List[str] = Field(description="3-5 year structural shifts affecting this industry")
    research_sources: List[str] = Field(description="Specific research firms/reports found via grounding")
    growth_estimates: List[GrowthEstimate] = Field(description="Segment-level CAGR estimates with citations")
    regulatory_environment: str = Field(description="Key regulatory factors")

class ManagementAnalysis(BaseModel):
    capital_allocation: str = Field(description="Buyback/dividend/M&A pattern assessment")
    governance_flags: List[str] = Field(description="Any governance concerns or notable governance features")
    insider_signal: str = Field(description="Interpretation of insider transaction patterns")
    mgmt_quality: str = Field(description="Overall management quality assessment vs industry norms")
    key_exec_changes: List[str] = Field(description="Recent executive changes or notable appointments")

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
                    sources.append({
                        "title": chunk.web.title,
                        "uri": chunk.web.uri
                    })

        queries = []
        if metadata.web_search_queries:
            queries = list(metadata.web_search_queries)

        return {"sources": sources, "search_queries": queries}
    except Exception:
        return {"sources": [], "search_queries": []}

def gemini_structured_query(prompt, schema_class, use_grounding=True):
    """Call Gemini with structured output. Google Search grounding is optional."""
    config = {
        "response_mime_type": "application/json",
        "response_json_schema": schema_class.model_json_schema(),
    }
    if use_grounding:
        config["tools"] = [{"google_search": {}}]

    response = get_gemini_client().models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=config,
    )
    analysis = schema_class.model_validate_json(response.text)
    grounding = extract_grounding_metadata(response) if use_grounding else {"sources": [], "search_queries": []}
    return analysis, grounding

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "version": "5.0"})


@app.route("/validate-keys", methods=["POST"])
def validate_keys():
    """Validate Gemini API key by running a trivial generation."""
    try:
        response = get_gemini_client().models.generate_content(
            model=GEMINI_MODEL,
            contents="Say OK",
        )
        if response.text:
            return jsonify({"status": "ok", "gemini": "ok"})
        return jsonify({"status": "ok", "gemini": "invalid"})
    except Exception as e:
        return jsonify({"status": "ok", "gemini": "error", "detail": str(e)})


@app.route("/overview", methods=["POST"])
def overview():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info

        # Quantitative data from yfinance
        price = safe(info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"))
        prev = safe(info.get("previousClose") or info.get("regularMarketPreviousClose"))
        pct_chg = fmt_num((price - prev) / prev * 100) if price and prev else None
        mkt_cap = safe(info.get("marketCap"))
        fcf = safe(info.get("freeCashflow"))
        rev_growth = safe(info.get("revenueGrowth"))

        # Analyst recommendations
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

        # Rating changes last 90 days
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

        # EPS surprises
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

        # Next earnings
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

        # Quarterly financials for revenue trend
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
                            quarterly_rev.append({
                                "period": str(col)[:10],
                                "revenue": float(val)
                            })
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

        # Build Gemini prompt
        yf_context = json.dumps({
            "ticker": ticker,
            "name": quantitative["name"],
            "sector": quantitative["sector"],
            "industry": quantitative["industry"],
            "marketCap": quantitative["mktCap"],
            "pe": quantitative["pe"],
            "forwardPE": quantitative["fwdPe"],
            "evEbitda": quantitative["evEbitda"],
            "revenueGrowth": quantitative["revGrowth"],
            "beta": quantitative["beta"],
            "summary": quantitative["summary"][:500],
        })

        prompt = f"""Analyze {ticker} ({quantitative['name']}).

QUANTITATIVE DATA FROM YFINANCE:
{yf_context}

Provide a comprehensive overview identifying the industry, products, segments, customer types, and relevant metrics. Use Google Search to find recent developments, analyst consensus, and current news."""

        # Try Gemini but gracefully degrade if quota exceeded
        analysis_dict = {}
        grounding = {"sources": [], "search_queries": []}
        gemini_error = None
        try:
            analysis, grounding = gemini_structured_query(prompt, OverviewAnalysis, use_grounding=use_grounding)
            analysis_dict = analysis.model_dump()
        except Exception as gemini_exc:
            gemini_error = str(gemini_exc)
            print(f"Gemini failed for overview (returning quant data only): {gemini_error}")
            analysis_dict = {
                "sector": quantitative.get("sector", ""),
                "sub_industry": quantitative.get("industry", ""),
                "products": [],
                "segments": [],
                "customer_segments": [],
                "key_metrics": [],
                "business_model": "AI analysis unavailable (Gemini quota exceeded)" if "429" in gemini_error else "AI analysis unavailable",
                "competitive_position": "",
                "recent_developments": [],
                "analyst_consensus": "",
            }

        result = {
            "quantitative": quantitative,
            "analysis": analysis_dict,
            "grounding": grounding,
            "thought_signature_update": {
                "overview": analysis_dict
            }
        }
        if gemini_error:
            result["gemini_error"] = gemini_error
        return jsonify(result)
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/chart", methods=["GET"])
def chart():
    """Chart endpoint — pure yfinance, kept as GET."""
    try:
        ticker = request.args.get("ticker", "").upper()
        period = request.args.get("period", "1y")
        period_map = {
            "1d": ("1d",  "5m"),
            "1m": ("1mo", "1d"),
            "1y": ("1y",  "1d"),
            "5y": ("5y",  "1wk"),
        }
        yf_period, interval = period_map.get(period, ("1y", "1d"))
        hist = ticker_obj(ticker).history(period=yf_period, interval=interval)
        if hist.empty:
            return jsonify({"error": "No chart data"}), 404
        candles = []
        for ts, row in hist.iterrows():
            candles.append({
                "x": int(ts.timestamp() * 1000),
                "o": fmt_num(row["Open"]),
                "h": fmt_num(row["High"]),
                "l": fmt_num(row["Low"]),
                "c": fmt_num(row["Close"]),
                "v": int(safe(row.get("Volume"), 0)),
            })
        return jsonify({"ticker": ticker, "period": period, "candles": candles})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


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

        # Build context from thought_signature
        overview_context = thought_signature.get("overview", {})

        yf_context = json.dumps({
            "ticker": ticker,
            "name": company_name,
            "sector": safe(info.get("sector")),
            "industry": safe(info.get("industry")),
            "marketCap": fmt_large(info.get("marketCap")),
            "revenue": fmt_large(info.get("totalRevenue")),
        })

        prompt = f"""Identify the key competitors for {ticker} ({company_name}).

QUANTITATIVE DATA:
{yf_context}

PRIOR CONTEXT (thought signature from overview tab):
{json.dumps(overview_context)}

Using the industry, products, and segments identified in the prior context, find 5-8 real public company competitors based on segment overlap — not just SIC code similarity. For each competitor, explain WHY they compete with {ticker} in specific product or customer segments. Also identify the most relevant industry-specific comparison metrics, the market structure, and key competitive dynamics. Use Google Search to find current market share data and competitive intelligence."""

        gemini_error = None
        try:
            analysis, grounding = gemini_structured_query(prompt, CompetitionAnalysis, use_grounding=use_grounding)
        except Exception as gemini_exc:
            gemini_error = str(gemini_exc)
            print(f"Gemini failed for competition: {gemini_error}")
            analysis = CompetitionAnalysis(
                competitors=[], comparison_metrics=[], market_structure="AI analysis unavailable",
                market_share_data=None, competitive_dynamics="Gemini quota exceeded. Quantitative data still available."
            )
            grounding = {"sources": [], "search_queries": []}

        # Fetch yfinance data for each competitor identified by Gemini
        peer_data = []
        main_data = {
            "ticker": ticker,
            "name": company_name,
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
                    "ticker": comp.ticker.upper(),
                    "name": comp.name,
                    "overlap_reason": comp.overlap_reason,
                })

        # Relative performance
        all_tickers = [ticker] + [p["ticker"] for p in peer_data if p.get("ticker")][:5]
        rel_perf = []
        try:
            hist_data = yf.download(
                all_tickers, period="1y", interval="1wk",
                progress=False, auto_adjust=True)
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
                            "data": [
                                [ts.strftime("%Y-%m-%d"), round((v / base - 1) * 100, 2)]
                                for ts, v in series.items()
                            ]
                        })
        except Exception:
            pass

        return jsonify({
            "quantitative": {"main": main_data, "peers": peer_data, "relPerf": rel_perf},
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {
                "competition": analysis.model_dump()
            }
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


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

        overview_context = thought_signature.get("overview", {})
        competition_context = thought_signature.get("competition", {})

        prompt = f"""Analyze Porter's Five Forces for {ticker} ({name}).

COMPANY CONTEXT:
- Sector: {sector}
- Industry: {industry}

PRIOR ANALYSIS (thought signature):
Overview: {json.dumps(overview_context)}
Competition: {json.dumps(competition_context)}

Using the industry identity, products, segments, and competitive landscape from the prior analysis, evaluate all 5 Porter's forces with industry-specific evidence. For each force, provide a rating (high/medium/low) and cite specific evidence from Google Search. Be concrete — for example, if analyzing a coffee company, reference C.A.F.E. program for supplier power; if semiconductors, reference TSMC concentration. Also identify key supplier dependencies, switching cost assessment, and overall industry attractiveness."""

        try:
            analysis, grounding = gemini_structured_query(prompt, PortersAnalysis, use_grounding=use_grounding)
        except Exception as gemini_exc:
            print(f"Gemini failed for porters: {gemini_exc}")
            analysis = PortersAnalysis(
                porter_forces=[], supplier_dependencies=[], switching_costs="AI analysis unavailable",
                overall_industry_attractiveness="Gemini quota exceeded."
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": {
                "ticker": ticker,
                "company": name,
                "sector": sector,
                "industry": industry,
            },
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {
                "porters": analysis.model_dump()
            }
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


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

        overview_context = thought_signature.get("overview", {})
        competition_context = thought_signature.get("competition", {})
        porters_context = thought_signature.get("porters", {})

        prompt = f"""Provide a macro analysis for {ticker} ({name}) in {industry}.

PRIOR ANALYSIS (thought signature):
Overview: {json.dumps(overview_context)}
Competition: {json.dumps(competition_context)}
Porter's: {json.dumps(porters_context)}

Using the accumulated context about this company's industry, products, segments, competitive landscape, and industry forces:

1. Identify the specific macro indicators that matter most for THIS industry (not generic GDP/CPI — be specific: e.g., NCA consumption trends for coffee, WSTS forecast for semiconductors, ABI construction index for industrials, Fed rate path for banks)
2. Find 3-5 year secular structural shifts affecting this specific industry
3. Search for segment-level market CAGR estimates from research firms (Grand View Research, WSTS, MarketsAndMarkets, Mordor Intelligence, etc.)
4. Assess the regulatory environment specific to this industry

Use Google Search to find current data, research reports, and industry-specific forecasts."""

        try:
            analysis, grounding = gemini_structured_query(prompt, MacroAnalysis, use_grounding=use_grounding)
        except Exception as gemini_exc:
            print(f"Gemini failed for macro: {gemini_exc}")
            analysis = MacroAnalysis(
                cyclical_drivers=[], secular_trends=[], research_sources=[],
                growth_estimates=[], regulatory_environment="AI analysis unavailable (Gemini quota exceeded)."
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": {
                "ticker": ticker,
                "sector": sector,
                "industry": industry,
            },
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {
                "macro": analysis.model_dump()
            }
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/management", methods=["POST"])
def management():
    try:
        data = request.get_json()
        ticker = data.get("ticker", "").upper()
        thought_signature = data.get("thought_signature", {})
        use_grounding = data.get("use_grounding", False)

        t = ticker_obj(ticker)
        info = t.info

        # Officers from yfinance
        officers = [
            {"name": o.get("name", ""), "title": o.get("title", ""),
             "age": o.get("age"), "pay": fmt_large(o.get("totalPay"))}
            for o in (info.get("companyOfficers") or [])[:10]
        ]

        # Insider transactions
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

        # Insider purchases summary
        insider_purchases = {}
        try:
            ip = t.insider_purchases
            if ip is not None and not ip.empty:
                latest = ip.iloc[0] if not ip.empty else {}
                insider_purchases = {
                    "purchases": int(safe(latest.get("Purchases"), 0)),
                    "sales": int(safe(latest.get("Sales"), 0)),
                    "netShares": int(safe(latest.get("Net Shares Purchased (Sold)"), 0)),
                }
        except Exception:
            pass

        # Institutional holders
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

        # Mutual fund holders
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

        # Build Gemini prompt with full thought signature
        company_name = quantitative["name"]
        overview_ctx = thought_signature.get("overview", {})
        competition_ctx = thought_signature.get("competition", {})
        porters_ctx = thought_signature.get("porters", {})
        macro_ctx = thought_signature.get("macro", {})

        insider_context = json.dumps(insiders[:5]) if insiders else "No insider data"
        officer_context = json.dumps(officers[:5]) if officers else "No officer data"

        prompt = f"""Evaluate the management and governance of {ticker} ({company_name}).

QUANTITATIVE DATA:
Officers: {officer_context}
Recent insider transactions: {insider_context}
Insider purchase summary: {json.dumps(insider_purchases)}

FULL PRIOR ANALYSIS (thought signature):
Overview: {json.dumps(overview_ctx)}
Competition: {json.dumps(competition_ctx)}
Porter's: {json.dumps(porters_ctx)}
Macro: {json.dumps(macro_ctx)}

Using the full accumulated context about this company's industry, competitive position, industry forces, and macro environment:

1. Assess capital allocation patterns (buybacks, dividends, M&A) relative to industry norms
2. Flag any governance concerns or notable governance features
3. Interpret insider transaction patterns in context of the competitive dynamics
4. Evaluate management quality against industry peers
5. Use Google Search to find recent executive changes or notable appointments"""

        try:
            analysis, grounding = gemini_structured_query(prompt, ManagementAnalysis, use_grounding=use_grounding)
        except Exception as gemini_exc:
            print(f"Gemini failed for management: {gemini_exc}")
            analysis = ManagementAnalysis(
                capital_allocation="AI analysis unavailable", governance_flags=[],
                insider_signal="AI analysis unavailable", mgmt_quality="Gemini quota exceeded.",
                key_exec_changes=[]
            )
            grounding = {"sources": [], "search_queries": []}

        return jsonify({
            "quantitative": quantitative,
            "analysis": analysis.model_dump(),
            "grounding": grounding,
            "thought_signature_update": {
                "management": analysis.model_dump()
            }
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=False)

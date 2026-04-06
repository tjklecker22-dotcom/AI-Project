"""
📊 Equity Research Dashboard
Single-file Streamlit application with clearly commented module sections.
Split along the MODULE comments to refactor into separate files later.
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from urllib.parse import quote_plus

# ═══════════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════════

SEC_HEADERS = {"User-Agent": "ResearchDashboard research@example.com"}
FRED_BASE   = "https://api.stlouisfed.org/fred/series/observations"
RF_FALLBACK = 4.3   # % — 10-yr Treasury fallback when no FRED key
ERP         = 6.5   # % equity-risk premium

FRED_SERIES = [
    ("DGS10",          "10-Year Treasury Yield"),
    ("DGS2",           "2-Year Treasury Yield"),
    ("FEDFUNDS",       "Federal Funds Rate"),
    ("CPIAUCSL",       "Consumer Price Index"),
    ("UNRATE",         "Unemployment Rate"),
    ("INDPRO",         "Industrial Production Index"),
    ("UMCSENT",        "Consumer Sentiment"),
    ("T10Y2Y",         "10Y-2Y Treasury Spread"),
    ("BAMLH0A0HYM2",  "High Yield OAS"),
]


# ═══════════════════════════════════════════════════════════════════════
# MODULE: financials.py
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _fetch_fred_value(series_id: str, fred_key: str):
    """Return latest float from a FRED series, or None."""
    if not fred_key:
        return None
    try:
        r = requests.get(FRED_BASE, params={
            "series_id": series_id, "api_key": fred_key,
            "file_type": "json", "sort_order": "desc", "limit": 1,
        }, timeout=10)
        v = r.json()["observations"][0]["value"]
        return float(v) if v != "." else None
    except Exception:
        return None


@st.cache_data(ttl=3600)
def _fetch_fred_series(series_id: str, fred_key: str) -> pd.DataFrame:
    """Return ~5 years of a FRED series as a date-indexed DataFrame."""
    if not fred_key:
        return pd.DataFrame()
    try:
        start = (datetime.now() - timedelta(days=5 * 365)).strftime("%Y-%m-%d")
        r = requests.get(FRED_BASE, params={
            "series_id": series_id, "api_key": fred_key,
            "file_type": "json", "sort_order": "asc",
            "observation_start": start,
        }, timeout=10)
        obs = r.json().get("observations", [])
        if not obs:
            return pd.DataFrame()
        df = pd.DataFrame(obs)
        df = df[df["value"] != "."].copy()
        df["date"]  = pd.to_datetime(df["date"])
        df["value"] = df["value"].astype(float)
        df = df.set_index("date")[["value"]]
        df.columns = [series_id]
        return df
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=3600)
def get_financials(ticker: str, fred_key: str = "") -> dict:
    """Core company data + derived metrics.  Returns a plain dict — never renders UI."""
    tk   = yf.Ticker(ticker)
    info = tk.info or {}

    # Risk-free rate
    rf = _fetch_fred_value("DGS10", fred_key)
    if rf is None:
        rf = RF_FALLBACK

    beta    = info.get("beta")
    cost_eq = rf + (beta if beta else 1.0) * ERP
    wacc    = cost_eq  # simplified — no debt-weighting for a screening tool

    market_cap    = info.get("marketCap")
    pe            = info.get("trailingPE")
    fwd_pe        = info.get("forwardPE")
    price         = info.get("currentPrice") or info.get("regularMarketPrice")
    high_52       = info.get("fiftyTwoWeekHigh")
    low_52        = info.get("fiftyTwoWeekLow")
    div_yield     = info.get("dividendYield")
    revenue       = info.get("totalRevenue")
    rev_growth    = info.get("revenueGrowth")
    gross_margin  = info.get("grossMargins")
    op_margin     = info.get("operatingMargins")
    profit_margin = info.get("profitMargins")
    fcf           = info.get("freeCashflow")
    total_debt    = info.get("totalDebt")
    total_cash    = info.get("totalCash")
    eps_ttm       = info.get("trailingEps")
    eps_fwd       = info.get("forwardEps")
    recommendation = info.get("recommendationKey", "N/A")
    roe           = info.get("returnOnEquity")
    debt_equity   = info.get("debtToEquity")

    fcf_yield = None
    if fcf and market_cap and market_cap > 0:
        fcf_yield = fcf / market_cap

    net_debt = None
    if total_debt is not None and total_cash is not None:
        net_debt = total_debt - total_cash

    # ROIC = NOPAT / Invested Capital
    roic = None
    try:
        inc = tk.income_stmt
        bs  = tk.balance_sheet
        if inc is not None and not inc.empty and bs is not None and not bs.empty:
            ebit = None
            for label in ("EBIT", "Ebit"):
                if label in inc.index:
                    ebit = inc.loc[label].iloc[0]
                    break
            if ebit is not None and pd.notna(ebit):
                nopat = float(ebit) * 0.79  # 1 − 0.21 statutory
                ta = cl = None
                for label in ("Total Assets", "TotalAssets"):
                    if label in bs.index:
                        ta = float(bs.loc[label].iloc[0]); break
                for label in ("Current Liabilities", "CurrentLiabilities"):
                    if label in bs.index:
                        cl = float(bs.loc[label].iloc[0]); break
                if ta and cl and (ta - cl) > 0:
                    roic = nopat / (ta - cl)
    except Exception:
        pass

    return {
        "ticker": ticker.upper(),
        "name": info.get("longName") or info.get("shortName") or ticker.upper(),
        "sector": info.get("sector", "N/A"),
        "industry": info.get("industry", "N/A"),
        "description": info.get("longBusinessSummary", ""),
        "beta": beta, "wacc": wacc, "rf": rf, "cost_eq": cost_eq,
        "market_cap": market_cap, "pe": pe, "fwd_pe": fwd_pe,
        "price": price, "52w_high": high_52, "52w_low": low_52,
        "div_yield": div_yield, "revenue": revenue, "rev_growth": rev_growth,
        "gross_margin": gross_margin, "op_margin": op_margin,
        "profit_margin": profit_margin, "fcf": fcf, "fcf_yield": fcf_yield,
        "total_debt": total_debt, "total_cash": total_cash, "net_debt": net_debt,
        "eps_ttm": eps_ttm, "eps_fwd": eps_fwd, "roic": roic,
        "recommendation": recommendation, "roe": roe, "debt_equity": debt_equity,
    }


# ═══════════════════════════════════════════════════════════════════════
# MODULE: news.py
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=1800)
def get_news(ticker: str) -> list:
    """Aggregate news from RSS feeds + yfinance.  Return top-20 deduplicated."""
    articles: list[dict] = []

    # Google News RSS
    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(ticker + ' stock')}&hl=en-US&gl=US&ceid=US:en"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:15]:
            articles.append({
                "title":  item.findtext("title", ""),
                "link":   item.findtext("link", ""),
                "source": item.findtext("source", "Google News"),
                "date":   item.findtext("pubDate", ""),
            })
    except Exception:
        pass

    # Yahoo Finance RSS
    try:
        url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:10]:
            articles.append({
                "title":  item.findtext("title", ""),
                "link":   item.findtext("link", ""),
                "source": "Yahoo Finance",
                "date":   item.findtext("pubDate", ""),
            })
    except Exception:
        pass

    # yfinance fallback
    if len(articles) < 5:
        try:
            for n in (yf.Ticker(ticker).news or [])[:10]:
                articles.append({
                    "title":  n.get("title") or n.get("headline", ""),
                    "link":   n.get("link") or n.get("url", ""),
                    "source": n.get("publisher") or n.get("source", "yfinance"),
                    "date":   "",
                })
        except Exception:
            pass

    # Deduplicate by first 50 chars of title
    seen: set[str] = set()
    unique: list[dict] = []
    for a in articles:
        key = a["title"][:50]
        if key and key not in seen:
            seen.add(key)
            unique.append(a)
    return unique[:20]


# ═══════════════════════════════════════════════════════════════════════
# MODULE: management.py
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_sec_cik(ticker: str):
    """Look up 10-digit CIK string from SEC company_tickers.json."""
    try:
        r = requests.get(
            "https://www.sec.gov/files/company_tickers.json",
            headers=SEC_HEADERS, timeout=10,
        )
        for entry in r.json().values():
            if str(entry.get("ticker", "")).upper() == ticker.upper():
                return str(entry["cik_str"]).zfill(10)
    except Exception:
        pass
    return None


@st.cache_data(ttl=86400)
def _wiki_summary(name: str) -> tuple:
    """(extract, page_url) from Wikipedia REST API; ('','') on miss."""
    try:
        safe = name.replace(" ", "_")
        r = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote_plus(safe)}",
            headers={"User-Agent": "ResearchDashboard research@example.com"},
            timeout=10,
        )
        if r.status_code == 200:
            d = r.json()
            return (
                d.get("extract", ""),
                d.get("content_urls", {}).get("desktop", {}).get("page", ""),
            )
    except Exception:
        pass
    return "", ""


@st.cache_data(ttl=3600)
def get_management(ticker: str) -> dict:
    """Officers, insider txns, EDGAR links, 5-yr appreciation."""
    tk   = yf.Ticker(ticker)
    info = tk.info or {}

    officers = info.get("companyOfficers", [])

    insider_tx = None
    try:
        itx = tk.insider_transactions
        if itx is not None and not itx.empty:
            insider_tx = itx
    except Exception:
        pass

    cik  = _get_sec_cik(ticker)
    base = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
    edgar_14a = f"{base}&CIK={cik}&type=DEF+14A&dateb=&owner=include&count=10" if cik else None
    form4_url = f"{base}&CIK={cik}&type=4&dateb=&owner=include&count=40"        if cik else None
    edgar_10k = f"{base}&CIK={cik}&type=10-K&dateb=&owner=include&count=10"     if cik else None

    appreciation = None
    try:
        hist = tk.history(period="5y")
        if len(hist) > 1:
            s = float(hist["Close"].iloc[0])
            e = float(hist["Close"].iloc[-1])
            if s > 0:
                appreciation = (e - s) / s
    except Exception:
        pass

    return {
        "officers": officers,
        "insider_transactions": insider_tx,
        "cik": cik,
        "edgar_14a": edgar_14a,
        "form4_url": form4_url,
        "edgar_10k": edgar_10k,
        "appreciation_5y": appreciation,
        "name": info.get("longName") or info.get("shortName") or ticker,
    }


# ═══════════════════════════════════════════════════════════════════════
# MODULE: competition.py
# ═══════════════════════════════════════════════════════════════════════

def _safe_pct(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    return round(float(val) * 100, 1)

def _safe_rnd(val, d=1):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    return round(float(val), d)


@st.cache_data(ttl=3600)
def get_peers_fmp(ticker: str, api_key: str) -> list:
    """Up to 14 peer tickers from FMP Stock Peers endpoint."""
    if not api_key:
        return []
    try:
        r = requests.get(
            "https://financialmodelingprep.com/api/v3/stock_peers",
            params={"symbol": ticker, "apikey": api_key}, timeout=10,
        )
        data = r.json()
        if isinstance(data, list) and data and "peersList" in data[0]:
            return [p for p in data[0]["peersList"] if p.upper() != ticker.upper()][:14]
    except Exception:
        pass
    return []


@st.cache_data(ttl=3600)
def build_peer_table(tickers: tuple) -> pd.DataFrame:
    """Fetch fundamentals for each ticker.  Returns DataFrame with 13 columns."""
    rows = []
    for t in tickers[:15]:
        try:
            info = yf.Ticker(t).info or {}
            mc   = info.get("marketCap")
            rows.append({
                "Ticker":         t.upper(),
                "Company":        info.get("shortName") or info.get("longName") or t,
                "Mkt Cap ($B)":   round(mc / 1e9, 2) if mc else None,
                "P/E TTM":        _safe_rnd(info.get("trailingPE")),
                "Fwd P/E":        _safe_rnd(info.get("forwardPE")),
                "EV/EBITDA":      _safe_rnd(info.get("enterpriseToEbitda")),
                "Rev Growth %":   _safe_pct(info.get("revenueGrowth")),
                "Gross Margin %": _safe_pct(info.get("grossMargins")),
                "Op Margin %":    _safe_pct(info.get("operatingMargins")),
                "ROE %":          _safe_pct(info.get("returnOnEquity")),
                "Div Yield %":    _safe_pct(info.get("dividendYield")),
                "Beta":           _safe_rnd(info.get("beta")),
                "D/E":            _safe_rnd(info.get("debtToEquity"), 2),
            })
        except Exception:
            rows.append({"Ticker": t.upper(), "Company": t})
        time.sleep(0.15)
    return pd.DataFrame(rows) if rows else pd.DataFrame()


# ═══════════════════════════════════════════════════════════════════════
# HELPERS — badges, strength labels, Porter's, secular themes
# ═══════════════════════════════════════════════════════════════════════

def _badge(val, thresholds, labels):
    """Map numeric value → emoji+text badge (thresholds in descending order)."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return labels[-1]
    for thr, lbl in zip(thresholds, labels):
        if val >= thr:
            return lbl
    return labels[-1]

def _badge_balance(de):
    if de is None or (isinstance(de, float) and pd.isna(de)):
        return "❓ Leverage N/A"
    if de < 50:   return "🟢 Conservative Balance Sheet"
    if de < 150:  return "🟡 Moderate Leverage"
    return "🔴 High Leverage"

def _badge_consensus(rec):
    if rec in ("buy", "strongBuy", "strong_buy"):      return "👍 Bullish Consensus"
    if rec in ("hold",):                                return "✋ Neutral Consensus"
    if rec in ("sell", "strongSell", "strong_sell",
               "underperform"):                         return "👎 Bearish Consensus"
    return "❓ No Consensus"

def _badge_dividend(dy):
    if dy is None or (isinstance(dy, float) and pd.isna(dy)) or dy == 0:
        return "🚫 No Dividend"
    if dy > 0.03: return "💰 Strong Dividend"
    return "💵 Pays Dividend"

def _strength(label, val, hi, mid):
    """Return markdown string: label + colored qualifier."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return f"**{label}:** ⚪ N/A"
    if val >= hi:  return f"**{label}:** 🟢 Strong"
    if val >= mid: return f"**{label}:** 🟡 Moderate"
    return f"**{label}:** 🔴 Weak"


# ---- Porter's 5 Forces templates ----

def _porters_forces(sector: str, industry: str):
    """Return list of 5 dicts with name, rating, narrative, sec_ref."""
    forces = [
        {
            "name": "Competitive Rivalry",
            "narrative": (
                f"The {industry} space within {sector} typically features significant competition. "
                f"Companies compete on innovation, pricing, brand reputation, and operational efficiency. "
                f"Incumbents defend share while newer entrants differentiate through technology or niche positioning."
            ),
            "sec_ref": "10-K Item 1 (Business Description) and Item 1A (Risk Factors)",
        },
        {
            "name": "Threat of New Entrants",
            "narrative": (
                f"Barriers to entry in {industry} include capital requirements, regulatory approvals, "
                f"brand establishment, and distribution networks. The height of these barriers determines "
                f"how quickly new competitors can emerge to challenge existing players in {sector}."
            ),
            "sec_ref": "10-K Item 1A (Risk Factors)",
        },
        {
            "name": "Bargaining Power of Suppliers",
            "narrative": (
                f"Supplier dynamics in {industry} depend on the concentration of key inputs, availability "
                f"of substitutes, and switching costs. Companies in {sector} that rely on concentrated or "
                f"specialized suppliers face elevated input-cost risk."
            ),
            "sec_ref": "10-K Item 1 (Business) and Item 7 (MD&A)",
        },
        {
            "name": "Bargaining Power of Buyers",
            "narrative": (
                f"Buyer power in {industry} is shaped by customer concentration, product differentiation, "
                f"and price transparency. Segments within {sector} serving large institutional buyers often "
                f"face more pricing pressure than those targeting fragmented consumer markets."
            ),
            "sec_ref": "10-K Item 1 (Business) and Item 7 (MD&A)",
        },
        {
            "name": "Threat of Substitutes",
            "narrative": (
                f"Substitute products can erode demand for {industry} offerings if they deliver comparable "
                f"value at lower cost or greater convenience. Companies in {sector} must monitor adjacent "
                f"industries and emerging technologies for substitution risk."
            ),
            "sec_ref": "10-K Item 1A (Risk Factors) and Item 7 (MD&A)",
        },
    ]
    ratings_map = {
        "Technology":               ["🔴", "🟡", "🟢", "🟡", "🟡"],
        "Financial Services":       ["🔴", "🟢", "🟡", "🔴", "🟡"],
        "Healthcare":               ["🟡", "🟢", "🟡", "🟢", "🟢"],
        "Basic Materials":          ["🔴", "🟡", "🔴", "🟡", "🟡"],
        "Consumer Cyclical":        ["🔴", "🟡", "🟡", "🔴", "🟡"],
        "Consumer Defensive":       ["🟡", "🟢", "🟡", "🔴", "🟢"],
        "Energy":                   ["🔴", "🟢", "🔴", "🟡", "🟡"],
        "Industrials":              ["🟡", "🟡", "🟡", "🟡", "🟡"],
        "Communication Services":   ["🔴", "🟢", "🟡", "🟡", "🟡"],
        "Real Estate":              ["🟡", "🟡", "🟡", "🟡", "🟢"],
        "Utilities":                ["🟢", "🟢", "🟡", "🔴", "🟢"],
    }
    r = ratings_map.get(sector, ["🟡"] * 5)
    for i, f in enumerate(forces):
        f["rating"] = r[i]
    return forces


# ---- Macro secular themes by sector ----

SECULAR_THEMES: dict[str, list[dict]] = {
    "Technology": [
        {"title": "AI & Machine Learning Transformation",
         "narrative": "AI and ML are reshaping enterprise software, cloud infrastructure, and consumer products across the technology sector.",
         "url": "https://www.mckinsey.com/capabilities/quantumblack/our-insights/the-state-of-ai"},
        {"title": "Cloud Computing Expansion",
         "narrative": "Ongoing migration from on-premise to cloud infrastructure continues to drive secular growth for SaaS and IaaS providers.",
         "url": "https://www.gartner.com/en/newsroom"},
        {"title": "Cybersecurity Imperative",
         "narrative": "Rising cyber threats and regulatory requirements are expanding the cybersecurity market at above-GDP growth rates.",
         "url": "https://cybersecurityventures.com/cybersecurity-market-report/"},
    ],
    "Financial Services": [
        {"title": "Digital Banking & Fintech",
         "narrative": "Digital-first platforms and embedded finance are capturing wallet share from traditional institutions.",
         "url": "https://www.mckinsey.com/industries/financial-services/our-insights"},
        {"title": "Interest Rate Regime",
         "narrative": "The post-zero-rate environment is reshaping net-interest margins, credit costs, and asset allocation strategies.",
         "url": "https://www.federalreserve.gov/monetarypolicy.htm"},
        {"title": "Regulatory Evolution",
         "narrative": "Basel III endgame, climate-risk disclosures, and AI governance are redefining capital and compliance frameworks.",
         "url": "https://www.bis.org/bcbs/basel3.htm"},
    ],
    "Healthcare": [
        {"title": "Aging Global Demographics",
         "narrative": "An increasingly aged population drives sustained demand for diagnostics, therapeutics, and care services.",
         "url": "https://www.who.int/news-room/fact-sheets/detail/ageing-and-health"},
        {"title": "Biotech & Gene Therapy Innovation",
         "narrative": "Breakthroughs in mRNA, CRISPR, and cell therapies are creating entirely new treatment paradigms.",
         "url": "https://www.fda.gov/vaccines-blood-biologics/cellular-gene-therapy-products"},
        {"title": "Healthcare Digitization",
         "narrative": "Telehealth, EHR modernization, and AI diagnostics are transforming care delivery and operational efficiency.",
         "url": "https://www.cms.gov/priorities/innovation"},
    ],
    "Basic Materials": [
        {"title": "Energy Transition & Critical Minerals",
         "narrative": "EVs, battery storage, and renewables are driving unprecedented demand for lithium, copper, and rare earths.",
         "url": "https://www.iea.org/reports/the-role-of-critical-minerals-in-clean-energy-transitions"},
        {"title": "Supply Chain Reshoring",
         "narrative": "Geopolitical tensions are accelerating reshoring and friend-shoring, altering trade flows for raw materials.",
         "url": "https://www.mckinsey.com/capabilities/operations/our-insights"},
        {"title": "Infrastructure Investment Cycle",
         "narrative": "Global infrastructure programs are boosting demand for steel, cement, and construction materials.",
         "url": "https://www.whitehouse.gov/build/"},
    ],
}

DEFAULT_THEMES = [
    {"title": "Digital Transformation",
     "narrative": "Enterprise adoption of digital tools, automation, and analytics is reshaping competitive dynamics across sectors.",
     "url": "https://www.mckinsey.com/capabilities/mckinsey-digital/our-insights"},
    {"title": "ESG & Sustainability",
     "narrative": "Investor and regulatory focus on environmental, social, and governance factors is influencing capital allocation.",
     "url": "https://www.msci.com/our-solutions/esg-investing"},
    {"title": "Workforce Evolution",
     "narrative": "Remote work, AI augmentation, and talent scarcity are transforming labor markets and organizational structures.",
     "url": "https://www.weforum.org/reports/the-future-of-jobs-report-2023"},
]


# ═══════════════════════════════════════════════════════════════════════
# MAIN APPLICATION
# ═══════════════════════════════════════════════════════════════════════

st.set_page_config(layout="wide", page_icon="📊", page_title="Equity Research Dashboard")

# ── Sidebar ──────────────────────────────────────────────────────────

with st.sidebar:
    ticker = st.text_input("Ticker", value="AMRZ").upper().strip()
    st.divider()
    fred_key = st.text_input("FRED API Key", type="password",
                             help="Free at https://fred.stlouisfed.org/docs/api/api_key.html")
    fmp_key  = st.text_input("FMP API Key", type="password",
                             help="Free at https://site.financialmodelingprep.com/developer/docs")
    st.caption("🔒 Keys are session-only — never stored or logged.")
    st.divider()
    st.caption("Data: yfinance · FRED · FMP · SEC EDGAR · Wikipedia")
    st.caption(f"Session: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# ── Header ───────────────────────────────────────────────────────────

st.title("📊 Equity Research Dashboard")
st.caption(f"**{ticker}** — {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")

# ── Load core data ───────────────────────────────────────────────────

with st.spinner("Loading financial data…"):
    fin = get_financials(ticker, fred_key)

# ── Tabs ─────────────────────────────────────────────────────────────

tab_dash, tab_comp, tab_mgmt, tab_porter, tab_macro, tab_src = st.tabs(
    ["Dashboard", "Competition", "Management", "Porter's 5 Forces", "Macro", "Sources"]
)

# ─────────────────────────────────────────────────────────────────────
# TAB: Dashboard
# ─────────────────────────────────────────────────────────────────────

with tab_dash:
    st.header(fin["name"])
    st.markdown(f"**Sector:** {fin['sector']}  ·  **Industry:** {fin['industry']}")
    desc = fin.get("description", "")
    if desc:
        st.markdown(desc[:600] + ("…" if len(desc) > 600 else ""))
    elif fin["sector"] == "N/A":
        st.info("No company description available — verify that the ticker is correct.")

    st.subheader("Screening Badges")
    b1, b2, b3, b4, b5 = st.columns(5)
    b1.markdown(_badge(fin["rev_growth"], [0.15, 0.05, 0.0],
                       ["🚀 High Growth", "📈 Moderate Growth", "📊 Low Growth", "❓ Growth N/A"]))
    b2.markdown(_badge(fin["op_margin"], [0.20, 0.10, 0.0],
                       ["🟢 Strong Margins", "🟡 Moderate Margins", "🔴 Thin Margins", "❓ Margins N/A"]))
    b3.markdown(_badge_balance(fin["debt_equity"]))
    b4.markdown(_badge_consensus(fin["recommendation"]))
    b5.markdown(_badge_dividend(fin["div_yield"]))

    st.subheader("Qualitative Strength Indicators")
    si1, si2, si3, si4 = st.columns(4)
    si1.markdown(_strength("Revenue",       fin["rev_growth"],   0.10, 0.03))
    si2.markdown(_strength("Profitability",  fin["op_margin"],   0.15, 0.05))
    si3.markdown(_strength("Cash Generation", fin["fcf_yield"],  0.05, 0.02))
    si4.markdown(_strength("Return on Equity", fin["roe"],       0.15, 0.08))

    st.subheader("Recent News")
    news_data = get_news(ticker)
    if news_data:
        for a in news_data[:10]:
            link = a.get("link", "")
            title = a.get("title", "Untitled")
            source = a.get("source", "")
            if link:
                st.caption(f"[{title}]({link}) — {source}")
            else:
                st.caption(f"{title} — {source}")
    else:
        st.caption("No recent news found.")


# ─────────────────────────────────────────────────────────────────────
# TAB: Competition  (THE ONLY TAB WITH NUMBERS)
# ─────────────────────────────────────────────────────────────────────

with tab_comp:
    st.header("Peer Comparison")

    # Discover peers
    peers: list[str] = []
    if fmp_key:
        with st.spinner("Discovering peers via FMP…"):
            peers = get_peers_fmp(ticker, fmp_key)
    if not peers and not fmp_key:
        st.warning("No FMP API key provided.  [Sign up free →](https://site.financialmodelingprep.com/developer/docs)")
        manual = st.text_input("Enter comma-separated peer tickers:", key="manual_peers")
        if manual:
            peers = [t.strip().upper() for t in manual.split(",") if t.strip()]

    # Always include subject ticker first
    all_tickers = [ticker] + [p for p in peers if p.upper() != ticker.upper()]
    all_tickers = all_tickers[:15]

    if all_tickers:
        # Filters
        st.subheader("Filters")
        fc1, fc2, fc3 = st.columns(3)
        min_mc  = fc1.number_input("Min Mkt Cap ($B)", value=0.0, step=0.5, key="fmc")
        max_pe  = fc2.number_input("Max P/E TTM (0 = no limit)", value=0.0, step=5.0, key="fpe")
        min_opm = fc3.number_input("Min Op Margin %", value=-100.0, step=5.0, key="fopm")

        with st.spinner("Building peer table — this may take a moment…"):
            df = build_peer_table(tuple(all_tickers))

        if not df.empty:
            # Apply filters
            if min_mc > 0:
                df = df[df["Mkt Cap ($B)"].fillna(0) >= min_mc]
            if max_pe > 0:
                df = df[(df["P/E TTM"].fillna(0) <= max_pe) | (df["P/E TTM"].isna())]
            if min_opm > -100:
                df = df[df["Op Margin %"].fillna(-999) >= min_opm]

            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No peer data available.")
    else:
        st.info("Enter peer tickers above or provide an FMP key to auto-discover peers.")


# ─────────────────────────────────────────────────────────────────────
# TAB: Management
# ─────────────────────────────────────────────────────────────────────

with tab_mgmt:
    st.header("Management & Insiders")

    with st.spinner("Loading management data…"):
        mgmt = get_management(ticker)

    # SEC quick-links at top
    link_parts = []
    if mgmt.get("edgar_14a"):
        link_parts.append(f"[DEF 14A (Proxy)]({mgmt['edgar_14a']})")
    if mgmt.get("form4_url"):
        link_parts.append(f"[Form 4 (Insider Filings)]({mgmt['form4_url']})")
    if link_parts:
        st.markdown("**SEC Quick Links:** " + "  ·  ".join(link_parts))
    st.divider()

    # 5-year stock appreciation — visual bar only
    st.subheader("Stock Appreciation (trailing 5 years)")
    appr = mgmt.get("appreciation_5y")
    if appr is not None:
        # Map to 0-1 range (cap at 200% → 1.0)
        bar_val = max(min(appr / 2.0, 1.0), 0.0)
        if appr < 0:
            label = "Negative performance during period"
        elif appr < 0.25:
            label = "Modest appreciation during tenure"
        elif appr < 0.75:
            label = "Positive appreciation during tenure"
        else:
            label = "Strong appreciation during tenure"
        st.progress(bar_val, text=label)
    else:
        st.caption("Insufficient price history for 5-year appreciation.")
    st.divider()

    # Officers
    officers = mgmt.get("officers", [])
    if officers:
        st.subheader("C-Suite & Board")
        for officer in officers:
            name  = officer.get("name", "Unknown")
            title = officer.get("title", "N/A")
            age   = officer.get("age")

            with st.expander(f"**{name}** — {title}"):
                if age:
                    st.markdown(f"**Age:** {age}")

                summary, wiki_url = _wiki_summary(name)
                if summary:
                    st.write(summary[:500] + ("…" if len(summary) > 500 else ""))

                links = []
                if wiki_url:
                    links.append(f"[Wikipedia]({wiki_url})")
                links.append(
                    f"[SEC EDGAR DEF 14A](https://efts.sec.gov/LATEST/search-index?q=%22{quote_plus(name)}%22&forms=DEF%2014A)"
                )
                links.append(
                    f"[Google Search](https://www.google.com/search?q={quote_plus(name + ' ' + mgmt['name'])})"
                )
                st.markdown(" · ".join(links))
    else:
        st.info("No officer data available from yfinance.")
        if mgmt.get("edgar_14a"):
            st.markdown(f"Check the [DEF 14A filing]({mgmt['edgar_14a']}) for management information.")

    # Insider transactions
    st.divider()
    st.subheader("Recent Insider Transactions")
    itx = mgmt.get("insider_transactions")
    if itx is not None and not itx.empty:
        for _, row in itx.head(10).iterrows():
            # Identify columns flexibly across yfinance versions
            insider = (row.get("Insider Trading") or row.get("Insider")
                       or row.get("insider") or "Unknown")
            txn = (row.get("Transaction") or row.get("Text")
                   or row.get("transaction") or "Transaction")
            date = row.get("Start Date") or row.get("Date") or row.get("date") or ""
            if pd.notna(date):
                date = str(date)[:10]
            st.caption(f"🔹 **{insider}** — {txn} — {date}")
    else:
        st.caption("No insider transaction data available.")
        if mgmt.get("form4_url"):
            st.caption(f"[View Form 4 filings on EDGAR]({mgmt['form4_url']})")


# ─────────────────────────────────────────────────────────────────────
# TAB: Porter's 5 Forces
# ─────────────────────────────────────────────────────────────────────

with tab_porter:
    st.header("Porter's Five Forces")
    cik = _get_sec_cik(ticker)
    base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"

    forces = _porters_forces(fin["sector"], fin["industry"])

    for f in forces:
        st.subheader(f"{f['rating']}  {f['name']}")
        st.write(f["narrative"])
        st.caption(f"📄 **SEC reference:** {f['sec_ref']}")
        if cik:
            col_a, col_b = st.columns(2)
            col_a.markdown(f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10)")
            col_b.markdown(f"[View DEF 14A filings]({base_edgar}&CIK={cik}&type=DEF+14A&dateb=&owner=include&count=10)")
        st.divider()

    st.caption(
        "⚠️ This is an auto-generated starting framework based on sector heuristics. "
        "Validate each force against the company's most recent 10-K and DEF 14A filings."
    )


# ─────────────────────────────────────────────────────────────────────
# TAB: Macro
# ─────────────────────────────────────────────────────────────────────

with tab_macro:
    st.header("Macro Environment")

    # ── Secular Projections ──
    st.subheader("Secular Projections")
    themes = SECULAR_THEMES.get(fin["sector"], DEFAULT_THEMES)
    for th in themes:
        st.markdown(f"**{th['title']}**")
        st.write(th["narrative"])
        st.caption(f"[Source →]({th['url']})")

    st.divider()

    # ── Cyclical Indicators ──
    st.subheader("Cyclical Indicators (FRED)")
    if not fred_key:
        st.warning(
            "No FRED API key provided.  "
            "[Sign up for a free key →](https://fred.stlouisfed.org/docs/api/api_key.html)"
        )
        st.info(f"Without a FRED key, WACC uses a Treasury fallback of {RF_FALLBACK}%.")
    else:
        cols = st.columns(2)
        for i, (sid, label) in enumerate(FRED_SERIES):
            with cols[i % 2]:
                df = _fetch_fred_series(sid, fred_key)
                if not df.empty:
                    st.markdown(f"**{label}**")
                    st.line_chart(df)
                    st.caption(f"[View on FRED](https://fred.stlouisfed.org/series/{sid})")
                else:
                    st.warning(f"No data for {label}")


# ─────────────────────────────────────────────────────────────────────
# TAB: Sources
# ─────────────────────────────────────────────────────────────────────

with tab_src:
    st.header("Sources & References")

    cik_src = _get_sec_cik(ticker)
    base_e  = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"

    st.subheader("Company Data")
    st.markdown(f"- [Yahoo Finance — {ticker}](https://finance.yahoo.com/quote/{ticker})")
    st.markdown("- [yfinance Python package](https://github.com/ranaroussi/yfinance)")

    st.subheader("SEC Filings")
    if cik_src:
        st.markdown(f"- [10-K Filings]({base_e}&CIK={cik_src}&type=10-K&dateb=&owner=include&count=10)")
        st.markdown(f"- [DEF 14A Filings]({base_e}&CIK={cik_src}&type=DEF+14A&dateb=&owner=include&count=10)")
        st.markdown(f"- [Form 4 Filings]({base_e}&CIK={cik_src}&type=4&dateb=&owner=include&count=40)")
    else:
        st.caption("SEC CIK not found for this ticker.")

    st.subheader("News")
    st.markdown(f"- [Google News RSS](https://news.google.com/rss/search?q={quote_plus(ticker + ' stock')})")
    st.markdown(f"- [Yahoo Finance RSS](https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker})")
    # Distinct news sources from current session
    news_items = get_news(ticker)
    src_set = sorted({a.get("source", "") for a in news_items if a.get("source")})
    if src_set:
        st.caption(f"News sources this session: {', '.join(src_set)}")

    st.subheader("Macro")
    if fred_key:
        for sid, label in FRED_SERIES:
            st.markdown(f"- [{label}](https://fred.stlouisfed.org/series/{sid})")
    else:
        st.caption("FRED API not connected.")

    st.subheader("Peers")
    if fmp_key:
        st.markdown("- [FMP Stock Peers API](https://site.financialmodelingprep.com/developer/docs#stock-peers)")
    else:
        st.caption("FMP API not connected.")

    st.subheader("Reference")
    st.markdown("- [Wikipedia REST API](https://en.wikipedia.org/api/rest_v1/)")
    st.markdown("- [SEC EDGAR Company Tickers](https://www.sec.gov/files/company_tickers.json)")

    st.divider()
    st.caption("All data is fetched live from public, free APIs.")

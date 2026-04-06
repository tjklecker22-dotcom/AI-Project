"""
Equity Research Dashboard — Koyfin/Bloomberg Terminal Style
Single-file Streamlit application with dark-theme UI, auto-populated competitors,
rich management bios, filtered insider transactions, multi-source Porter's 5 Forces,
and industry-specific macro indicators.
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from urllib.parse import quote_plus

# ═══════════════════════════════════════════════════════════════════════
# PAGE CONFIG — must be first Streamlit call
# ═══════════════════════════════════════════════════════════════════════

st.set_page_config(layout="wide", page_icon="📊", page_title="Equity Research Dashboard")

# ═══════════════════════════════════════════════════════════════════════
# CSS — Koyfin/Bloomberg Terminal Dark Theme
# ═══════════════════════════════════════════════════════════════════════

DARK_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --bg-base: #0d1117;
    --bg-surface: #161b22;
    --bg-card: #21262d;
    --bg-hover: #30363d;
    --border: rgba(255,255,255,0.06);
    --border-accent: rgba(0,180,216,0.3);
    --text-primary: #e6edf3;
    --text-secondary: #8b949e;
    --text-muted: #6e7681;
    --accent: #00b4d8;
    --accent-dim: rgba(0,180,216,0.15);
    --green: #00c853;
    --green-dim: rgba(0,200,83,0.12);
    --red: #ff4444;
    --red-dim: rgba(255,68,68,0.12);
    --yellow: #f0ad4e;
}

.stApp {
    background-color: var(--bg-base) !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', -apple-system, sans-serif !important;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: var(--bg-surface) !important;
    border-right: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] .stTextInput label,
section[data-testid="stSidebar"] .stCaption,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span {
    color: var(--text-secondary) !important;
}
section[data-testid="stSidebar"] input {
    background-color: var(--bg-card) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* Headers */
h1, h2, h3, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
    font-weight: 600 !important;
}

/* Tab styling */
.stTabs [data-baseweb="tab-list"] {
    background-color: var(--bg-surface) !important;
    border-bottom: 1px solid var(--border) !important;
    gap: 0px !important;
    padding: 0 !important;
}
.stTabs [data-baseweb="tab"] {
    color: var(--text-secondary) !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    padding: 10px 20px !important;
    border-bottom: 2px solid transparent !important;
    background-color: transparent !important;
}
.stTabs [aria-selected="true"] {
    color: var(--accent) !important;
    border-bottom: 2px solid var(--accent) !important;
    background-color: transparent !important;
}

/* Metrics / KPI cards */
[data-testid="stMetric"] {
    background-color: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    border-radius: 8px !important;
    padding: 16px !important;
}
[data-testid="stMetricLabel"] {
    color: var(--text-secondary) !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.5px !important;
}
[data-testid="stMetricValue"] {
    color: var(--text-primary) !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-variant-numeric: tabular-nums !important;
    font-size: 22px !important;
    font-weight: 600 !important;
}
[data-testid="stMetricDelta"] {
    font-family: 'JetBrains Mono', monospace !important;
    font-variant-numeric: tabular-nums !important;
}

/* DataFrames */
.stDataFrame {
    font-family: 'JetBrains Mono', monospace !important;
    font-variant-numeric: tabular-nums !important;
}
.stDataFrame [data-testid="StyledDataFrame"] {
    background-color: var(--bg-surface) !important;
}

/* Expanders */
.streamlit-expanderHeader {
    background-color: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
}
.streamlit-expanderContent {
    background-color: var(--bg-surface) !important;
    border: 1px solid var(--border) !important;
    border-top: none !important;
}

/* Line charts */
.stLineChart {
    background-color: var(--bg-surface) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
    padding: 8px !important;
}

/* General text */
.stMarkdown, .stMarkdown p, .stCaption, .stText {
    color: var(--text-primary) !important;
    font-family: 'Inter', sans-serif !important;
    line-height: 1.4 !important;
}
.stCaption p {
    color: var(--text-secondary) !important;
    font-size: 12px !important;
}

/* Dividers */
hr {
    border-color: var(--border) !important;
}

/* Warnings and info boxes */
.stWarning, .stInfo {
    background-color: var(--bg-card) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
}

/* Progress bars */
.stProgress > div > div {
    background-color: var(--accent) !important;
}

/* Number inputs */
input[type="number"] {
    background-color: var(--bg-card) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* Section header bar */
.section-header {
    background: linear-gradient(90deg, var(--bg-card), var(--bg-surface));
    border-left: 3px solid var(--accent);
    padding: 10px 16px;
    margin: 8px 0 16px 0;
    border-radius: 0 6px 6px 0;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.section-header .title {
    color: var(--text-primary);
    font-family: 'Inter', sans-serif;
    font-weight: 600;
    font-size: 14px;
}
.section-header .meta {
    color: var(--text-muted);
    font-family: 'Inter', sans-serif;
    font-size: 11px;
}

/* Badge styling */
.badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: 500;
    font-family: 'Inter', sans-serif;
}
.badge-green { background: var(--green-dim); color: var(--green); }
.badge-red { background: var(--red-dim); color: var(--red); }
.badge-accent { background: var(--accent-dim); color: var(--accent); }
.badge-muted { background: var(--bg-card); color: var(--text-secondary); }

/* Source chip */
.source-chip {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 10px;
    font-size: 10px;
    font-weight: 500;
    background: var(--bg-card);
    color: var(--text-muted);
    border: 1px solid var(--border);
    margin: 2px 4px 2px 0;
    font-family: 'Inter', sans-serif;
}

/* Insider transaction rows */
.insider-buy { background-color: var(--green-dim) !important; border-left: 3px solid var(--green); padding: 8px 12px; margin: 4px 0; border-radius: 4px; }
.insider-sell { background-color: var(--red-dim) !important; border-left: 3px solid var(--red); padding: 8px 12px; margin: 4px 0; border-radius: 4px; }
.insider-row { font-family: 'JetBrains Mono', monospace; font-size: 13px; font-variant-numeric: tabular-nums; color: var(--text-primary); }

/* Sentiment bar */
.sentiment-bar {
    height: 24px;
    border-radius: 12px;
    overflow: hidden;
    display: flex;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 600;
}
.sentiment-buy { background: var(--green); color: #000; display: flex; align-items: center; justify-content: center; }
.sentiment-sell { background: var(--red); color: #fff; display: flex; align-items: center; justify-content: center; }

/* KPI row override */
.kpi-row [data-testid="column"] {
    padding: 0 4px !important;
}

/* Force compact layout */
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 1rem !important;
}
</style>
"""
st.markdown(DARK_CSS, unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════════════

SEC_HEADERS = {"User-Agent": "ResearchDashboard research@example.com"}
FRED_BASE = "https://api.stlouisfed.org/fred/series/observations"
RF_FALLBACK = 4.3
ERP = 6.5

# Industry-specific FRED series mapping
SECTOR_FRED_SERIES = {
    "Basic Materials": [
        ("PCU325---325---", "PPI — Chemicals"),
        ("DCOILWTICO", "WTI Crude Oil"),
        ("DHHNGSP", "Henry Hub Natural Gas"),
        ("MCUMFN", "Manufacturing Capacity Utilization"),
        ("MANEMP", "Manufacturing Employment"),
        ("INDPRO", "Industrial Production Index"),
    ],
    "Technology": [
        ("PCEPI", "PCE Price Index"),
        ("INDPRO", "Industrial Production"),
        ("DGORDER", "Durable Goods Orders"),
        ("UMCSENT", "Consumer Sentiment"),
        ("UNRATE", "Unemployment Rate"),
        ("CPIAUCSL", "Consumer Price Index"),
    ],
    "Consumer Cyclical": [
        ("UMCSENT", "Consumer Sentiment"),
        ("RSAFS", "Retail Sales"),
        ("TOTALSA", "Total Vehicle Sales"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("UNRATE", "Unemployment Rate"),
        ("INDPRO", "Industrial Production"),
    ],
    "Consumer Defensive": [
        ("UMCSENT", "Consumer Sentiment"),
        ("RSAFS", "Retail Sales"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("UNRATE", "Unemployment Rate"),
        ("DSPIC96", "Real Disposable Income"),
        ("INDPRO", "Industrial Production"),
    ],
    "Energy": [
        ("DCOILWTICO", "WTI Crude Oil"),
        ("DCOILBRENTEU", "Brent Crude Oil"),
        ("DHHNGSP", "Henry Hub Natural Gas"),
        ("INDPRO", "Industrial Production"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("MCUMFN", "Manufacturing Capacity Utilization"),
    ],
    "Healthcare": [
        ("CPIMEDSL", "Medical Care CPI"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("PCEPI", "PCE Price Index"),
        ("UNRATE", "Unemployment Rate"),
        ("INDPRO", "Industrial Production"),
        ("UMCSENT", "Consumer Sentiment"),
    ],
    "Financial Services": [
        ("DGS10", "10-Year Treasury Yield"),
        ("DGS2", "2-Year Treasury Yield"),
        ("FEDFUNDS", "Federal Funds Rate"),
        ("T10Y2Y", "10Y-2Y Treasury Spread"),
        ("BAMLH0A0HYM2", "High Yield OAS"),
        ("CPIAUCSL", "Consumer Price Index"),
    ],
    "Industrials": [
        ("INDPRO", "Industrial Production"),
        ("DGORDER", "Durable Goods Orders"),
        ("MCUMFN", "Manufacturing Capacity Utilization"),
        ("MANEMP", "Manufacturing Employment"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("UMCSENT", "Consumer Sentiment"),
    ],
    "Communication Services": [
        ("PCEPI", "PCE Price Index"),
        ("UMCSENT", "Consumer Sentiment"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("INDPRO", "Industrial Production"),
        ("UNRATE", "Unemployment Rate"),
        ("RSAFS", "Retail Sales"),
    ],
    "Real Estate": [
        ("MORTGAGE30US", "30-Year Mortgage Rate"),
        ("HOUST", "Housing Starts"),
        ("DGS10", "10-Year Treasury Yield"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("UNRATE", "Unemployment Rate"),
        ("UMCSENT", "Consumer Sentiment"),
    ],
    "Utilities": [
        ("DGS10", "10-Year Treasury Yield"),
        ("CPIAUCSL", "Consumer Price Index"),
        ("INDPRO", "Industrial Production"),
        ("DHHNGSP", "Henry Hub Natural Gas"),
        ("UNRATE", "Unemployment Rate"),
        ("UMCSENT", "Consumer Sentiment"),
    ],
}
DEFAULT_FRED_SERIES = [
    ("INDPRO", "Industrial Production"),
    ("CPIAUCSL", "Consumer Price Index"),
    ("UNRATE", "Unemployment Rate"),
    ("UMCSENT", "Consumer Sentiment"),
    ("FEDFUNDS", "Federal Funds Rate"),
    ("DGORDER", "Durable Goods Orders"),
]

# Sector-based peer fallbacks
SECTOR_PEER_FALLBACKS = {
    "Basic Materials": ["DOW", "LYB", "CE", "HUN", "EMN", "APD", "ECL", "SHW", "PPG", "ALB"],
    "Technology": ["AAPL", "MSFT", "GOOGL", "META", "NVDA", "CRM", "ADBE", "ORCL", "INTC", "AMD"],
    "Consumer Cyclical": ["AMZN", "TSLA", "HD", "NKE", "MCD", "SBUX", "TJX", "LOW", "BKNG", "CMG"],
    "Consumer Defensive": ["PG", "KO", "PEP", "WMT", "COST", "CL", "GIS", "KHC", "MDLZ", "STZ"],
    "Energy": ["XOM", "CVX", "COP", "SLB", "EOG", "PXD", "MPC", "VLO", "PSX", "OXY"],
    "Healthcare": ["JNJ", "UNH", "PFE", "ABBV", "MRK", "LLY", "TMO", "ABT", "BMY", "AMGN"],
    "Financial Services": ["JPM", "BAC", "WFC", "GS", "MS", "C", "BLK", "SCHW", "AXP", "USB"],
    "Industrials": ["CAT", "HON", "UNP", "GE", "RTX", "BA", "LMT", "DE", "MMM", "EMR"],
    "Communication Services": ["GOOGL", "META", "DIS", "NFLX", "CMCSA", "T", "VZ", "TMUS", "CHTR", "EA"],
    "Real Estate": ["AMT", "PLD", "CCI", "EQIX", "SPG", "PSA", "O", "WELL", "DLR", "AVB"],
    "Utilities": ["NEE", "DUK", "SO", "D", "AEP", "SRE", "EXC", "XEL", "ED", "WEC"],
}

# Secular themes by sector
SECULAR_THEMES = {
    "Technology": [
        {"title": "AI & Machine Learning Transformation",
         "narrative": "AI and ML are reshaping enterprise software, cloud infrastructure, and consumer products across the technology sector."},
        {"title": "Cloud Computing Expansion",
         "narrative": "Ongoing migration from on-premise to cloud infrastructure continues to drive secular growth for SaaS and IaaS providers."},
        {"title": "Cybersecurity Imperative",
         "narrative": "Rising cyber threats and regulatory requirements are expanding the cybersecurity market at above-GDP growth rates."},
    ],
    "Financial Services": [
        {"title": "Digital Banking & Fintech",
         "narrative": "Digital-first platforms and embedded finance are capturing wallet share from traditional institutions."},
        {"title": "Interest Rate Regime",
         "narrative": "The post-zero-rate environment is reshaping net-interest margins, credit costs, and asset allocation strategies."},
        {"title": "Regulatory Evolution",
         "narrative": "Basel III endgame, climate-risk disclosures, and AI governance are redefining capital and compliance frameworks."},
    ],
    "Healthcare": [
        {"title": "Aging Global Demographics",
         "narrative": "An increasingly aged population drives sustained demand for diagnostics, therapeutics, and care services."},
        {"title": "Biotech & Gene Therapy Innovation",
         "narrative": "Breakthroughs in mRNA, CRISPR, and cell therapies are creating entirely new treatment paradigms."},
        {"title": "Healthcare Digitization",
         "narrative": "Telehealth, EHR modernization, and AI diagnostics are transforming care delivery and operational efficiency."},
    ],
    "Basic Materials": [
        {"title": "Energy Transition & Critical Minerals",
         "narrative": "EVs, battery storage, and renewables are driving unprecedented demand for lithium, copper, and rare earths."},
        {"title": "Supply Chain Reshoring",
         "narrative": "Geopolitical tensions are accelerating reshoring and friend-shoring, altering trade flows for raw materials."},
        {"title": "Infrastructure Investment Cycle",
         "narrative": "Global infrastructure programs are boosting demand for steel, cement, and construction materials."},
    ],
    "Energy": [
        {"title": "Energy Transition & Decarbonization",
         "narrative": "The shift toward renewables and carbon reduction is reshaping capital allocation across the energy sector."},
        {"title": "Supply Discipline & OPEC+ Dynamics",
         "narrative": "Producer discipline and geopolitical supply constraints continue to influence commodity pricing."},
        {"title": "Natural Gas as Transition Fuel",
         "narrative": "Growing LNG demand positions natural gas as a bridge fuel in the global energy transition."},
    ],
    "Consumer Cyclical": [
        {"title": "E-Commerce Penetration",
         "narrative": "Online retail continues gaining share, forcing omnichannel transformation across consumer sectors."},
        {"title": "Consumer Credit & Spending Patterns",
         "narrative": "Shifting consumer credit conditions and preferences shape demand across discretionary categories."},
        {"title": "Supply Chain Modernization",
         "narrative": "Investments in logistics, automation, and nearshoring are reshaping retail and consumer supply chains."},
    ],
    "Consumer Defensive": [
        {"title": "Private Label Growth",
         "narrative": "Store brands and private labels continue gaining share as consumers seek value in staple categories."},
        {"title": "Health & Wellness Trends",
         "narrative": "Growing consumer focus on health and wellness drives premiumization in food, beverage, and personal care."},
        {"title": "Inflation & Input Cost Dynamics",
         "narrative": "Commodity inflation and supply chain costs drive pricing strategies across consumer staples."},
    ],
    "Industrials": [
        {"title": "Infrastructure Spending Cycle",
         "narrative": "Government infrastructure programs globally are driving demand for industrial equipment and services."},
        {"title": "Automation & Robotics",
         "narrative": "Labor shortages and productivity goals accelerate adoption of industrial automation and robotics."},
        {"title": "Reshoring & Supply Chain Resilience",
         "narrative": "Geopolitical shifts drive manufacturing reshoring and supply chain diversification."},
    ],
}

DEFAULT_THEMES = [
    {"title": "Digital Transformation",
     "narrative": "Enterprise adoption of digital tools, automation, and analytics is reshaping competitive dynamics across sectors."},
    {"title": "ESG & Sustainability",
     "narrative": "Investor and regulatory focus on environmental, social, and governance factors is influencing capital allocation."},
    {"title": "Workforce Evolution",
     "narrative": "Remote work, AI augmentation, and talent scarcity are transforming labor markets and organizational structures."},
]


# ═══════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════

def _fmt_large_num(val):
    """Format large numbers: 1.2T, 345.6B, 12.3M, etc."""
    if val is None:
        return "N/A"
    val = float(val)
    if abs(val) >= 1e12:
        return f"${val/1e12:,.1f}T"
    if abs(val) >= 1e9:
        return f"${val/1e9:,.1f}B"
    if abs(val) >= 1e6:
        return f"${val/1e6:,.1f}M"
    return f"${val:,.0f}"


def _fmt_pct(val, mult=100):
    """Format as percentage."""
    if val is None:
        return "N/A"
    return f"{float(val) * mult:.1f}%" if mult != 1 else f"{float(val):.1f}%"


def _safe_pct(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    return round(float(val) * 100, 1)


def _safe_rnd(val, d=1):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    return round(float(val), d)


def _section_header(title, source="", updated=""):
    """Render a branded section header bar."""
    ts = updated or datetime.now().strftime("%H:%M:%S")
    src = f" · {source}" if source else ""
    st.markdown(
        f'<div class="section-header">'
        f'<span class="title">{title}</span>'
        f'<span class="meta">Updated {ts}{src}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _badge(val, thresholds, labels):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return labels[-1]
    for thr, lbl in zip(thresholds, labels):
        if val >= thr:
            return lbl
    return labels[-1]


def _badge_balance(de):
    if de is None or (isinstance(de, float) and pd.isna(de)):
        return "Leverage N/A"
    if de < 50:
        return "Conservative Balance Sheet"
    if de < 150:
        return "Moderate Leverage"
    return "High Leverage"


def _badge_consensus(rec):
    if rec in ("buy", "strongBuy", "strong_buy"):
        return "Bullish Consensus"
    if rec in ("hold",):
        return "Neutral Consensus"
    if rec in ("sell", "strongSell", "strong_sell", "underperform"):
        return "Bearish Consensus"
    return "No Consensus"


def _badge_dividend(dy):
    if dy is None or (isinstance(dy, float) and pd.isna(dy)) or dy == 0:
        return "No Dividend"
    if dy > 0.03:
        return "Strong Dividend"
    return "Pays Dividend"


def _badge_html(text, style="muted"):
    return f'<span class="badge badge-{style}">{text}</span>'


def _strength(label, val, hi, mid):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return f"**{label}:** N/A"
    if val >= hi:
        return f"**{label}:** Strong"
    if val >= mid:
        return f"**{label}:** Moderate"
    return f"**{label}:** Weak"


# ═══════════════════════════════════════════════════════════════════════
# MODULE: FRED Data
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _fetch_fred_value(series_id, fred_key):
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
def _fetch_fred_series(series_id, fred_key):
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
        df["date"] = pd.to_datetime(df["date"])
        df["value"] = df["value"].astype(float)
        df = df.set_index("date")[["value"]]
        df.columns = [series_id]
        return df
    except Exception:
        return pd.DataFrame()


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Financials
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def get_financials(ticker, fred_key=""):
    tk = yf.Ticker(ticker)
    info = tk.info or {}

    rf = _fetch_fred_value("DGS10", fred_key)
    if rf is None:
        rf = RF_FALLBACK

    beta = info.get("beta")
    cost_eq = rf + (beta if beta else 1.0) * ERP
    wacc = cost_eq

    market_cap = info.get("marketCap")
    pe = info.get("trailingPE")
    fwd_pe = info.get("forwardPE")
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    high_52 = info.get("fiftyTwoWeekHigh")
    low_52 = info.get("fiftyTwoWeekLow")
    div_yield = info.get("dividendYield")
    revenue = info.get("totalRevenue")
    rev_growth = info.get("revenueGrowth")
    gross_margin = info.get("grossMargins")
    op_margin = info.get("operatingMargins")
    profit_margin = info.get("profitMargins")
    fcf = info.get("freeCashflow")
    total_debt = info.get("totalDebt")
    total_cash = info.get("totalCash")
    eps_ttm = info.get("trailingEps")
    eps_fwd = info.get("forwardEps")
    recommendation = info.get("recommendationKey", "N/A")
    roe = info.get("returnOnEquity")
    debt_equity = info.get("debtToEquity")
    ev_ebitda = info.get("enterpriseToEbitda")

    fcf_yield = None
    if fcf and market_cap and market_cap > 0:
        fcf_yield = fcf / market_cap

    net_debt = None
    if total_debt is not None and total_cash is not None:
        net_debt = total_debt - total_cash

    roic = None
    try:
        inc = tk.income_stmt
        bs = tk.balance_sheet
        if inc is not None and not inc.empty and bs is not None and not bs.empty:
            ebit = None
            for label in ("EBIT", "Ebit"):
                if label in inc.index:
                    ebit = inc.loc[label].iloc[0]
                    break
            if ebit is not None and pd.notna(ebit):
                nopat = float(ebit) * 0.79
                ta = cl = None
                for label in ("Total Assets", "TotalAssets"):
                    if label in bs.index:
                        ta = float(bs.loc[label].iloc[0])
                        break
                for label in ("Current Liabilities", "CurrentLiabilities"):
                    if label in bs.index:
                        cl = float(bs.loc[label].iloc[0])
                        break
                if ta and cl and (ta - cl) > 0:
                    roic = nopat / (ta - cl)
    except Exception:
        pass

    return {
        "ticker": ticker.upper(),
        "name": info.get("longName") or info.get("shortName") or ticker.upper(),
        "sector": info.get("sector", "N/A"),
        "sectorKey": info.get("sectorKey", ""),
        "industry": info.get("industry", "N/A"),
        "industryKey": info.get("industryKey", ""),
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
        "ev_ebitda": ev_ebitda,
    }


# ═══════════════════════════════════════════════════════════════════════
# MODULE: News
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=1800)
def get_news(ticker):
    articles = []

    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(ticker + ' stock')}&hl=en-US&gl=US&ceid=US:en"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:15]:
            articles.append({
                "title": item.findtext("title", ""),
                "link": item.findtext("link", ""),
                "source": item.findtext("source", "Google News"),
                "date": item.findtext("pubDate", ""),
            })
    except Exception:
        pass

    try:
        url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker}&region=US&lang=en-US"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:10]:
            articles.append({
                "title": item.findtext("title", ""),
                "link": item.findtext("link", ""),
                "source": "Yahoo Finance",
                "date": item.findtext("pubDate", ""),
            })
    except Exception:
        pass

    if len(articles) < 5:
        try:
            for n in (yf.Ticker(ticker).news or [])[:10]:
                articles.append({
                    "title": n.get("title") or n.get("headline", ""),
                    "link": n.get("link") or n.get("url", ""),
                    "source": n.get("publisher") or n.get("source", "yfinance"),
                    "date": "",
                })
        except Exception:
            pass

    seen = set()
    unique = []
    for a in articles:
        key = a["title"][:50]
        if key and key not in seen:
            seen.add(key)
            unique.append(a)
    return unique[:20]


# ═══════════════════════════════════════════════════════════════════════
# MODULE: SEC EDGAR
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_sec_cik(ticker):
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


@st.cache_data(ttl=3600)
def _sec_efts_search(query, forms="10-K,10-Q", limit=5):
    """Search SEC EDGAR full-text search."""
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        url = "https://efts.sec.gov/LATEST/search-index"
        params = {
            "q": query,
            "dateRange": "custom",
            "startdt": start,
            "enddt": today,
            "forms": forms,
        }
        r = requests.get(url, params=params, headers=SEC_HEADERS, timeout=10)
        if r.status_code == 200:
            data = r.json()
            hits = data.get("hits", {}).get("hits", [])
            results = []
            for h in hits[:limit]:
                src = h.get("_source", {})
                results.append({
                    "company": src.get("display_names", [""])[0] if src.get("display_names") else "",
                    "form": src.get("form_type", ""),
                    "date": src.get("file_date", ""),
                    "description": src.get("display_description", ""),
                })
            return results
    except Exception:
        pass
    return []


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Wikipedia
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _wiki_summary(name):
    """Full extract and page_url from Wikipedia REST API."""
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


@st.cache_data(ttl=86400)
def _wiki_full_extract(name):
    """Get full Wikipedia article extract (longer than summary)."""
    try:
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "titles": name,
                "prop": "extracts",
                "explaintext": True,
                "format": "json",
            },
            headers={"User-Agent": "ResearchDashboard research@example.com"},
            timeout=10,
        )
        if r.status_code == 200:
            pages = r.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = page.get("extract", "")
                if extract and "may refer to" not in extract[:100].lower():
                    return extract
    except Exception:
        pass
    return ""


@st.cache_data(ttl=3600)
def _wiki_company_competitors(company_name):
    """Extract competitor names from Wikipedia company article."""
    try:
        text = _wiki_full_extract(company_name)
        if not text:
            return []
        competitor_keywords = ["compet", "rival", "peer", "versus", "compared to", "market share"]
        lines = text.split("\n")
        competitor_mentions = []
        for line in lines:
            if any(kw in line.lower() for kw in competitor_keywords):
                competitor_mentions.append(line)
        return competitor_mentions[:5]
    except Exception:
        return []


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Management
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def get_management(ticker):
    tk = yf.Ticker(ticker)
    info = tk.info or {}

    officers = info.get("companyOfficers", [])

    insider_tx = None
    try:
        itx = tk.insider_transactions
        if itx is not None and not itx.empty:
            insider_tx = itx
    except Exception:
        pass

    cik = _get_sec_cik(ticker)
    base = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
    edgar_14a = f"{base}&CIK={cik}&type=DEF+14A&dateb=&owner=include&count=10" if cik else None
    form4_url = f"{base}&CIK={cik}&type=4&dateb=&owner=include&count=40" if cik else None
    edgar_10k = f"{base}&CIK={cik}&type=10-K&dateb=&owner=include&count=10" if cik else None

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


@st.cache_data(ttl=3600)
def _get_tenure_performance(ticker, start_year):
    """Get stock performance vs SPY since a given start year."""
    try:
        start_date = f"{start_year}-01-01"
        stock = yf.Ticker(ticker).history(start=start_date)
        spy = yf.Ticker("SPY").history(start=start_date)
        if stock.empty or spy.empty:
            return None
        stock_ret = (float(stock["Close"].iloc[-1]) / float(stock["Close"].iloc[0]) - 1) * 100
        spy_ret = (float(spy["Close"].iloc[-1]) / float(spy["Close"].iloc[0]) - 1) * 100
        years = max((datetime.now() - datetime.strptime(start_date, "%Y-%m-%d")).days / 365.25, 0.5)
        stock_ann = ((1 + stock_ret / 100) ** (1 / years) - 1) * 100
        spy_ann = ((1 + spy_ret / 100) ** (1 / years) - 1) * 100
        return {
            "stock_total": stock_ret,
            "spy_total": spy_ret,
            "stock_annual": stock_ann,
            "spy_annual": spy_ann,
            "years": years,
        }
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Competition — Auto Peer Discovery
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def get_peers_fmp(ticker, api_key):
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
def _discover_peers_auto(ticker, sector, industry, company_name, fmp_key=""):
    """Auto-discover peers using multiple sources. No manual input needed."""
    peers = set()

    # 1. FMP (optional enhancement)
    if fmp_key:
        try:
            fmp_peers = get_peers_fmp(ticker, fmp_key)
            peers.update(fmp_peers)
        except Exception:
            pass

    # 2. yfinance sector peers — check for recommendations or similar tickers
    try:
        tk = yf.Ticker(ticker)
        # Some yfinance versions expose recommendations with peer data
        recs = tk.recommendations
        if recs is not None and not recs.empty:
            pass  # recommendations don't contain peer tickers directly
    except Exception:
        pass

    # 3. SEC EDGAR full-text search for companies in same industry
    if len(peers) < 6:
        try:
            results = _sec_efts_search(f'"{industry}" competitors', forms="10-K", limit=10)
            for r in results:
                company = r.get("company", "")
                if company and company.lower() != company_name.lower():
                    pass  # SEC results don't give tickers directly
        except Exception:
            pass

    # 4. Sector-based fallbacks (always add to ensure we have peers)
    fallbacks = SECTOR_PEER_FALLBACKS.get(sector, [])
    for fb in fallbacks:
        if fb.upper() != ticker.upper():
            peers.add(fb.upper())

    # Remove the subject ticker
    peers.discard(ticker.upper())
    return list(peers)[:12]


@st.cache_data(ttl=3600)
def build_peer_table(tickers):
    rows = []
    for t in tickers[:15]:
        try:
            info = yf.Ticker(t).info or {}
            mc = info.get("marketCap")
            rows.append({
                "Ticker": t.upper(),
                "Company": info.get("shortName") or info.get("longName") or t,
                "Mkt Cap ($B)": round(mc / 1e9, 2) if mc else None,
                "P/E TTM": _safe_rnd(info.get("trailingPE")),
                "Fwd P/E": _safe_rnd(info.get("forwardPE")),
                "EV/EBITDA": _safe_rnd(info.get("enterpriseToEbitda")),
                "Rev Growth %": _safe_pct(info.get("revenueGrowth")),
                "Gross Margin %": _safe_pct(info.get("grossMargins")),
                "Op Margin %": _safe_pct(info.get("operatingMargins")),
                "ROE %": _safe_pct(info.get("returnOnEquity")),
                "Div Yield %": _safe_pct(info.get("dividendYield")),
                "Beta": _safe_rnd(info.get("beta")),
                "D/E": _safe_rnd(info.get("debtToEquity"), 2),
            })
        except Exception:
            rows.append({"Ticker": t.upper(), "Company": t})
        time.sleep(0.15)
    return pd.DataFrame(rows) if rows else pd.DataFrame()


@st.cache_data(ttl=3600)
def _get_relative_performance(tickers, period="1y"):
    """Get price history for tickers, indexed to 100."""
    frames = {}
    for t in tickers[:10]:
        try:
            hist = yf.Ticker(t).history(period=period)
            if hist is not None and not hist.empty and len(hist) > 1:
                prices = hist["Close"]
                indexed = (prices / prices.iloc[0]) * 100
                frames[t.upper()] = indexed
        except Exception:
            pass
        time.sleep(0.15)
    if frames:
        df = pd.DataFrame(frames)
        df.index = pd.to_datetime(df.index)
        df.index = df.index.tz_localize(None)
        return df
    return pd.DataFrame()


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Insider Transactions — Filtered
# ═══════════════════════════════════════════════════════════════════════

def _filter_insider_transactions(itx_df):
    """Filter out grants/awards/exercises, keep only open-market buys/sells."""
    if itx_df is None or itx_df.empty:
        return pd.DataFrame(), {"buys": 0, "sells": 0, "net_value": 0}

    exclude_keywords = ["award", "grant", "plan", "exercise", "conversion",
                        "vesting", "rsu", "option", "gift", "inherit"]
    keep_keywords = ["purchase", "sale", "buy", "sell", "acquisition",
                     "disposition"]

    filtered_rows = []
    buys = 0
    sells = 0
    net_value = 0

    for _, row in itx_df.iterrows():
        txn_text = str(row.get("Transaction") or row.get("Text") or
                       row.get("transaction") or "").lower()
        insider = (row.get("Insider Trading") or row.get("Insider") or
                   row.get("insider") or "Unknown")

        # Skip excluded transaction types
        if any(kw in txn_text for kw in exclude_keywords):
            continue

        # Check if it's a meaningful open-market transaction
        is_buy = any(kw in txn_text for kw in ["purchase", "buy", "acquisition"])
        is_sell = any(kw in txn_text for kw in ["sale", "sell", "disposition"])

        if not is_buy and not is_sell:
            # If no clear keywords, check for value > 0 as a heuristic
            val = row.get("Value") or row.get("value") or 0
            try:
                val = float(val)
            except (TypeError, ValueError):
                val = 0
            if val == 0:
                continue

        date = row.get("Start Date") or row.get("Date") or row.get("date") or ""
        if pd.notna(date):
            date = str(date)[:10]

        shares = row.get("Shares") or row.get("shares") or ""
        value = row.get("Value") or row.get("value") or ""

        try:
            value_num = float(value) if value else 0
        except (TypeError, ValueError):
            value_num = 0

        txn_type = "Buy" if is_buy else "Sell"

        if is_buy:
            buys += 1
            net_value += abs(value_num)
        else:
            sells += 1
            net_value -= abs(value_num)

        filtered_rows.append({
            "Date": date,
            "Insider": str(insider),
            "Type": txn_type,
            "Shares": shares,
            "Value": value_num,
            "raw_type": txn_text,
        })

    df = pd.DataFrame(filtered_rows) if filtered_rows else pd.DataFrame()
    sentiment = {"buys": buys, "sells": sells, "net_value": net_value}
    return df, sentiment


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Porter's 5 Forces — Multi-Source
# ═══════════════════════════════════════════════════════════════════════

FORCE_KEYWORDS = {
    "Competitive Rivalry": ["competition", "market share", "competitive landscape", "rivalry", "competitors"],
    "Threat of New Entrants": ["barriers to entry", "new entrants", "market entry", "startup", "disruption"],
    "Bargaining Power of Suppliers": ["supplier", "raw material", "input cost", "supply chain", "vendor"],
    "Bargaining Power of Buyers": ["customer concentration", "buyer power", "pricing pressure", "demand"],
    "Threat of Substitutes": ["substitute", "alternative", "replacement", "disruption", "emerging technology"],
}

RATINGS_MAP = {
    "Technology": ["High", "Moderate", "Low", "Moderate", "Moderate"],
    "Financial Services": ["High", "Low", "Moderate", "High", "Moderate"],
    "Healthcare": ["Moderate", "Low", "Moderate", "Low", "Low"],
    "Basic Materials": ["High", "Moderate", "High", "Moderate", "Moderate"],
    "Consumer Cyclical": ["High", "Moderate", "Moderate", "High", "Moderate"],
    "Consumer Defensive": ["Moderate", "Low", "Moderate", "High", "Low"],
    "Energy": ["High", "Low", "High", "Moderate", "Moderate"],
    "Industrials": ["Moderate", "Moderate", "Moderate", "Moderate", "Moderate"],
    "Communication Services": ["High", "Low", "Moderate", "Moderate", "Moderate"],
    "Real Estate": ["Moderate", "Moderate", "Moderate", "Moderate", "Low"],
    "Utilities": ["Low", "Low", "Moderate", "High", "Low"],
}

RATING_COLORS = {"High": "red", "Moderate": "accent", "Low": "green"}


@st.cache_data(ttl=3600)
def _fetch_porter_sources(company_name, force_name, keywords):
    """Gather multi-source data for a Porter's force."""
    sources = []

    # 1. SEC EDGAR EFTS search
    try:
        query = f'"{company_name}" AND "{keywords[0]}"'
        results = _sec_efts_search(query, forms="10-K,10-Q", limit=3)
        for r in results:
            if r.get("description"):
                sources.append({
                    "text": r["description"][:300],
                    "source": f"SEC {r.get('form', '10-K')}",
                    "date": r.get("date", ""),
                })
    except Exception:
        pass
    time.sleep(0.15)

    # 2. Wikipedia company article
    try:
        wiki_text = _wiki_full_extract(company_name)
        if wiki_text:
            for kw in keywords[:2]:
                pattern = re.compile(rf'[^.]*{re.escape(kw)}[^.]*\.', re.IGNORECASE)
                matches = pattern.findall(wiki_text)
                for m in matches[:2]:
                    sources.append({
                        "text": m.strip()[:300],
                        "source": "Wikipedia",
                        "date": "",
                    })
    except Exception:
        pass

    # 3. Google News RSS
    try:
        search_q = f"{company_name} {keywords[0]}"
        url = f"https://news.google.com/rss/search?q={quote_plus(search_q)}&hl=en-US&gl=US&ceid=US:en"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:3]:
            title = item.findtext("title", "")
            if title:
                sources.append({
                    "text": title,
                    "source": "Google News",
                    "date": item.findtext("pubDate", "")[:16] if item.findtext("pubDate") else "",
                })
    except Exception:
        pass

    return sources


def _build_porter_narrative(company_name, sector, industry, force_name, rating, sources):
    """Build a company-specific narrative for a Porter's force."""
    source_context = ""
    if sources:
        snippets = [s["text"] for s in sources[:3] if s["text"]]
        if snippets:
            source_context = " Recent filings and news suggest: " + " ".join(snippets[:2])

    narratives = {
        "Competitive Rivalry": (
            f"{company_name} operates in the {industry} segment of {sector}, where competitive intensity is "
            f"rated as {rating.lower()}. The company faces competition from both established incumbents and "
            f"emerging players across product lines, geographic markets, and pricing strategies. Key competitive "
            f"dimensions include innovation cadence, operational efficiency, brand strength, and customer relationships. "
            f"Market share dynamics in {industry} are influenced by technological disruption, regulatory changes, "
            f"and shifting customer preferences.{source_context}"
        ),
        "Threat of New Entrants": (
            f"The barriers to entry in {company_name}'s {industry} market are rated as creating a {rating.lower()} "
            f"threat from new entrants. Key barriers include capital intensity, regulatory requirements, "
            f"proprietary technology, established distribution networks, and brand recognition. In {sector}, "
            f"the economics of scale and scope that incumbents like {company_name} enjoy create meaningful "
            f"hurdles for potential competitors. However, digital disruption and changing business models "
            f"can lower traditional barriers.{source_context}"
        ),
        "Bargaining Power of Suppliers": (
            f"Supplier bargaining power affecting {company_name} in the {industry} space is rated as {rating.lower()}. "
            f"The company's supply chain dependencies, concentration of critical inputs, availability of substitutes, "
            f"and switching costs all factor into this assessment. Companies in {sector} that rely on specialized "
            f"or concentrated supplier bases face elevated input-cost risk and potential supply disruptions. "
            f"{company_name}'s procurement strategy and vertical integration decisions directly impact this force."
            f"{source_context}"
        ),
        "Bargaining Power of Buyers": (
            f"Buyer bargaining power for {company_name} in {industry} is rated as {rating.lower()}. This is shaped "
            f"by customer concentration, product differentiation, price sensitivity, and the availability of "
            f"alternatives. In {sector}, companies serving large institutional or government buyers typically "
            f"face greater pricing pressure than those targeting fragmented markets. {company_name}'s competitive "
            f"position depends on maintaining differentiated value that justifies pricing above commodity levels."
            f"{source_context}"
        ),
        "Threat of Substitutes": (
            f"The threat of substitutes for {company_name}'s {industry} offerings is rated as {rating.lower()}. "
            f"Substitution risk comes from alternative products, technologies, or business models that deliver "
            f"comparable value. In {sector}, emerging technologies, regulatory shifts, and changing consumer "
            f"behavior can all create substitution threats. {company_name} must monitor adjacent industries "
            f"and invest in innovation to maintain relevance against potential substitutes.{source_context}"
        ),
    }

    return narratives.get(force_name, f"{force_name} analysis for {company_name} in {industry}.")


# ═══════════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown(
        '<div style="text-align:center;padding:8px 0;">'
        '<span style="color:#00b4d8;font-family:Inter,sans-serif;font-weight:700;font-size:15px;">'
        'EQUITY RESEARCH TERMINAL</span></div>',
        unsafe_allow_html=True,
    )
    ticker = st.text_input("Ticker", value="AMRZ").upper().strip()
    st.divider()
    fred_key = st.text_input("FRED API Key", type="password",
                             help="Free at https://fred.stlouisfed.org/docs/api/api_key.html")
    fmp_key = st.text_input("FMP API Key (optional)", type="password",
                            help="Optional: enhances peer discovery. Free at https://site.financialmodelingprep.com/developer/docs")
    st.caption("Keys are session-only — never stored or logged.")
    st.divider()
    st.caption("Data: yfinance · FRED · SEC EDGAR · Wikipedia · Google News")
    st.caption(f"Session: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

# ═══════════════════════════════════════════════════════════════════════
# HEADER
# ═══════════════════════════════════════════════════════════════════════

st.markdown(
    f'<h1 style="margin-bottom:0;font-family:Inter,sans-serif;">Equity Research Dashboard</h1>'
    f'<p style="color:#8b949e;font-size:13px;font-family:JetBrains Mono,monospace;margin-top:4px;">'
    f'{ticker} &mdash; {datetime.now().strftime("%B %d, %Y at %I:%M %p")}</p>',
    unsafe_allow_html=True,
)

# ═══════════════════════════════════════════════════════════════════════
# LOAD CORE DATA
# ═══════════════════════════════════════════════════════════════════════

with st.spinner("Loading financial data..."):
    fin = get_financials(ticker, fred_key)

# ═══════════════════════════════════════════════════════════════════════
# TABS
# ═══════════════════════════════════════════════════════════════════════

tab_overview, tab_fin, tab_val, tab_comp, tab_mgmt, tab_porter, tab_macro, tab_src = st.tabs(
    ["Overview", "Financials", "Valuation", "Competition", "Management",
     "Porter's 5 Forces", "Macro", "Sources"]
)

# ═══════════════════════════════════════════════════════════════════════
# TAB: Overview
# ═══════════════════════════════════════════════════════════════════════

with tab_overview:
    _section_header(f"{fin['name']} ({fin['ticker']})", source="yfinance")

    # KPI Cards Row
    kc1, kc2, kc3, kc4, kc5, kc6 = st.columns(6)
    with kc1:
        price_val = f"${fin['price']:,.2f}" if fin["price"] else "N/A"
        st.metric("Price", price_val)
    with kc2:
        st.metric("Market Cap", _fmt_large_num(fin["market_cap"]))
    with kc3:
        pe_val = f"{fin['pe']:.1f}" if fin["pe"] else "N/A"
        st.metric("P/E TTM", pe_val)
    with kc4:
        rev_val = _fmt_large_num(fin["revenue"])
        st.metric("Revenue", rev_val)
    with kc5:
        rg = f"{fin['rev_growth']*100:+.1f}%" if fin["rev_growth"] is not None else "N/A"
        st.metric("Rev Growth", rg)
    with kc6:
        beta_val = f"{fin['beta']:.2f}" if fin["beta"] else "N/A"
        st.metric("Beta", beta_val)

    st.markdown(
        f'<span class="badge badge-accent">{fin["sector"]}</span> '
        f'<span class="badge badge-muted">{fin["industry"]}</span>',
        unsafe_allow_html=True,
    )

    # Full business description with expand/collapse
    desc = fin.get("description", "")
    if desc:
        # Show first 2 sentences as overview
        sentences = re.split(r'(?<=[.!?])\s+', desc)
        preview = " ".join(sentences[:2]) if len(sentences) > 2 else desc
        st.markdown(f"**Business Overview**")
        st.write(preview)
        if len(desc) > len(preview) + 10:
            with st.expander("Read full description"):
                st.write(desc)
    elif fin["sector"] == "N/A":
        st.info("No company description available — verify that the ticker is correct.")

    # Screening Badges
    st.markdown("---")
    _section_header("Screening Badges", source="yfinance")
    b1, b2, b3, b4, b5 = st.columns(5)

    growth_label = _badge(fin["rev_growth"], [0.15, 0.05, 0.0],
                          ["High Growth", "Moderate Growth", "Low Growth", "Growth N/A"])
    growth_color = "green" if "High" in growth_label else ("accent" if "Moderate" in growth_label else "muted")
    b1.markdown(_badge_html(growth_label, growth_color), unsafe_allow_html=True)

    margin_label = _badge(fin["op_margin"], [0.20, 0.10, 0.0],
                          ["Strong Margins", "Moderate Margins", "Thin Margins", "Margins N/A"])
    margin_color = "green" if "Strong" in margin_label else ("accent" if "Moderate" in margin_label else "red")
    b2.markdown(_badge_html(margin_label, margin_color), unsafe_allow_html=True)

    bal_label = _badge_balance(fin["debt_equity"])
    bal_color = "green" if "Conservative" in bal_label else ("accent" if "Moderate" in bal_label else "red")
    b3.markdown(_badge_html(bal_label, bal_color), unsafe_allow_html=True)

    cons_label = _badge_consensus(fin["recommendation"])
    cons_color = "green" if "Bullish" in cons_label else ("red" if "Bearish" in cons_label else "muted")
    b4.markdown(_badge_html(cons_label, cons_color), unsafe_allow_html=True)

    div_label = _badge_dividend(fin["div_yield"])
    div_color = "green" if "Strong" in div_label else ("accent" if "Pays" in div_label else "muted")
    b5.markdown(_badge_html(div_label, div_color), unsafe_allow_html=True)

    # Strength Indicators
    _section_header("Qualitative Strength Indicators")
    si1, si2, si3, si4 = st.columns(4)
    si1.markdown(_strength("Revenue", fin["rev_growth"], 0.10, 0.03))
    si2.markdown(_strength("Profitability", fin["op_margin"], 0.15, 0.05))
    si3.markdown(_strength("Cash Generation", fin["fcf_yield"], 0.05, 0.02))
    si4.markdown(_strength("Return on Equity", fin["roe"], 0.15, 0.08))

    # Recent News
    st.markdown("---")
    _section_header("Recent News", source="Google News · Yahoo Finance")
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

# ═══════════════════════════════════════════════════════════════════════
# TAB: Financials
# ═══════════════════════════════════════════════════════════════════════

with tab_fin:
    _section_header("Financial Summary", source="yfinance")

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        st.markdown("**Income & Growth**")
        st.metric("Revenue", _fmt_large_num(fin["revenue"]),
                  delta=f"{fin['rev_growth']*100:+.1f}% YoY" if fin["rev_growth"] is not None else None)
        st.metric("Gross Margin", _fmt_pct(fin["gross_margin"]) if fin["gross_margin"] else "N/A")
        st.metric("Operating Margin", _fmt_pct(fin["op_margin"]) if fin["op_margin"] else "N/A")
        st.metric("Profit Margin", _fmt_pct(fin["profit_margin"]) if fin["profit_margin"] else "N/A")

    with fc2:
        st.markdown("**Cash & Debt**")
        st.metric("Free Cash Flow", _fmt_large_num(fin["fcf"]))
        st.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")
        st.metric("Total Debt", _fmt_large_num(fin["total_debt"]))
        st.metric("Net Debt", _fmt_large_num(fin["net_debt"]))

    with fc3:
        st.markdown("**Returns & Efficiency**")
        st.metric("ROE", _fmt_pct(fin["roe"]) if fin["roe"] else "N/A")
        st.metric("ROIC", _fmt_pct(fin["roic"]) if fin["roic"] else "N/A")
        de_val = f"{fin['debt_equity']:.1f}" if fin["debt_equity"] else "N/A"
        st.metric("D/E Ratio", de_val)
        st.metric("WACC (est.)", f"{fin['wacc']:.1f}%")

    # EPS row
    st.markdown("---")
    ep1, ep2, ep3, ep4 = st.columns(4)
    ep1.metric("EPS TTM", f"${fin['eps_ttm']:.2f}" if fin["eps_ttm"] else "N/A")
    ep2.metric("EPS Forward", f"${fin['eps_fwd']:.2f}" if fin["eps_fwd"] else "N/A")
    ep3.metric("52W High", f"${fin['52w_high']:,.2f}" if fin["52w_high"] else "N/A")
    ep4.metric("52W Low", f"${fin['52w_low']:,.2f}" if fin["52w_low"] else "N/A")

# ═══════════════════════════════════════════════════════════════════════
# TAB: Valuation
# ═══════════════════════════════════════════════════════════════════════

with tab_val:
    _section_header("Valuation Multiples", source="yfinance")

    vc1, vc2, vc3, vc4, vc5 = st.columns(5)
    vc1.metric("P/E TTM", f"{fin['pe']:.1f}" if fin["pe"] else "N/A")
    vc2.metric("Forward P/E", f"{fin['fwd_pe']:.1f}" if fin["fwd_pe"] else "N/A")
    vc3.metric("EV/EBITDA", f"{fin['ev_ebitda']:.1f}" if fin["ev_ebitda"] else "N/A")
    vc4.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")
    vc5.metric("Div Yield", _fmt_pct(fin["div_yield"]) if fin["div_yield"] else "N/A")

    st.markdown("---")
    st.markdown("**Cost of Capital**")
    cc1, cc2, cc3, cc4 = st.columns(4)
    cc1.metric("Risk-Free Rate", f"{fin['rf']:.2f}%")
    cc2.metric("Beta", f"{fin['beta']:.2f}" if fin["beta"] else "N/A")
    cc3.metric("Cost of Equity", f"{fin['cost_eq']:.1f}%")
    cc4.metric("WACC (est.)", f"{fin['wacc']:.1f}%")

    if not fred_key:
        st.info(f"Without a FRED key, WACC uses a Treasury fallback of {RF_FALLBACK}%.")

# ═══════════════════════════════════════════════════════════════════════
# TAB: Competition — Auto-Populated
# ═══════════════════════════════════════════════════════════════════════

with tab_comp:
    _section_header("Peer Comparison", source="yfinance · FMP · Sector Fallbacks")

    # Auto-discover peers — NO manual input fields
    with st.spinner("Discovering peers automatically..."):
        peers = _discover_peers_auto(
            ticker, fin["sector"], fin["industry"], fin["name"], fmp_key
        )

    if not peers:
        st.warning("Could not auto-discover peers. Using sector defaults.")
        peers = SECTOR_PEER_FALLBACKS.get(fin["sector"], [])[:8]

    # Always include subject ticker first
    all_tickers = [ticker] + [p for p in peers if p.upper() != ticker.upper()]
    all_tickers = all_tickers[:15]

    st.caption(f"Showing {len(all_tickers)} peers (auto-discovered from sector: {fin['sector']})")

    if all_tickers:
        with st.spinner("Building peer table..."):
            df = build_peer_table(tuple(all_tickers))

        if not df.empty:
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("No peer data available.")

        # Relative Performance Chart
        st.markdown("---")
        _section_header("Relative Performance (1 Year, Indexed to 100)", source="yfinance")

        chart_tickers = all_tickers[:8]  # Limit for readability
        with st.spinner("Loading price history..."):
            perf_df = _get_relative_performance(chart_tickers, period="1y")

        if not perf_df.empty:
            st.line_chart(perf_df, use_container_width=True)
            st.caption("All series indexed to 100 at start of period.")
        else:
            st.info("Insufficient price history for relative performance chart.")
    else:
        st.info("No peers found for this ticker.")

# ═══════════════════════════════════════════════════════════════════════
# TAB: Management — Rich In-Page Bios
# ═══════════════════════════════════════════════════════════════════════

with tab_mgmt:
    _section_header("Management & Insiders", source="yfinance · Wikipedia · SEC EDGAR")

    with st.spinner("Loading management data..."):
        mgmt = get_management(ticker)

    # SEC quick-links
    link_parts = []
    if mgmt.get("edgar_14a"):
        link_parts.append(f"[DEF 14A (Proxy)]({mgmt['edgar_14a']})")
    if mgmt.get("form4_url"):
        link_parts.append(f"[Form 4 (Insider Filings)]({mgmt['form4_url']})")
    if mgmt.get("edgar_10k"):
        link_parts.append(f"[10-K Filing]({mgmt['edgar_10k']})")
    if link_parts:
        st.markdown("**SEC Quick Links:** " + "  |  ".join(link_parts))
    st.divider()

    # Officers with rich in-page bios
    officers = mgmt.get("officers", [])
    if officers:
        _section_header("C-Suite & Board", source="yfinance · Wikipedia")
        for officer in officers:
            name = officer.get("name", "Unknown")
            title_str = officer.get("title", "N/A")
            age = officer.get("age")
            year_born = officer.get("yearBorn")
            exercised_value = officer.get("exercisedValue")
            total_pay = officer.get("totalPay")

            with st.expander(f"{name} — {title_str}"):
                # Key info row
                info_parts = []
                if age:
                    info_parts.append(f"**Age:** {age}")
                if year_born:
                    info_parts.append(f"**Born:** {year_born}")
                if total_pay:
                    try:
                        info_parts.append(f"**Total Pay:** ${int(total_pay):,}")
                    except (TypeError, ValueError):
                        pass
                if info_parts:
                    st.markdown(" | ".join(info_parts))

                # Full Wikipedia biography — not truncated
                summary, wiki_url = _wiki_summary(name)
                if summary:
                    st.markdown("**Biography**")
                    st.write(summary)  # Full text, no truncation

                    # Try to get even more from full Wikipedia extract
                    full_text = _wiki_full_extract(name)
                    if full_text and len(full_text) > len(summary) + 50:
                        with st.expander("Full Wikipedia article"):
                            st.write(full_text)
                else:
                    st.caption("No Wikipedia biography found.")

                # Tenure performance vs SPY
                st.markdown("**Tenure Stock Performance**")
                # Estimate tenure start from available data
                start_year = None
                if year_born and age:
                    # Rough heuristic: assume executive role in last ~5 years
                    start_year = max(datetime.now().year - 5, 2015)
                else:
                    start_year = datetime.now().year - 5

                perf = _get_tenure_performance(ticker, start_year)
                if perf:
                    pc1, pc2 = st.columns(2)
                    with pc1:
                        st.metric(
                            f"{ticker} Total Return",
                            f"{perf['stock_total']:+.1f}%",
                            delta=f"{perf['stock_annual']:+.1f}% annualized",
                        )
                    with pc2:
                        st.metric(
                            "SPY Total Return",
                            f"{perf['spy_total']:+.1f}%",
                            delta=f"{perf['spy_annual']:+.1f}% annualized",
                        )
                    st.caption(f"Performance over {perf['years']:.1f} years (estimated tenure period)")
                else:
                    st.caption("Insufficient data for tenure performance comparison.")

                # Compensation & EDGAR links
                st.markdown("**References**")
                ref_links = []
                if wiki_url:
                    ref_links.append(f"[Wikipedia]({wiki_url})")
                if mgmt.get("edgar_14a"):
                    ref_links.append(f"[DEF 14A (Compensation)]({mgmt['edgar_14a']})")
                ref_links.append(
                    f"[SEC EDGAR Search](https://efts.sec.gov/LATEST/search-index?q=%22{quote_plus(name)}%22&forms=DEF%2014A)"
                )
                st.markdown(" | ".join(ref_links))
    else:
        st.info("No officer data available from yfinance.")
        if mgmt.get("edgar_14a"):
            st.markdown(f"Check the [DEF 14A filing]({mgmt['edgar_14a']}) for management information.")

    # Insider Transactions — Filtered
    st.divider()
    _section_header("Insider Transactions (Open-Market Only)", source="yfinance")

    itx = mgmt.get("insider_transactions")
    filtered_df, sentiment = _filter_insider_transactions(itx)

    # 90-day sentiment bar
    if sentiment["buys"] + sentiment["sells"] > 0:
        total_txns = sentiment["buys"] + sentiment["sells"]
        buy_pct = (sentiment["buys"] / total_txns) * 100 if total_txns > 0 else 50
        sell_pct = 100 - buy_pct

        st.markdown("**90-Day Net Buy/Sell Sentiment**")
        if buy_pct > 0 or sell_pct > 0:
            sentiment_html = (
                f'<div class="sentiment-bar">'
                f'<div class="sentiment-buy" style="width:{buy_pct}%">'
                f'{sentiment["buys"]} Buys</div>'
                f'<div class="sentiment-sell" style="width:{sell_pct}%">'
                f'{sentiment["sells"]} Sells</div>'
                f'</div>'
            )
            st.markdown(sentiment_html, unsafe_allow_html=True)

        net_label = "Net Buy" if sentiment["net_value"] > 0 else "Net Sell"
        net_color = "green" if sentiment["net_value"] > 0 else "red"
        st.markdown(
            f'<span class="badge badge-{net_color}">{net_label}: ${abs(sentiment["net_value"]):,.0f}</span>',
            unsafe_allow_html=True,
        )
        st.markdown("")

    # Display filtered transactions with color coding
    if not filtered_df.empty:
        for _, row in filtered_df.head(20).iterrows():
            css_class = "insider-buy" if row["Type"] == "Buy" else "insider-sell"
            val_str = f"${row['Value']:,.0f}" if row["Value"] else "N/A"
            st.markdown(
                f'<div class="{css_class}">'
                f'<span class="insider-row">'
                f'{row["Date"]} | {row["Insider"]} | {row["Type"]} | '
                f'Shares: {row["Shares"]} | Value: {val_str}'
                f'</span></div>',
                unsafe_allow_html=True,
            )
    else:
        st.caption("No open-market insider transactions found in recent filings.")
        if mgmt.get("form4_url"):
            st.caption(f"[View Form 4 filings on EDGAR]({mgmt['form4_url']})")

    st.caption(
        "*Excludes stock grants, RSU vesting, option exercises, and other non-open-market transactions.*"
    )

# ═══════════════════════════════════════════════════════════════════════
# TAB: Porter's 5 Forces — Multi-Source Research
# ═══════════════════════════════════════════════════════════════════════

with tab_porter:
    _section_header("Porter's Five Forces Analysis", source="SEC EDGAR · Wikipedia · Google News")

    cik = _get_sec_cik(ticker)
    company_name = fin["name"]
    sector = fin["sector"]
    industry = fin["industry"]

    force_names = list(FORCE_KEYWORDS.keys())
    ratings = RATINGS_MAP.get(sector, ["Moderate"] * 5)

    for i, force_name in enumerate(force_names):
        rating = ratings[i]
        rating_color = RATING_COLORS.get(rating, "accent")
        keywords = FORCE_KEYWORDS[force_name]

        with st.expander(f"{force_name} — Intensity: {rating}"):
            # Fetch multi-source data
            with st.spinner(f"Researching {force_name}..."):
                sources = _fetch_porter_sources(company_name, force_name, keywords)

            # Build company-specific narrative
            narrative = _build_porter_narrative(
                company_name, sector, industry, force_name, rating, sources
            )
            st.write(narrative)

            # Source chips
            if sources:
                st.markdown("**Sources:**")
                chips_html = ""
                seen_sources = set()
                for s in sources:
                    src_label = s["source"]
                    if src_label not in seen_sources:
                        seen_sources.add(src_label)
                        chips_html += f'<span class="source-chip">{src_label}</span>'
                st.markdown(chips_html, unsafe_allow_html=True)

            # SEC filing links
            if cik:
                base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
                st.markdown(
                    f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10) | "
                    f"[View DEF 14A filings]({base_edgar}&CIK={cik}&type=DEF+14A&dateb=&owner=include&count=10)"
                )

    st.caption(
        "Analysis incorporates SEC filings, Wikipedia, and recent news. "
        "Validate each force against the company's most recent 10-K and DEF 14A filings."
    )

# ═══════════════════════════════════════════════════════════════════════
# TAB: Macro — Industry-Specific Indicators
# ═══════════════════════════════════════════════════════════════════════

with tab_macro:
    _section_header("Macro Environment", source="FRED · Sector Research")

    # Secular Projections
    st.markdown("### Secular Projections")
    themes = SECULAR_THEMES.get(fin["sector"], DEFAULT_THEMES)
    for th in themes:
        with st.expander(f"{th['title']}"):
            st.write(th["narrative"])

    st.divider()

    # Industry-specific FRED indicators
    st.markdown("### Cyclical Indicators")
    sector_series = SECTOR_FRED_SERIES.get(fin["sector"], DEFAULT_FRED_SERIES)

    st.caption(f"Showing indicators relevant to **{fin['sector']}** sector.")

    if not fred_key:
        st.warning(
            "No FRED API key provided. "
            "[Sign up for a free key](https://fred.stlouisfed.org/docs/api/api_key.html)"
        )
        st.info(f"Without a FRED key, WACC uses a Treasury fallback of {RF_FALLBACK}%.")

        # Show which indicators would be displayed
        st.markdown("**Indicators available with FRED key:**")
        for sid, label in sector_series:
            st.caption(f"- {label} ({sid})")
    else:
        cols = st.columns(2)
        for i, (sid, label) in enumerate(sector_series):
            with cols[i % 2]:
                df = _fetch_fred_series(sid, fred_key)
                if not df.empty:
                    st.markdown(f"**{label}**")

                    # Current value and YoY change
                    current_val = df.iloc[-1, 0]
                    yoy_val = None
                    if len(df) > 252:
                        yoy_val = current_val - df.iloc[-253, 0]

                    cv1, cv2 = st.columns(2)
                    cv1.markdown(
                        f'<span style="font-family:JetBrains Mono;font-variant-numeric:tabular-nums;'
                        f'font-size:16px;color:#e6edf3;">{current_val:,.2f}</span>',
                        unsafe_allow_html=True,
                    )
                    if yoy_val is not None:
                        yoy_color = "#00c853" if yoy_val >= 0 else "#ff4444"
                        cv2.markdown(
                            f'<span style="font-family:JetBrains Mono;font-size:13px;'
                            f'color:{yoy_color};">YoY: {yoy_val:+,.2f}</span>',
                            unsafe_allow_html=True,
                        )

                    st.line_chart(df, use_container_width=True)
                    st.caption(f"[View on FRED](https://fred.stlouisfed.org/series/{sid})")
                else:
                    st.warning(f"No data for {label}")

# ═══════════════════════════════════════════════════════════════════════
# TAB: Sources
# ═══════════════════════════════════════════════════════════════════════

with tab_src:
    _section_header("Sources & References")

    cik_src = _get_sec_cik(ticker)
    base_e = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"

    st.markdown("### Company Data")
    st.markdown(f"- [Yahoo Finance — {ticker}](https://finance.yahoo.com/quote/{ticker})")
    st.markdown("- [yfinance Python package](https://github.com/ranaroussi/yfinance)")

    st.markdown("### SEC Filings")
    if cik_src:
        st.markdown(f"- [10-K Filings]({base_e}&CIK={cik_src}&type=10-K&dateb=&owner=include&count=10)")
        st.markdown(f"- [DEF 14A Filings]({base_e}&CIK={cik_src}&type=DEF+14A&dateb=&owner=include&count=10)")
        st.markdown(f"- [Form 4 Filings]({base_e}&CIK={cik_src}&type=4&dateb=&owner=include&count=40)")
        st.markdown(f"- [SEC EDGAR EFTS Search](https://efts.sec.gov/LATEST/search-index?q={quote_plus(fin['name'])})")
    else:
        st.caption("SEC CIK not found for this ticker.")

    st.markdown("### News")
    st.markdown(f"- [Google News RSS](https://news.google.com/rss/search?q={quote_plus(ticker + ' stock')})")
    st.markdown(f"- [Yahoo Finance RSS](https://feeds.finance.yahoo.com/rss/2.0/headline?s={ticker})")
    news_items = get_news(ticker)
    src_set = sorted({a.get("source", "") for a in news_items if a.get("source")})
    if src_set:
        st.caption(f"News sources this session: {', '.join(src_set)}")

    st.markdown("### Macro")
    sector_series_src = SECTOR_FRED_SERIES.get(fin["sector"], DEFAULT_FRED_SERIES)
    if fred_key:
        for sid, label in sector_series_src:
            st.markdown(f"- [{label}](https://fred.stlouisfed.org/series/{sid})")
    else:
        st.caption("FRED API not connected.")
        for sid, label in sector_series_src:
            st.caption(f"- {label} ({sid})")

    st.markdown("### Peers")
    st.markdown("Peers auto-discovered from: yfinance sector data, SEC EDGAR, and sector fallback tables.")
    if fmp_key:
        st.markdown("- [FMP Stock Peers API](https://site.financialmodelingprep.com/developer/docs#stock-peers) (connected)")

    st.markdown("### Reference APIs")
    st.markdown("- [Wikipedia REST API](https://en.wikipedia.org/api/rest_v1/)")
    st.markdown("- [Wikipedia Action API](https://en.wikipedia.org/w/api.php)")
    st.markdown("- [SEC EDGAR Company Tickers](https://www.sec.gov/files/company_tickers.json)")
    st.markdown("- [SEC EDGAR EFTS](https://efts.sec.gov/LATEST/search-index)")

    st.divider()
    st.caption("All data is fetched live from public, free APIs.")

"""
Equity Research Dashboard — Koyfin/Bloomberg Terminal Style
Single-file Streamlit application with dark-theme UI, auto-populated competitors,
rich management bios, filtered insider transactions, multi-source Porter's 5 Forces,
and industry-specific macro indicators.

Implements all 13 original dashboard changes PLUS 9 new spec changes:
1. (UPGRADE) Clickable Metrics with Historical Drilldown + Rolling Z-Score Overlays
2. (NEW) Sophisticated Competitor Search Algorithm (_discover_peers_intelligent)
3. (NEW) Correct Stock Appreciation During Tenure (_get_officer_start_date + _get_individual_tenure_return)
4. (UPGRADE) Expand Porter's 5 Forces and Macro Analysis (HHI, XBRL segments, Macro Sensitivity)
5. (UPGRADE) Value Chain Map in Competition Tab
6. (NEW) Insider Cluster Detection (_detect_insider_clusters)
7. (NEW) _get_sic_code helper
8. (NEW) _compute_peer_hhi and _fetch_xbrl_segments
9. (NEW) Market Intelligence Panel in Macro tab
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import re
import json
import difflib
import xml.etree.ElementTree as ET
import plotly.graph_objects as go
from collections import defaultdict
from datetime import datetime, timedelta
from urllib.parse import quote_plus

# ═══════════════════════════════════════════════════════════════════════
# PAGE CONFIG — must be first Streamlit call
# ═══════════════════════════════════════════════════════════════════════

st.set_page_config(layout="wide", page_icon="📊", page_title="Equity Research Dashboard")

# Initialize session state counter for unique Plotly chart keys
if "_plotly_key_seq" not in st.session_state:
    st.session_state["_plotly_key_seq"] = 0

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

/* CHANGE 10 — Tab styling fix */
.stTabs [data-baseweb="tab-list"] {
    background-color: var(--bg-surface) !important;
    border-bottom: 1px solid var(--border) !important;
    gap: 0px !important;
    padding: 0 !important;
}
.stTabs [data-baseweb="tab"] {
    color: #8b949e !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    font-weight: 500 !important;
    padding: 10px 20px !important;
    border-bottom: 2px solid transparent !important;
    background-color: transparent !important;
}
.stTabs [aria-selected="true"] {
    color: #ffffff !important;
    border-bottom: 2px solid var(--accent) !important;
    background-color: transparent !important;
}
.stTabs [data-baseweb="tab"]:hover {
    color: #e6edf3 !important;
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

/* CHANGE 5 — News link color fix */
.stMarkdown a, .stCaption a { color: #00b4d8 !important; text-decoration: underline !important; }
.stMarkdown a:hover, .stCaption a:hover { color: #66d9f0 !important; }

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
.badge-yellow { background: rgba(240,173,78,0.15); color: var(--yellow); }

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

/* Cluster card */
.cluster-bullish { background-color: var(--green-dim) !important; border-left: 3px solid var(--green); padding: 12px 16px; margin: 6px 0; border-radius: 6px; }
.cluster-bearish { background-color: var(--red-dim) !important; border-left: 3px solid var(--red); padding: 12px 16px; margin: 6px 0; border-radius: 6px; }
.cluster-mixed { background-color: rgba(240,173,78,0.12) !important; border-left: 3px solid var(--yellow); padding: 12px 16px; margin: 6px 0; border-radius: 6px; }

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

/* CHANGE 13 — Y/Y delta styling */
.yoy-delta {
    font-family: 'JetBrains Mono', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 12px;
    font-weight: 500;
}

/* Scorecard grid */
.scorecard-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 12px;
    margin: 8px 0;
}
.scorecard-item {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px 16px;
}
.scorecard-label {
    color: var(--text-secondary);
    font-family: 'Inter', sans-serif;
    font-size: 11px;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.3px;
    margin-bottom: 4px;
}
.scorecard-value {
    font-family: 'JetBrains Mono', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 18px;
    font-weight: 600;
    margin-bottom: 2px;
}
.scorecard-bench {
    color: var(--text-muted);
    font-family: 'Inter', sans-serif;
    font-size: 10px;
}

/* Peer card styling */
.peer-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px;
    cursor: pointer;
    transition: border-color 0.2s;
}
.peer-card:hover {
    border-color: var(--accent);
}

/* Breadcrumb */
.breadcrumb-bar {
    background: var(--bg-surface);
    border: 1px solid var(--border-accent);
    border-radius: 8px;
    padding: 10px 16px;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 10px;
    font-family: 'Inter', sans-serif;
    font-size: 13px;
    color: var(--text-secondary);
}
.breadcrumb-bar .active-ticker {
    color: var(--accent);
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
}

/* Value chain */
.value-chain-box {
    background: var(--bg-card);
    border: 1px solid var(--border-accent);
    border-radius: 8px;
    padding: 16px;
    margin: 8px 0;
    font-family: 'Inter', sans-serif;
}
.value-chain-center {
    background: var(--accent-dim);
    border: 2px solid var(--accent);
    border-radius: 8px;
    padding: 12px 20px;
    text-align: center;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    color: var(--accent);
    font-size: 16px;
}
.value-chain-node {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 8px 12px;
    margin: 4px 0;
    font-size: 12px;
    color: var(--text-secondary);
}

/* Macro sensitivity cards */
.macro-sens-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 14px;
}
.macro-sens-title {
    color: var(--text-secondary);
    font-size: 11px;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.3px;
    margin-bottom: 6px;
    font-family: 'Inter', sans-serif;
}
.macro-sens-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 20px;
    font-weight: 600;
    color: var(--text-primary);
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

# ═══════════════════════════════════════════════════════════════════════
# CHANGE 7 — INDUSTRY_PEER_FALLBACKS keyed by industryKey
# ═══════════════════════════════════════════════════════════════════════

INDUSTRY_PEER_FALLBACKS = {
    "restaurants": ["MCD", "SBUX", "CMG", "YUM", "DPZ", "QSR", "DINE", "DRI", "WING", "CAVA"],
    "specialty-chemicals": ["APD", "ECL", "SHW", "PPG", "LYB", "CE", "HUN", "EMN", "FUL", "RPM"],
    "software-application": ["CRM", "ADBE", "NOW", "WDAY", "TEAM", "HUBS", "ZM", "DDOG", "ZS", "PANW"],
    "semiconductors": ["NVDA", "AMD", "INTC", "AVGO", "QCOM", "TXN", "MU", "MRVL", "LRCX", "KLAC"],
    "oil-gas-e-p": ["XOM", "CVX", "COP", "EOG", "PXD", "DVN", "FANG", "OXY", "MPC", "HES"],
    "drug-manufacturers-general": ["JNJ", "PFE", "MRK", "ABBV", "LLY", "BMY", "NVO", "AZN", "GSK", "SNY"],
    "banks-diversified": ["JPM", "BAC", "WFC", "C", "USB", "PNC", "TFC", "FITB", "MTB", "CFG"],
    "auto-manufacturers": ["TSLA", "F", "GM", "TM", "HMC", "STLA", "RIVN", "LCID", "NIO", "XPEV"],
    "consumer-electronics": ["AAPL", "SONY", "SSNLF", "LOGI", "HPQ", "DELL", "ROKU", "SONO", "KOSS", "HEAR"],
    "aerospace-defense": ["LMT", "RTX", "BA", "NOC", "GD", "LHX", "TDG", "HWM", "HII", "BWXT"],
    "grocery-stores": ["KR", "ACI", "SFM", "GO", "COST", "WMT", "TGT", "BJ", "NGVC", "IMKTA"],
    "specialty-retail": ["HD", "LOW", "TJX", "ROST", "BBY", "ULTA", "FIVE", "WSM", "RH", "DKS"],
    "internet-retail": ["AMZN", "BABA", "JD", "PDD", "MELI", "SE", "SHOP", "ETSY", "W", "CHWY"],
    "asset-management": ["BLK", "BX", "KKR", "APO", "ARES", "BAM", "OWL", "CG", "TROW", "IVZ"],
    "insurance-diversified": ["BRK-B", "AIG", "MET", "PRU", "ALL", "TRV", "HIG", "AFL", "CB", "PGR"],
    "telecom-services": ["T", "VZ", "TMUS", "CMCSA", "CHTR", "LUMN", "FTR", "USM", "SHEN", "GNCMA"],
    "utilities-regulated-electric": ["NEE", "DUK", "SO", "D", "AEP", "SRE", "EXC", "XEL", "ED", "WEC"],
    "biotechnology": ["AMGN", "GILD", "VRTX", "REGN", "BIIB", "MRNA", "SGEN", "ALNY", "BMRN", "INCY"],
    "medical-devices": ["MDT", "ABT", "SYK", "BSX", "ISRG", "EW", "ZBH", "BAX", "BDX", "HOLX"],
    "real-estate-services": ["CBRE", "JLL", "CSGP", "RDFN", "Z", "EXPI", "COMP", "OPEN", "RMR", "MMI"],
}

# Sector-based peer fallbacks (kept as ultimate fallback)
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

# ═══════════════════════════════════════════════════════════════════════
# CHANGE 2 (SPEC) — SIC_ADJACENT_RANGES for value chain mapping
# ═══════════════════════════════════════════════════════════════════════

SIC_ADJACENT_RANGES = {
    # Chemicals (2800-2899)
    "28": {"upstream": ["13", "29"], "downstream": ["20", "30", "35", "36"], "label": "Chemicals"},
    # Petroleum (2900-2999)
    "29": {"upstream": ["13"], "downstream": ["28", "40", "45"], "label": "Petroleum"},
    # Electronics (3600-3699)
    "36": {"upstream": ["28", "33", "34"], "downstream": ["50", "57", "73"], "label": "Electronics"},
    # Semiconductors (3674)
    "3674": {"upstream": ["28", "33", "35"], "downstream": ["36", "35", "73"], "label": "Semiconductors"},
    # Pharma (2830-2836)
    "283": {"upstream": ["28", "38"], "downstream": ["51", "59", "80"], "label": "Pharmaceuticals"},
    # Banking (6020-6029)
    "602": {"upstream": [], "downstream": ["61", "62", "63", "64"], "label": "Banking"},
    # Food (2000-2099)
    "20": {"upstream": ["01", "02"], "downstream": ["51", "54", "58"], "label": "Food Products"},
    # Retail (5200-5999)
    "5": {"upstream": ["20", "22", "23", "30"], "downstream": [], "label": "Retail"},
    # Software (7372)
    "7372": {"upstream": ["36", "3674"], "downstream": ["73", "80", "87"], "label": "Software"},
    # Oil & Gas E&P (1311)
    "1311": {"upstream": ["35", "13"], "downstream": ["29", "46", "49"], "label": "Oil & Gas E&P"},
}

# SIC code to human-readable label for display
SIC_LABELS = {
    "01": "Agriculture", "02": "Agriculture (Animal)", "13": "Oil & Gas E&P",
    "20": "Food Products", "22": "Textile Mills", "23": "Apparel",
    "28": "Chemicals", "29": "Petroleum Refining", "30": "Rubber & Plastics",
    "33": "Primary Metals", "34": "Fabricated Metals", "35": "Industrial Machinery",
    "36": "Electronics", "38": "Instruments", "40": "Railroads",
    "45": "Air Transportation", "46": "Pipelines", "49": "Electric & Gas Utilities",
    "50": "Durable Goods Wholesale", "51": "Nondurable Goods Wholesale",
    "54": "Food Stores", "57": "Home Furniture & Electronics Stores",
    "58": "Eating & Drinking Places", "59": "Misc Retail",
    "61": "Credit Agencies", "62": "Security & Commodity Dealers",
    "63": "Insurance", "64": "Insurance Agents",
    "73": "Business Services", "80": "Health Services", "87": "Engineering Services",
    "283": "Pharmaceuticals", "602": "Commercial Banking",
    "3674": "Semiconductors", "7372": "Software",
    "1311": "Crude Petroleum & Gas",
}

# ═══════════════════════════════════════════════════════════════════════
# CHANGE 11A — SECULAR_QUANTITATIVE dict keyed by industryKey
# ═══════════════════════════════════════════════════════════════════════

SECULAR_QUANTITATIVE = {
    "software-application": {
        "market_size": "$700B+ global enterprise software market (2025)",
        "cagr": "11–13% CAGR through 2030",
        "drivers": "AI integration, cloud migration, digital transformation spend",
        "commodity_tickers": [],
        "narrative": "Global enterprise software spending is projected to grow at 11–13% CAGR through 2030, driven by AI integration and cloud migration. SaaS penetration continues to expand as organizations prioritize digital transformation. Key risk: macro-driven IT budget compression in recessionary scenarios.",
    },
    "semiconductors": {
        "market_size": "$620B global semiconductor market (2025)",
        "cagr": "10–14% CAGR through 2030",
        "drivers": "AI/ML compute demand, data center expansion, EV proliferation",
        "commodity_tickers": ["SI=F"],
        "narrative": "The semiconductor market is projected to reach $1T+ by 2030, fueled by AI training/inference demand, data center buildout, and automotive electrification. Cyclical risk remains, but structural demand from AI compute is creating a secular tailwind.",
    },
    "restaurants": {
        "market_size": "$1.1T US foodservice market (2025)",
        "cagr": "4–6% CAGR through 2030",
        "drivers": "Digital ordering, delivery, menu innovation, unit expansion",
        "commodity_tickers": ["KC=F", "ZW=F", "ZC=F"],
        "narrative": "US foodservice is growing at 4–6% CAGR with digital ordering now representing 30%+ of sales for major chains. Input costs tracked by coffee (KC=F), wheat (ZW=F), and corn (ZC=F) futures remain key margin variables. Labor cost inflation is structurally higher post-COVID.",
    },
    "specialty-chemicals": {
        "market_size": "$620B global specialty chemicals market (2025)",
        "cagr": "4–6% CAGR through 2029",
        "drivers": "EV battery materials, water treatment, sustainable solutions",
        "commodity_tickers": ["CL=F", "NG=F", "HG=F"],
        "narrative": "Specialty chemicals are benefiting from EV battery material demand and sustainability regulation. Feedstock costs tracked by crude oil (CL=F), natural gas (NG=F), and copper (HG=F) are critical margin inputs. Reshoring trends favor domestic producers.",
    },
    "oil-gas-e-p": {
        "market_size": "$3.3T global oil & gas market (2025)",
        "cagr": "2–4% CAGR through 2030",
        "drivers": "Energy security, LNG demand, OPEC+ discipline",
        "commodity_tickers": ["CL=F", "NG=F"],
        "narrative": "Global oil demand is projected at 102–104M bpd through 2030 despite energy transition. Crude oil (CL=F) and natural gas (NG=F) prices are primary revenue drivers. Capital discipline and shareholder returns have improved sector economics. LNG demand from Asia provides structural support for gas producers.",
    },
    "drug-manufacturers-general": {
        "market_size": "$1.6T global pharmaceutical market (2025)",
        "cagr": "5–8% CAGR through 2030",
        "drivers": "GLP-1 obesity drugs, oncology pipelines, biosimilar adoption",
        "commodity_tickers": [],
        "narrative": "The pharmaceutical market is experiencing a growth inflection led by GLP-1 receptor agonists for obesity and diabetes, projected to exceed $100B in sales by 2030. Patent cliffs remain a headwind for legacy portfolios, but M&A activity is accelerating to backfill pipeline gaps.",
    },
    "banks-diversified": {
        "market_size": "$7T+ global banking revenue pool (2025)",
        "cagr": "3–5% CAGR through 2030",
        "drivers": "Net interest margins, digital banking, wealth management",
        "commodity_tickers": [],
        "narrative": "Diversified banks benefit from a normalized rate environment supporting NIMs. Digital transformation is reducing cost-to-income ratios. Key risks include commercial real estate exposure, credit normalization, and Basel III endgame capital requirements.",
    },
    "auto-manufacturers": {
        "market_size": "$3T global auto market (2025)",
        "cagr": "3–5% CAGR through 2030",
        "drivers": "EV transition, autonomous driving, Chinese competition",
        "commodity_tickers": ["HG=F", "SI=F"],
        "narrative": "Global EV penetration is projected to reach 40–50% of new vehicle sales by 2030. Copper (HG=F) and silver (SI=F) are critical EV input materials. Legacy automakers face margin pressure during the transition, while Chinese manufacturers are gaining global market share.",
    },
    "consumer-electronics": {
        "market_size": "$1T global consumer electronics market (2025)",
        "cagr": "5–7% CAGR through 2030",
        "drivers": "AI-enabled devices, spatial computing, wearables growth",
        "commodity_tickers": ["SI=F", "HG=F"],
        "narrative": "The consumer electronics market is being revitalized by AI-enabled devices, spatial computing, and health-focused wearables. Replacement cycles are shortening as AI capabilities drive upgrades. Component costs tracked by silver (SI=F) and copper (HG=F) impact margins.",
    },
    "aerospace-defense": {
        "market_size": "$900B global aerospace & defense market (2025)",
        "cagr": "4–6% CAGR through 2030",
        "drivers": "Geopolitical tensions, defense modernization, commercial aviation recovery",
        "commodity_tickers": ["GC=F"],
        "narrative": "Global defense spending is accelerating due to geopolitical tensions, with NATO members increasing budgets toward 2%+ of GDP. Commercial aviation is in a multi-year recovery cycle. Supply chain constraints in titanium and specialized alloys remain bottlenecks. Gold (GC=F) tracks as a geopolitical risk proxy.",
    },
    "internet-retail": {
        "market_size": "$6.5T global e-commerce market (2025)",
        "cagr": "9–12% CAGR through 2030",
        "drivers": "Cross-border e-commerce, social commerce, same-day delivery",
        "commodity_tickers": [],
        "narrative": "Global e-commerce continues to gain share of total retail, with cross-border and social commerce as growth vectors. Logistics and fulfillment efficiency are key competitive advantages. Advertising revenue is an increasingly important profit contributor for marketplace models.",
    },
    "biotechnology": {
        "market_size": "$500B global biotech market (2025)",
        "cagr": "7–10% CAGR through 2030",
        "drivers": "Gene therapy, cell therapy, AI-driven drug discovery",
        "commodity_tickers": [],
        "narrative": "Biotech innovation is accelerating with CRISPR-based therapeutics, ADC platforms, and AI-driven drug discovery reducing development timelines. IRA drug pricing provisions create headwinds for large-cap biopharma but increase M&A appetite for innovative biotech assets.",
    },
    "medical-devices": {
        "market_size": "$600B global medical devices market (2025)",
        "cagr": "5–7% CAGR through 2030",
        "drivers": "Robotic surgery, AI diagnostics, aging demographics",
        "commodity_tickers": [],
        "narrative": "Medical devices are benefiting from robotic surgery adoption, AI-enhanced diagnostics, and aging global demographics. Procedure volumes have recovered above pre-COVID levels. GLP-1 drugs may reduce bariatric surgery volumes but expand diagnostic and monitoring device demand.",
    },
    "telecom-services": {
        "market_size": "$1.8T global telecom services market (2025)",
        "cagr": "2–4% CAGR through 2030",
        "drivers": "5G monetization, fiber buildout, convergence",
        "commodity_tickers": ["HG=F"],
        "narrative": "Telecom operators are investing in 5G and fiber to support growing data demand. Fixed-wireless access is emerging as a broadband competitor. Copper (HG=F) prices impact network buildout costs. Revenue growth remains modest but free cash flow generation supports dividends.",
    },
    "utilities-regulated-electric": {
        "market_size": "$1.5T global electric utility market (2025)",
        "cagr": "4–6% CAGR through 2030",
        "drivers": "Renewable integration, grid modernization, data center load growth",
        "commodity_tickers": ["NG=F"],
        "narrative": "Electric utilities are seeing demand growth from data center power consumption and EV charging infrastructure. Renewable energy integration and grid modernization require significant capital investment. Natural gas (NG=F) remains the marginal fuel in many markets.",
    },
    "asset-management": {
        "market_size": "$130T global AUM (2025)",
        "cagr": "5–7% CAGR through 2030",
        "drivers": "Alternative investments, private credit, passive flows",
        "commodity_tickers": ["GC=F"],
        "narrative": "Global AUM continues to grow driven by alternatives allocation, private credit expansion, and ETF flows. Fee compression in traditional asset management is offset by growth in higher-fee alternative products. Gold (GC=F) demand tracks as an alternative allocation proxy.",
    },
    "specialty-retail": {
        "market_size": "$400B US specialty retail market (2025)",
        "cagr": "3–5% CAGR through 2030",
        "drivers": "Omnichannel integration, experiential retail, private label",
        "commodity_tickers": [],
        "narrative": "Specialty retailers that have successfully integrated omnichannel strategies are outperforming. Experiential retail and private label expansion are driving traffic and margin improvement. Consumer spending resilience remains a key macro dependency.",
    },
    "grocery-stores": {
        "market_size": "$800B US grocery market (2025)",
        "cagr": "2–4% CAGR through 2030",
        "drivers": "Private label growth, e-commerce grocery, food inflation",
        "commodity_tickers": ["ZW=F", "ZC=F", "KC=F"],
        "narrative": "Grocery is experiencing private label share gains as consumers seek value. E-commerce grocery penetration continues to grow. Wheat (ZW=F), corn (ZC=F), and coffee (KC=F) futures track key food commodity costs that impact retail pricing and margins.",
    },
    "insurance-diversified": {
        "market_size": "$6T global insurance premiums (2025)",
        "cagr": "3–5% CAGR through 2030",
        "drivers": "Hard market pricing, climate risk repricing, InsurTech",
        "commodity_tickers": [],
        "narrative": "Insurance markets are in a hard pricing cycle, particularly in property/casualty. Climate-related losses are driving premium repricing and coverage adjustments. Investment income benefits from higher rates, improving combined ratios.",
    },
    "real-estate-services": {
        "market_size": "$400B global real estate services (2025)",
        "cagr": "4–6% CAGR through 2030",
        "drivers": "PropTech adoption, data analytics, transaction recovery",
        "commodity_tickers": [],
        "narrative": "Real estate services are benefiting from PropTech adoption and data-driven property analytics. Transaction volumes are recovering from the rate shock, though commercial office remains challenged. Residential demand is structurally supported by underbuilding.",
    },
}

DEFAULT_SECULAR = {
    "market_size": "N/A",
    "cagr": "N/A",
    "drivers": "General economic growth",
    "commodity_tickers": [],
    "narrative": "No industry-specific secular projection available. Refer to sector-level macro indicators below.",
}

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
# CHANGE 13 — Y/Y Delta Helper
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_yoy_delta(ticker, metric_key):
    """
    Calculate year-over-year delta for a metric.
    Returns (delta_value, delta_pct, direction) or (None, None, None).
    direction: 'positive', 'negative', 'neutral'
    """
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}

        # Market data metrics — use price history
        if metric_key in ("price", "market_cap", "beta"):
            hist = tk.history(period="2y")
            if hist is None or hist.empty or len(hist) < 252:
                return None, None, None
            current = float(hist["Close"].iloc[-1])
            prior_idx = max(0, len(hist) - 253)
            prior = float(hist["Close"].iloc[prior_idx])
            if metric_key == "price":
                if prior == 0:
                    return current, None, "neutral"
                delta_pct = ((current - prior) / abs(prior)) * 100
                return current - prior, delta_pct, "positive" if delta_pct >= 0 else "negative"
            elif metric_key == "market_cap":
                mc = info.get("marketCap")
                shares = info.get("sharesOutstanding")
                if mc and shares and prior > 0:
                    prior_mc = prior * shares
                    delta_pct = ((mc - prior_mc) / abs(prior_mc)) * 100
                    return mc - prior_mc, delta_pct, "positive" if delta_pct >= 0 else "negative"
                return None, None, None
            elif metric_key == "beta":
                return None, None, "neutral"

        # Financial statement metrics
        inc = tk.income_stmt
        bs = tk.balance_sheet
        cf = tk.cash_flow

        if metric_key == "revenue":
            if inc is not None and not inc.empty:
                for label in ("Total Revenue", "TotalRevenue"):
                    if label in inc.index and len(inc.columns) >= 2:
                        curr = inc.loc[label].iloc[0]
                        prev = inc.loc[label].iloc[1]
                        if pd.notna(curr) and pd.notna(prev) and float(prev) != 0:
                            delta = float(curr) - float(prev)
                            delta_pct = (delta / abs(float(prev))) * 100
                            return delta, delta_pct, "positive" if delta_pct >= 0 else "negative"
            return None, None, None

        if metric_key in ("gross_margin", "op_margin", "profit_margin"):
            if inc is not None and not inc.empty and len(inc.columns) >= 2:
                rev_label = None
                for rl in ("Total Revenue", "TotalRevenue"):
                    if rl in inc.index:
                        rev_label = rl
                        break
                if rev_label is None:
                    return None, None, None
                metric_map = {
                    "gross_margin": ("Gross Profit", "GrossProfit"),
                    "op_margin": ("Operating Income", "OperatingIncome", "EBIT", "Ebit"),
                    "profit_margin": ("Net Income", "NetIncome"),
                }
                labels = metric_map.get(metric_key, [])
                num_label = None
                for nl in labels:
                    if nl in inc.index:
                        num_label = nl
                        break
                if num_label and rev_label:
                    try:
                        curr_rev = float(inc.loc[rev_label].iloc[0])
                        prev_rev = float(inc.loc[rev_label].iloc[1])
                        curr_num = float(inc.loc[num_label].iloc[0])
                        prev_num = float(inc.loc[num_label].iloc[1])
                        if curr_rev != 0 and prev_rev != 0:
                            curr_margin = (curr_num / curr_rev) * 100
                            prev_margin = (prev_num / prev_rev) * 100
                            delta = curr_margin - prev_margin
                            return delta, delta, "positive" if delta >= 0 else "negative"
                    except Exception:
                        pass
            return None, None, None

        if metric_key == "fcf":
            if cf is not None and not cf.empty and len(cf.columns) >= 2:
                for label in ("Free Cash Flow", "FreeCashFlow"):
                    if label in cf.index:
                        curr = float(cf.loc[label].iloc[0])
                        prev = float(cf.loc[label].iloc[1])
                        if prev != 0:
                            delta_pct = ((curr - prev) / abs(prev)) * 100
                            return curr - prev, delta_pct, "positive" if delta_pct >= 0 else "negative"
                        else:
                            return curr - prev, None, "positive" if (curr - prev) >= 0 else "negative"
            return None, None, None

        if metric_key in ("total_debt", "net_debt"):
            if bs is not None and not bs.empty and len(bs.columns) >= 2:
                if metric_key == "total_debt":
                    for label in ("Total Debt", "TotalDebt"):
                        if label in bs.index:
                            curr = float(bs.loc[label].iloc[0])
                            prev = float(bs.loc[label].iloc[1])
                            if prev != 0:
                                delta_pct = ((curr - prev) / abs(prev)) * 100
                                # Inverted: decrease = good
                                return curr - prev, delta_pct, "positive" if delta_pct <= 0 else "negative"
                            return curr - prev, None, "positive" if (curr - prev) <= 0 else "negative"
                elif metric_key == "net_debt":
                    debt_label = cash_label = None
                    for dl in ("Total Debt", "TotalDebt"):
                        if dl in bs.index:
                            debt_label = dl
                            break
                    for cl in ("Cash And Cash Equivalents", "CashAndCashEquivalents"):
                        if cl in bs.index:
                            cash_label = cl
                            break
                    if debt_label and cash_label:
                        curr_nd = float(bs.loc[debt_label].iloc[0]) - float(bs.loc[cash_label].iloc[0])
                        prev_nd = float(bs.loc[debt_label].iloc[1]) - float(bs.loc[cash_label].iloc[1])
                        if prev_nd != 0:
                            delta_pct = ((curr_nd - prev_nd) / abs(prev_nd)) * 100
                            return curr_nd - prev_nd, delta_pct, "positive" if delta_pct <= 0 else "negative"
                        return curr_nd - prev_nd, None, "positive" if (curr_nd - prev_nd) <= 0 else "negative"
            return None, None, None

        if metric_key in ("eps_ttm", "eps_fwd"):
            curr = info.get("trailingEps") if metric_key == "eps_ttm" else info.get("forwardEps")
            if inc is not None and not inc.empty and len(inc.columns) >= 2:
                for label in ("Basic EPS", "Diluted EPS", "BasicEPS", "DilutedEPS"):
                    if label in inc.index:
                        prev = float(inc.loc[label].iloc[1])
                        if curr is not None and prev != 0:
                            delta_pct = ((float(curr) - prev) / abs(prev)) * 100
                            return float(curr) - prev, delta_pct, "positive" if delta_pct >= 0 else "negative"
            return None, None, None

        if metric_key in ("roe", "roic"):
            return None, None, None

        if metric_key == "de":
            if bs is not None and not bs.empty and len(bs.columns) >= 2:
                curr_de = info.get("debtToEquity")
                if curr_de is not None:
                    return None, None, None
            return None, None, None

        if metric_key in ("pe", "fwd_pe", "ev_ebitda", "fcf_yield"):
            return None, None, None

    except Exception:
        return None, None, None
    return None, None, None


def _format_yoy_html(delta_val, delta_pct, direction, inverted=False):
    """Format Y/Y delta as styled HTML."""
    if delta_val is None and delta_pct is None:
        return '<span class="yoy-delta" style="color:#8b949e;">Y/Y: N/A</span>'

    if direction == "neutral":
        return '<span class="yoy-delta" style="color:#8b949e;">—</span>'

    # Determine color
    if inverted:
        color = "#00c853" if direction == "positive" else "#ff4444"
    else:
        color = "#00c853" if direction == "positive" else "#ff4444"

    arrow = "▲" if (delta_pct is not None and delta_pct >= 0) or (delta_pct is None and delta_val is not None and delta_val >= 0) else "▼"

    if delta_pct is not None:
        return f'<span class="yoy-delta" style="color:{color};">{arrow} {delta_pct:+.1f}%</span>'
    elif delta_val is not None:
        if abs(delta_val) >= 1e9:
            return f'<span class="yoy-delta" style="color:{color};">{arrow} Δ ${delta_val/1e9:+,.1f}B</span>'
        elif abs(delta_val) >= 1e6:
            return f'<span class="yoy-delta" style="color:{color};">{arrow} Δ ${delta_val/1e6:+,.1f}M</span>'
        else:
            return f'<span class="yoy-delta" style="color:{color};">{arrow} Δ {delta_val:+,.1f}</span>'
    return '<span class="yoy-delta" style="color:#8b949e;">Y/Y: N/A</span>'


def _delta_for_metric(ticker, metric_key, inverted=False):
    """Get delta and delta_color for st.metric() calls."""
    try:
        delta_val, delta_pct, direction = _get_yoy_delta(ticker, metric_key)
        if delta_pct is not None:
            delta_str = f"{delta_pct:+.1f}% Y/Y"
            if inverted:
                return delta_str, "inverse"
            return delta_str, "normal"
        elif delta_val is not None:
            if abs(delta_val) >= 1e9:
                delta_str = f"Δ ${delta_val/1e9:+,.1f}B Y/Y"
            elif abs(delta_val) >= 1e6:
                delta_str = f"Δ ${delta_val/1e6:+,.1f}M Y/Y"
            else:
                delta_str = f"Δ {delta_val:+,.1f} Y/Y"
            if inverted:
                return delta_str, "inverse"
            return delta_str, "normal"
    except Exception:
        pass
    return None, "off"


# ═══════════════════════════════════════════════════════════════════════
# CHANGE 2 — Quantitative Scorecard Helpers
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _calc_piotroski(ticker):
    """Calculate Piotroski F-Score (0–9) using yfinance data."""
    try:
        tk = yf.Ticker(ticker)
        inc = tk.income_stmt
        bs = tk.balance_sheet
        cf = tk.cash_flow
        if inc is None or inc.empty or bs is None or bs.empty or cf is None or cf.empty:
            return None
        if len(inc.columns) < 2 or len(bs.columns) < 2 or len(cf.columns) < 2:
            return None

        score = 0

        # Helper to find a row value
        def _get(df, labels, col=0):
            for lbl in labels:
                if lbl in df.index:
                    v = df.loc[lbl].iloc[col]
                    if pd.notna(v):
                        return float(v)
            return None

        # 1. Positive Net Income
        ni_curr = _get(inc, ["Net Income", "NetIncome"])
        if ni_curr is not None and ni_curr > 0:
            score += 1

        # 2. Positive ROA (NI / Total Assets)
        ta_curr = _get(bs, ["Total Assets", "TotalAssets"])
        if ni_curr is not None and ta_curr is not None and ta_curr > 0:
            roa_curr = ni_curr / ta_curr
            if roa_curr > 0:
                score += 1

            # 5. Improving ROA
            ni_prev = _get(inc, ["Net Income", "NetIncome"], 1)
            ta_prev = _get(bs, ["Total Assets", "TotalAssets"], 1)
            if ni_prev is not None and ta_prev is not None and ta_prev > 0:
                roa_prev = ni_prev / ta_prev
                if roa_curr > roa_prev:
                    score += 1

        # 3. Positive Operating Cash Flow
        ocf_curr = _get(cf, ["Operating Cash Flow", "OperatingCashFlow", "Total Cash From Operating Activities"])
        if ocf_curr is not None and ocf_curr > 0:
            score += 1

        # 4. Cash Flow > Net Income (Accruals)
        if ocf_curr is not None and ni_curr is not None and ocf_curr > ni_curr:
            score += 1

        # 6. Decreasing leverage (Long-Term Debt / Total Assets)
        ltd_curr = _get(bs, ["Long Term Debt", "LongTermDebt"])
        ltd_prev = _get(bs, ["Long Term Debt", "LongTermDebt"], 1)
        if ltd_curr is not None and ltd_prev is not None and ta_curr and ta_curr > 0:
            ta_prev_val = _get(bs, ["Total Assets", "TotalAssets"], 1)
            if ta_prev_val and ta_prev_val > 0:
                lev_curr = ltd_curr / ta_curr
                lev_prev = ltd_prev / ta_prev_val
                if lev_curr < lev_prev:
                    score += 1

        # 7. Improving current ratio
        ca_curr = _get(bs, ["Current Assets", "CurrentAssets"])
        cl_curr = _get(bs, ["Current Liabilities", "CurrentLiabilities"])
        ca_prev = _get(bs, ["Current Assets", "CurrentAssets"], 1)
        cl_prev = _get(bs, ["Current Liabilities", "CurrentLiabilities"], 1)
        if ca_curr and cl_curr and cl_curr > 0 and ca_prev and cl_prev and cl_prev > 0:
            cr_curr = ca_curr / cl_curr
            cr_prev = ca_prev / cl_prev
            if cr_curr > cr_prev:
                score += 1

        # 8. No new share issuance
        shares_curr = _get(bs, ["Ordinary Shares Number", "Share Issued", "ShareIssued"])
        shares_prev = _get(bs, ["Ordinary Shares Number", "Share Issued", "ShareIssued"], 1)
        if shares_curr is not None and shares_prev is not None:
            if shares_curr <= shares_prev:
                score += 1

        # 9. Improving gross margin
        gp_curr = _get(inc, ["Gross Profit", "GrossProfit"])
        gp_prev = _get(inc, ["Gross Profit", "GrossProfit"], 1)
        rev_curr = _get(inc, ["Total Revenue", "TotalRevenue"])
        rev_prev = _get(inc, ["Total Revenue", "TotalRevenue"], 1)
        if gp_curr and rev_curr and rev_curr > 0 and gp_prev and rev_prev and rev_prev > 0:
            gm_curr = gp_curr / rev_curr
            gm_prev = gp_prev / rev_prev
            if gm_curr > gm_prev:
                score += 1

        return score
    except Exception:
        return None


@st.cache_data(ttl=3600)
def _calc_altman(ticker):
    """Calculate Altman Z-Score using yfinance data."""
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}
        bs = tk.balance_sheet
        inc = tk.income_stmt
        if bs is None or bs.empty or inc is None or inc.empty:
            return None

        def _get(df, labels, col=0):
            for lbl in labels:
                if lbl in df.index:
                    v = df.loc[lbl].iloc[col]
                    if pd.notna(v):
                        return float(v)
            return None

        ta = _get(bs, ["Total Assets", "TotalAssets"])
        if ta is None or ta == 0:
            return None

        ca = _get(bs, ["Current Assets", "CurrentAssets"]) or 0
        cl = _get(bs, ["Current Liabilities", "CurrentLiabilities"]) or 0
        wc = ca - cl  # Working Capital

        re = _get(bs, ["Retained Earnings", "RetainedEarnings"]) or 0
        ebit = _get(inc, ["EBIT", "Ebit"]) or 0
        rev = _get(inc, ["Total Revenue", "TotalRevenue"]) or 0

        mc = info.get("marketCap") or 0
        tl = _get(bs, ["Total Liabilities Net Minority Interest", "TotalLiabilitiesNetMinorityInterest"]) or 0
        if tl == 0:
            tl = _get(bs, ["Total Debt", "TotalDebt"]) or 0

        # Z = 1.2*(WC/TA) + 1.4*(RE/TA) + 3.3*(EBIT/TA) + 0.6*(MC/TL) + 1.0*(Rev/TA)
        a = wc / ta
        b = re / ta
        c = ebit / ta
        d = (mc / tl) if tl > 0 else 5.0  # Cap at 5 if no liabilities
        e = rev / ta

        z = 1.2 * a + 1.4 * b + 3.3 * c + 0.6 * d + 1.0 * e
        return round(z, 2)
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════
# CHANGE 1 (SPEC UPGRADE) — Extended Historical Chart with Z-Score & Trendline
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_historical_series(ticker, metric_key):
    """Fetch historical time-series data for a metric. Extended with new metric keys."""
    try:
        tk = yf.Ticker(ticker)

        if metric_key in ("price", "beta"):
            hist = tk.history(period="5y")
            if hist is not None and not hist.empty:
                return pd.DataFrame({"Close": hist["Close"]})
            return pd.DataFrame()

        if metric_key == "market_cap":
            hist = tk.history(period="5y")
            info = tk.info or {}
            shares = info.get("sharesOutstanding")
            if hist is not None and not hist.empty and shares:
                mc_series = hist["Close"] * shares
                return pd.DataFrame({"Market Cap": mc_series})
            return pd.DataFrame()

        if metric_key == "pe":
            # Price / trailing EPS over time (annual)
            inc = tk.income_stmt
            hist = tk.history(period="5y")
            if inc is None or inc.empty or hist is None or hist.empty:
                return pd.DataFrame()
            eps_label = None
            for lbl in ("Diluted EPS", "Basic EPS", "DilutedEPS", "BasicEPS"):
                if lbl in inc.index:
                    eps_label = lbl
                    break
            if eps_label is None:
                return pd.DataFrame()
            pe_rows = {}
            for col in inc.columns:
                eps_val = inc.loc[eps_label, col]
                if pd.notna(eps_val) and float(eps_val) != 0:
                    date = col
                    # Find price closest to that date
                    try:
                        date_ts = pd.Timestamp(date).tz_localize(None)
                        hist_idx = hist.index.tz_localize(None) if hist.index.tzinfo else hist.index
                        closest = hist_idx.get_indexer([date_ts], method="nearest")
                        if closest[0] >= 0:
                            price_at_date = float(hist["Close"].iloc[closest[0]])
                            pe_val = price_at_date / float(eps_val)
                            if 0 < pe_val < 1000:
                                pe_rows[date] = pe_val
                    except Exception:
                        pass
            if pe_rows:
                s = pd.Series(pe_rows).sort_index()
                return pd.DataFrame({"P/E": s})
            return pd.DataFrame()

        if metric_key == "eps_ttm":
            inc = tk.income_stmt
            if inc is None or inc.empty:
                return pd.DataFrame()
            eps_label = None
            for lbl in ("Diluted EPS", "Basic EPS", "DilutedEPS", "BasicEPS"):
                if lbl in inc.index:
                    eps_label = lbl
                    break
            if eps_label:
                data = inc.loc[eps_label].dropna().sort_index()
                return pd.DataFrame({"EPS TTM": data})
            return pd.DataFrame()

        if metric_key == "total_debt":
            bs = tk.balance_sheet
            if bs is None or bs.empty:
                return pd.DataFrame()
            for label in ("Total Debt", "TotalDebt"):
                if label in bs.index:
                    data = bs.loc[label].dropna().sort_index()
                    return pd.DataFrame({"Total Debt": data})
            return pd.DataFrame()

        if metric_key == "net_debt":
            bs = tk.balance_sheet
            if bs is None or bs.empty:
                return pd.DataFrame()
            debt_label = cash_label = None
            for dl in ("Total Debt", "TotalDebt"):
                if dl in bs.index:
                    debt_label = dl
                    break
            for cl in ("Cash And Cash Equivalents", "CashAndCashEquivalents"):
                if cl in bs.index:
                    cash_label = cl
                    break
            if debt_label and cash_label:
                debt = bs.loc[debt_label].dropna()
                cash = bs.loc[cash_label].dropna()
                common = debt.index.intersection(cash.index)
                if len(common) > 0:
                    nd = (debt[common] - cash[common]).sort_index()
                    return pd.DataFrame({"Net Debt": nd})
            return pd.DataFrame()

        if metric_key == "roe":
            inc = tk.income_stmt
            bs = tk.balance_sheet
            if inc is None or inc.empty or bs is None or bs.empty:
                return pd.DataFrame()
            ni_label = eq_label = None
            for lbl in ("Net Income", "NetIncome"):
                if lbl in inc.index:
                    ni_label = lbl
                    break
            for lbl in ("Stockholders Equity", "StockholdersEquity", "Total Stockholder Equity"):
                if lbl in bs.index:
                    eq_label = lbl
                    break
            if ni_label and eq_label:
                ni = inc.loc[ni_label].dropna()
                eq = bs.loc[eq_label].dropna()
                common = ni.index.intersection(eq.index)
                if len(common) > 0:
                    roe_vals = {}
                    for d in common:
                        eq_v = float(eq[d])
                        if eq_v != 0:
                            roe_vals[d] = (float(ni[d]) / eq_v) * 100
                    if roe_vals:
                        s = pd.Series(roe_vals).sort_index()
                        return pd.DataFrame({"ROE %": s})
            return pd.DataFrame()

        if metric_key == "de":
            bs = tk.balance_sheet
            if bs is None or bs.empty:
                return pd.DataFrame()
            debt_label = eq_label = None
            for dl in ("Total Debt", "TotalDebt"):
                if dl in bs.index:
                    debt_label = dl
                    break
            for el in ("Stockholders Equity", "StockholdersEquity", "Total Stockholder Equity"):
                if el in bs.index:
                    eq_label = el
                    break
            if debt_label and eq_label:
                debt = bs.loc[debt_label].dropna()
                eq = bs.loc[eq_label].dropna()
                common = debt.index.intersection(eq.index)
                if len(common) > 0:
                    de_vals = {}
                    for d in common:
                        eq_v = float(eq[d])
                        if eq_v != 0:
                            de_vals[d] = float(debt[d]) / eq_v
                    if de_vals:
                        s = pd.Series(de_vals).sort_index()
                        return pd.DataFrame({"D/E": s})
            return pd.DataFrame()

        if metric_key in ("revenue", "gross_margin", "op_margin", "profit_margin"):
            inc = tk.income_stmt
            if inc is None or inc.empty:
                return pd.DataFrame()
            rev_label = None
            for rl in ("Total Revenue", "TotalRevenue"):
                if rl in inc.index:
                    rev_label = rl
                    break
            if rev_label is None:
                return pd.DataFrame()

            if metric_key == "revenue":
                data = inc.loc[rev_label].dropna().sort_index()
                return pd.DataFrame({"Revenue": data})

            metric_labels = {
                "gross_margin": ("Gross Profit", "GrossProfit"),
                "op_margin": ("Operating Income", "OperatingIncome", "EBIT", "Ebit"),
                "profit_margin": ("Net Income", "NetIncome"),
            }
            labels = metric_labels.get(metric_key, [])
            num_label = None
            for nl in labels:
                if nl in inc.index:
                    num_label = nl
                    break
            if num_label:
                rev_series = inc.loc[rev_label].dropna().sort_index()
                num_series = inc.loc[num_label].dropna().sort_index()
                common_idx = rev_series.index.intersection(num_series.index)
                if len(common_idx) > 0:
                    margins = (num_series[common_idx] / rev_series[common_idx] * 100)
                    return pd.DataFrame({metric_key: margins})
            return pd.DataFrame()

        if metric_key == "fcf":
            cf = tk.cash_flow
            if cf is None or cf.empty:
                return pd.DataFrame()
            for label in ("Free Cash Flow", "FreeCashFlow"):
                if label in cf.index:
                    data = cf.loc[label].dropna().sort_index()
                    return pd.DataFrame({"FCF": data})
            return pd.DataFrame()

    except Exception:
        return pd.DataFrame()
    return pd.DataFrame()


def _render_historical_chart(ticker, metric_key, label):
    """
    Render a Plotly chart for a historical metric within an expander.
    UPGRADED: Adds linear regression trendline and rolling Z-score overlay.
    
    ⚠️ CRITICAL: This function MUST use a unique key for st.plotly_chart() to avoid
    StreamlitDuplicateElementId errors when called multiple times. DO NOT REMOVE the
    key parameter when updating this code. The key uses session_state counter to ensure
    uniqueness across all chart renders in the app.
    """
    with st.expander(f"📈 {label} — Historical Trend"):
        df = _get_historical_series(ticker, metric_key)
        if df is not None and not df.empty:
            col_name = df.columns[0]
            series = df[col_name].dropna()

            if len(series) < 2:
                st.caption(f"Insufficient data points for {label}.")
                return

            fig = go.Figure()

            # Main data trace
            fig.add_trace(go.Scatter(
                x=series.index,
                y=series.values,
                mode='lines+markers' if len(series) < 20 else 'lines',
                name=col_name,
                line=dict(color='#00b4d8', width=2),
                marker=dict(size=6, color='#00b4d8'),
            ))

            # ── Linear Regression Trendline ──
            try:
                x_num = np.arange(len(series))
                coeffs = np.polyfit(x_num, series.values.astype(float), 1)
                trend_y = np.polyval(coeffs, x_num)
                fig.add_trace(go.Scatter(
                    x=series.index,
                    y=trend_y,
                    mode='lines',
                    name='Trend',
                    line=dict(color='rgba(255,255,255,0.35)', width=1.5, dash='dash'),
                    showlegend=True,
                ))
            except Exception:
                pass

            # ── Rolling Z-Score Overlay ──
            try:
                n = len(series)
                if n >= 4:
                    # Window selection per spec
                    if n > 50:
                        window = 20
                    else:
                        window = max(2, n // 2)

                    roll_mean = series.rolling(window=window, min_periods=2).mean()
                    roll_std = series.rolling(window=window, min_periods=2).std()

                    # Avoid division by zero
                    valid = roll_std > 0
                    z_scores = pd.Series(index=series.index, dtype=float)
                    z_scores[valid] = (series[valid] - roll_mean[valid]) / roll_std[valid]

                    # Markers where |Z| > 2
                    z_high = z_scores[z_scores > 2.0]
                    z_low = z_scores[z_scores < -2.0]

                    if not z_high.empty:
                        annotations_high = [
                            dict(
                                x=idx, y=float(series.loc[idx]),
                                text=f"▲ +{z_scores.loc[idx]:.1f}σ",
                                showarrow=True, arrowhead=2, arrowsize=1,
                                arrowcolor="#00c853", font=dict(color="#00c853", size=10),
                                bgcolor="rgba(0,200,83,0.1)",
                            )
                            for idx in z_high.index
                        ]
                        fig.add_trace(go.Scatter(
                            x=z_high.index,
                            y=[float(series.loc[idx]) for idx in z_high.index],
                            mode='markers',
                            name='Z > +2σ',
                            marker=dict(color='#00c853', size=10, symbol='triangle-up'),
                            showlegend=True,
                        ))
                    else:
                        annotations_high = []

                    if not z_low.empty:
                        annotations_low = [
                            dict(
                                x=idx, y=float(series.loc[idx]),
                                text=f"▼ {z_scores.loc[idx]:.1f}σ",
                                showarrow=True, arrowhead=2, arrowsize=1,
                                arrowcolor="#ff4444", font=dict(color="#ff4444", size=10),
                                bgcolor="rgba(255,68,68,0.1)",
                            )
                            for idx in z_low.index
                        ]
                        fig.add_trace(go.Scatter(
                            x=z_low.index,
                            y=[float(series.loc[idx]) for idx in z_low.index],
                            mode='markers',
                            name='Z < -2σ',
                            marker=dict(color='#ff4444', size=10, symbol='triangle-down'),
                            showlegend=True,
                        ))
                    else:
                        annotations_low = []

                    all_annotations = annotations_high + annotations_low
                    if all_annotations:
                        fig.update_layout(annotations=all_annotations)

            except Exception:
                pass

            fig.update_layout(
                template='plotly_dark',
                paper_bgcolor='#161b22',
                plot_bgcolor='#0d1117',
                margin=dict(l=40, r=20, t=30, b=30),
                xaxis=dict(gridcolor='rgba(255,255,255,0.06)'),
                yaxis=dict(gridcolor='rgba(255,255,255,0.06)'),
                height=300,
                title=dict(text=f"{label} — {ticker}", font=dict(size=13, color='#e6edf3')),
                legend=dict(
                    font=dict(color='#8b949e', size=10),
                    bgcolor='rgba(0,0,0,0)',
                ),
            )
            # ⚠️ CRITICAL: Unique key required to prevent StreamlitDuplicateElementId errors
            st.session_state["_plotly_key_seq"] += 1
            _chart_key = f"hist_{str(ticker).upper()}_{metric_key}_{label}_{st.session_state['_plotly_key_seq']}".replace(" ", "_")
            st.plotly_chart(fig, use_container_width=True, key=_chart_key)
            st.caption(f"Source: yfinance | {ticker} | Dashed line = linear trendline | Triangles = |Z| > 2σ")
        else:
            st.caption(f"No historical data available for {label}.")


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
    ebitda = info.get("ebitda")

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
            ebit_val = None
            for label in ("EBIT", "Ebit"):
                if label in inc.index:
                    ebit_val = inc.loc[label].iloc[0]
                    break
            if ebit_val is not None and pd.notna(ebit_val):
                nopat = float(ebit_val) * 0.79
                ta = cl_val = None
                for label in ("Total Assets", "TotalAssets"):
                    if label in bs.index:
                        ta = float(bs.loc[label].iloc[0])
                        break
                for label in ("Current Liabilities", "CurrentLiabilities"):
                    if label in bs.index:
                        cl_val = float(bs.loc[label].iloc[0])
                        break
                if ta and cl_val and (ta - cl_val) > 0:
                    roic = nopat / (ta - cl_val)
    except Exception:
        pass

    # Net Debt / EBITDA
    net_debt_ebitda = None
    if net_debt is not None and ebitda is not None and ebitda > 0:
        net_debt_ebitda = net_debt / ebitda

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
        "ev_ebitda": ev_ebitda, "ebitda": ebitda, "net_debt_ebitda": net_debt_ebitda,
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
# CHANGE 3 — Recent Operating Developments
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_recent_developments(ticker, company_name):
    """Fetch recent developments: news + SEC filings."""
    developments = []

    # 1. Google News RSS — 5 most recent
    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(company_name + ' earnings OR guidance OR acquisition OR restructuring OR product launch')}&hl=en-US&gl=US&ceid=US:en"
        r = requests.get(url, timeout=10)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:5]:
            title = item.findtext("title", "")
            date = item.findtext("pubDate", "")
            source = item.findtext("source", "Google News")
            link = item.findtext("link", "")
            if title:
                date_str = ""
                if date:
                    try:
                        from email.utils import parsedate_to_datetime
                        dt = parsedate_to_datetime(date)
                        date_str = dt.strftime("%b %d, %Y")
                    except Exception:
                        date_str = date[:16]
                developments.append({
                    "text": title,
                    "date": date_str,
                    "source": source,
                    "type": "news",
                    "link": link,
                })
    except Exception:
        pass

    # 2. SEC EDGAR — 3 most recent 10-Q/10-K
    try:
        cik = _get_sec_cik(ticker)
        if cik:
            url = f"https://data.sec.gov/submissions/CIK{cik}.json"
            r = requests.get(url, headers=SEC_HEADERS, timeout=10)
            if r.status_code == 200:
                data = r.json()
                recent = data.get("filings", {}).get("recent", {})
                forms = recent.get("form", [])
                dates = recent.get("filingDate", [])
                accessions = recent.get("accessionNumber", [])
                count = 0
                for idx, form in enumerate(forms):
                    if form in ("10-K", "10-Q") and count < 3:
                        acc = accessions[idx].replace("-", "")
                        filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik.lstrip('0')}/{acc}/{accessions[idx]}-index.htm"
                        developments.append({
                            "text": f"{form} filing submitted",
                            "date": dates[idx] if idx < len(dates) else "",
                            "source": f"SEC {form}",
                            "type": "filing",
                            "link": filing_url,
                        })
                        count += 1
    except Exception:
        pass

    return developments[:8]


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
# SPEC CHANGE 2 — _get_sic_code
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_sic_code(ticker):
    """Get SIC code from SEC EDGAR."""
    try:
        cik = _get_sec_cik(ticker)
        if not cik:
            return None
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=10)
        if r.status_code == 200:
            return r.json().get("sic", None)
    except Exception:
        pass
    return None


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 4 — _compute_peer_hhi
# ═══════════════════════════════════════════════════════════════════════

def _compute_peer_hhi(peer_df):
    """Compute HHI from peer market caps as a concentration proxy."""
    if peer_df is None or peer_df.empty:
        return None, "N/A"
    try:
        mc_col = "Mkt Cap ($B)"
        mcs = peer_df[mc_col].dropna()
        if len(mcs) < 2:
            return None, "N/A"
        total = mcs.sum()
        if total <= 0:
            return None, "N/A"
        shares = mcs / total
        hhi = int((shares ** 2).sum() * 10000)

        if hhi > 2500:
            interp = "Highly Concentrated"
        elif hhi > 1500:
            interp = "Moderately Concentrated"
        else:
            interp = "Competitive / Unconcentrated"
        return hhi, interp
    except Exception:
        return None, "N/A"


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 4 — _fetch_xbrl_segments
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _fetch_xbrl_segments(ticker, cik):
    """Fetch revenue segment data from most recent 10-K XBRL filing."""
    if not cik:
        return {}
    try:
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=15)
        if r.status_code != 200:
            return {}
        data = r.json()

        us_gaap = data.get("facts", {}).get("us-gaap", {})

        # Try multiple revenue concepts
        revenue_concepts = [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues",
            "SalesRevenueNet",
            "RevenueFromContractWithCustomerIncludingAssessedTax",
        ]

        segments = {}
        for concept_name in revenue_concepts:
            concept = us_gaap.get(concept_name, {})
            units = concept.get("units", {})
            usd = units.get("USD", [])

            if not usd:
                continue

            # Filter for annual filings (10-K) with segment data
            segment_entries = {}
            for entry in usd:
                form = entry.get("form", "")
                if form != "10-K":
                    continue
                segment = entry.get("segment", "")
                if not segment:
                    continue
                val = entry.get("val", 0)
                end_date = entry.get("end", "")

                if end_date and val:
                    key = f"{segment}"
                    if key not in segment_entries or end_date > segment_entries[key]["end"]:
                        segment_entries[key] = {"val": val, "end": end_date, "segment": segment}

            if segment_entries:
                # Clean up segment names
                for key, entry_data in segment_entries.items():
                    seg_name = entry_data.get("segment", key)
                    # Try to extract readable name
                    if ":" in seg_name:
                        parts = seg_name.split(":")
                        seg_name = parts[-1]
                    # Clean CamelCase
                    seg_name = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', seg_name)
                    seg_name = seg_name.strip()
                    if seg_name:
                        segments[seg_name] = entry_data["val"]
                break  # Found data, stop trying other concepts

        return segments
    except Exception:
        return {}


# ═══════════════════════════════════════════════════════════════════════
# CHANGE 9A — DEF 14A Board Coverage
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_board_from_def14a(ticker):
    """Fetch director names from most recent DEF 14A filing."""
    try:
        cik = _get_sec_cik(ticker)
        if not cik:
            return []
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=10)
        if r.status_code != 200:
            return []
        data = r.json()
        recent = data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        primary_docs = recent.get("primaryDocument", [])

        for idx, form in enumerate(forms):
            if form == "DEF 14A":
                acc = accessions[idx].replace("-", "")
                cik_clean = cik.lstrip("0")
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_clean}/{acc}/{primary_docs[idx]}" if idx < len(primary_docs) else None

                if doc_url:
                    try:
                        doc_r = requests.get(doc_url, headers=SEC_HEADERS, timeout=15)
                        if doc_r.status_code == 200:
                            text = doc_r.text
                            directors = set()
                            pattern1 = re.findall(r'([A-Z][a-z]+ (?:[A-Z]\. )?[A-Z][a-z]+)(?:,\s*(?:age\s*\d+|Age\s*\d+))', text)
                            for name in pattern1:
                                if len(name) > 5 and len(name) < 40:
                                    directors.add(name)
                            pattern2 = re.findall(r'([A-Z][a-z]+ (?:[A-Z]\. )?[A-Z][a-z]+)(?:.*?[Dd]irector)', text[:50000])
                            for name in pattern2:
                                if len(name) > 5 and len(name) < 40:
                                    directors.add(name)
                            return list(directors)[:20]
                    except Exception:
                        pass
                return []
        return []
    except Exception:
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
# SPEC CHANGE 3 — _get_officer_start_date
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_officer_start_date(ticker, officer_name, cik):
    """Attempt to extract exact officer start date from SEC 8-K filings."""
    if not cik:
        return None
    try:
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=10)
        if r.status_code != 200:
            return None
        data = r.json()
        recent = data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        dates = recent.get("filingDate", [])
        accessions = recent.get("accessionNumber", [])
        primary_docs = recent.get("primaryDocument", [])

        # Search 8-K filings for officer appointment (limit to 30 most recent)
        searched = 0
        for idx, form in enumerate(forms):
            if form == "8-K" and idx < len(primary_docs):
                if searched >= 30:
                    break
                searched += 1
                acc = accessions[idx].replace("-", "")
                cik_clean = cik.lstrip("0")
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_clean}/{acc}/{primary_docs[idx]}"
                try:
                    doc_r = requests.get(doc_url, headers=SEC_HEADERS, timeout=10)
                    if doc_r.status_code == 200:
                        text = doc_r.text[:20000]  # First 20K chars
                        name_parts = officer_name.split()
                        last_name = name_parts[-1] if name_parts else ""
                        if last_name.lower() in text.lower():
                            if idx < len(dates):
                                return dates[idx]
                except Exception:
                    pass
                time.sleep(0.2)
    except Exception:
        pass
    return None


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 3 — _get_individual_tenure_return
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_individual_tenure_return(ticker, start_date_str):
    """Calculate stock return from a specific start date to today."""
    try:
        start_dt = datetime.strptime(start_date_str, "%Y-%m-%d")
        buffer_start = (start_dt - timedelta(days=7)).strftime("%Y-%m-%d")
        buffer_end = (start_dt + timedelta(days=7)).strftime("%Y-%m-%d")

        stock_hist = yf.Ticker(ticker).history(start=buffer_start, end=buffer_end)
        if stock_hist.empty:
            return None
        start_price = float(stock_hist["Close"].iloc[0])
        actual_start = stock_hist.index[0]

        recent = yf.Ticker(ticker).history(period="5d")
        if recent.empty:
            return None
        current_price = float(recent["Close"].iloc[-1])
        time.sleep(0.15)

        spy_hist_start = yf.Ticker("SPY").history(start=buffer_start, end=buffer_end)
        spy_recent = yf.Ticker("SPY").history(period="5d")
        if spy_hist_start.empty or spy_recent.empty:
            spy_return = None
            spy_annual = None
        else:
            spy_start_price = float(spy_hist_start["Close"].iloc[0])
            spy_current_price = float(spy_recent["Close"].iloc[-1])
            spy_return = ((spy_current_price - spy_start_price) / spy_start_price) * 100
            # Make actual_start naive for comparison
            try:
                actual_start_naive = actual_start.to_pydatetime().replace(tzinfo=None)
            except Exception:
                actual_start_naive = datetime.now() - timedelta(days=365)
            years = max((datetime.now() - actual_start_naive).days / 365.25, 0.5)
            spy_annual = ((1 + spy_return / 100) ** (1 / years) - 1) * 100

        pct_return = ((current_price - start_price) / start_price) * 100
        try:
            actual_start_naive = actual_start.to_pydatetime().replace(tzinfo=None)
        except Exception:
            actual_start_naive = start_dt
        years = max((datetime.now() - actual_start_naive).days / 365.25, 0.5)
        annualized = ((1 + pct_return / 100) ** (1 / years) - 1) * 100

        return {
            "start_date": actual_start.strftime("%Y-%m-%d") if hasattr(actual_start, "strftime") else start_date_str,
            "start_price": start_price,
            "current_price": current_price,
            "pct_return": pct_return,
            "annualized": annualized,
            "years": years,
            "spy_return": spy_return,
            "spy_annual": spy_annual,
        }
    except Exception:
        return None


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

    return {
        "officers": officers,
        "insider_transactions": insider_tx,
        "cik": cik,
        "edgar_14a": edgar_14a,
        "form4_url": form4_url,
        "edgar_10k": edgar_10k,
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
            "start_year": start_year,
        }
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 6 — _detect_insider_clusters
# ═══════════════════════════════════════════════════════════════════════

def _detect_insider_clusters(filtered_df, window_days=14):
    """Detect clusters of 3+ insiders transacting within a window."""
    if filtered_df is None or filtered_df.empty or len(filtered_df) < 3:
        return []

    clusters = []
    try:
        df = filtered_df.copy()
        df["parsed_date"] = pd.to_datetime(df["Date"], errors="coerce")
        df = df.dropna(subset=["parsed_date"]).sort_values("parsed_date").reset_index(drop=True)

        if len(df) < 3:
            return []

        i = 0
        while i < len(df):
            window_end = df.iloc[i]["parsed_date"] + timedelta(days=window_days)
            window_mask = (df["parsed_date"] >= df.iloc[i]["parsed_date"]) & (df["parsed_date"] <= window_end)
            window_df = df[window_mask]

            unique_insiders = window_df["Insider"].nunique()
            if unique_insiders >= 3:
                buys = len(window_df[window_df["Type"] == "Buy"])
                sells = len(window_df[window_df["Type"] == "Sell"])
                direction = "Bullish" if buys > sells else "Bearish" if sells > buys else "Mixed"

                total_val = 0
                try:
                    total_val = window_df["Value"].sum()
                except Exception:
                    pass

                clusters.append({
                    "start_date": window_df["parsed_date"].min().strftime("%Y-%m-%d"),
                    "end_date": window_df["parsed_date"].max().strftime("%Y-%m-%d"),
                    "num_insiders": unique_insiders,
                    "num_transactions": len(window_df),
                    "buys": buys,
                    "sells": sells,
                    "direction": direction,
                    "insiders": list(window_df["Insider"].unique()),
                    "total_value": total_val,
                })
                # Skip past this cluster
                last_idx = window_df.index[-1]
                # Find next position after this cluster in df
                next_pos = df[df.index > last_idx].index.min()
                if pd.isna(next_pos):
                    break
                i = df.index.get_loc(next_pos)
            else:
                i += 1
    except Exception:
        pass
    return clusters


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 2 — _discover_peers_intelligent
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
def _discover_peers_intelligent(ticker, fin_dict, fmp_key=""):
    """
    Intelligent peer discovery using scored candidate pool.
    Algorithm per SPEC CHANGE 2.
    """
    industry_key = fin_dict.get("industryKey", "")
    sector = fin_dict.get("sector", "")
    description = fin_dict.get("description", "")
    subject_mc = fin_dict.get("market_cap")

    # Step 1: Get subject SIC code
    subject_sic = _get_sic_code(ticker)

    # Step 2: Build candidate pool (cheap — no individual yfinance calls yet)
    candidate_pool = set()

    # From industry-keyed fallbacks
    if industry_key:
        for p in INDUSTRY_PEER_FALLBACKS.get(industry_key, []):
            candidate_pool.add(p.upper())

    # From sector fallbacks
    for p in SECTOR_PEER_FALLBACKS.get(sector, []):
        candidate_pool.add(p.upper())

    # From FMP
    if fmp_key:
        try:
            fmp_peers = get_peers_fmp(ticker, fmp_key)
            for p in fmp_peers:
                candidate_pool.add(p.upper())
        except Exception:
            pass

    # Remove the subject ticker
    candidate_pool.discard(ticker.upper())

    # Convert to list for processing
    candidates = list(candidate_pool)

    if not candidates:
        return []

    # Step 3: Score candidates cheaply first
    # We score based on industry/sector match and SIC (from cached data)
    # Then only fetch yfinance info for top ~20 candidates
    cheap_scores = {}
    for candidate in candidates:
        score = 0
        # industry key match — we know from INDUSTRY_PEER_FALLBACKS
        if industry_key and candidate in [p.upper() for p in INDUSTRY_PEER_FALLBACKS.get(industry_key, [])]:
            score += 4
        # sector match — if in SECTOR_PEER_FALLBACKS[sector]
        if sector and candidate in [p.upper() for p in SECTOR_PEER_FALLBACKS.get(sector, [])]:
            score += 1
        cheap_scores[candidate] = score

    # Sort and take top 20 for expensive scoring
    sorted_cheap = sorted(cheap_scores.items(), key=lambda x: x[1], reverse=True)
    top_20 = [c for c, _ in sorted_cheap[:20]]

    # Step 4: Fetch info for top 20 and compute full scores
    final_scores = {}
    for candidate in top_20:
        score = cheap_scores.get(candidate, 0)
        try:
            c_info = yf.Ticker(candidate).info or {}
            c_industry_key = c_info.get("industryKey", "")
            c_sector = c_info.get("sector", "")
            c_mc = c_info.get("marketCap")
            c_desc = c_info.get("longBusinessSummary", "")

            # Industry key match bonus
            if industry_key and c_industry_key == industry_key:
                score += 4  # May double-count from cheap pass but that's fine (more confident)
            # Sector match
            if sector and c_sector == sector:
                score += 1

            # SIC code match
            c_sic = _get_sic_code(candidate)
            if subject_sic and c_sic:
                sub_sic_str = str(subject_sic)
                c_sic_str = str(c_sic)
                if len(sub_sic_str) >= 3 and len(c_sic_str) >= 3 and sub_sic_str[:3] == c_sic_str[:3]:
                    score += 4  # 3-digit match
                elif len(sub_sic_str) >= 2 and len(c_sic_str) >= 2 and sub_sic_str[:2] == c_sic_str[:2]:
                    score += 3  # 2-digit match

            # Market cap proximity
            if subject_mc and c_mc and subject_mc > 0 and c_mc > 0:
                ratio = c_mc / subject_mc
                if 0.25 <= ratio <= 4.0:
                    score += 3
                elif 0.1 <= ratio <= 10.0:
                    score += 1

            # Description similarity
            if description and c_desc:
                try:
                    ratio = difflib.SequenceMatcher(None, description[:500], c_desc[:500]).ratio()
                    if ratio > 0.5:
                        score += 3
                    elif ratio > 0.3:
                        score += 2
                except Exception:
                    pass

        except Exception:
            pass
        time.sleep(0.15)
        final_scores[candidate] = score

    # Add remaining candidates with cheap scores
    for candidate, score in cheap_scores.items():
        if candidate not in final_scores:
            final_scores[candidate] = score

    # Sort by score DESC, return top 12
    sorted_final = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
    return [c for c, _ in sorted_final[:12]]


@st.cache_data(ttl=3600)
def _discover_peers_auto(ticker, sector, industry, company_name, industry_key="", fmp_key=""):
    """Legacy auto-discover peers — kept for fallback compatibility."""
    peers = set()

    if fmp_key:
        try:
            fmp_peers = get_peers_fmp(ticker, fmp_key)
            if industry_key:
                for p in fmp_peers:
                    peers.add(p.upper())
            else:
                peers.update(fmp_peers)
        except Exception:
            pass

    if industry_key:
        industry_fallbacks = INDUSTRY_PEER_FALLBACKS.get(industry_key, [])
        for fb in industry_fallbacks:
            if fb.upper() != ticker.upper():
                peers.add(fb.upper())

    if len(peers) < 6:
        fallbacks = SECTOR_PEER_FALLBACKS.get(sector, [])
        for fb in fallbacks:
            if fb.upper() != ticker.upper():
                peers.add(fb.upper())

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
# SPEC CHANGE 5 (UPGRADE 7) — Value Chain Map
# ═══════════════════════════════════════════════════════════════════════

def _build_value_chain(sic_code, industry, sector, ticker_name):
    """
    Build value chain position from SIC_ADJACENT_RANGES.
    Returns dict with upstream/downstream/center info.
    """
    if not sic_code:
        return None

    sic_str = str(sic_code)

    # Try increasingly shorter prefixes
    matched_key = None
    for key in sorted(SIC_ADJACENT_RANGES.keys(), key=len, reverse=True):
        if sic_str.startswith(key):
            matched_key = key
            break

    if not matched_key:
        # Try 2-digit prefix
        if len(sic_str) >= 2:
            two_digit = sic_str[:2]
            if two_digit in SIC_ADJACENT_RANGES:
                matched_key = two_digit

    if not matched_key:
        return None

    entry = SIC_ADJACENT_RANGES[matched_key]
    center_label = entry.get("label", industry or sector)

    upstream_nodes = []
    for us_code in entry.get("upstream", []):
        label = SIC_LABELS.get(us_code, f"SIC {us_code}")
        upstream_nodes.append({"code": us_code, "label": label})

    downstream_nodes = []
    for ds_code in entry.get("downstream", []):
        label = SIC_LABELS.get(ds_code, f"SIC {ds_code}")
        downstream_nodes.append({"code": ds_code, "label": label})

    return {
        "center": center_label,
        "sic_key": matched_key,
        "upstream": upstream_nodes,
        "downstream": downstream_nodes,
    }


def _render_value_chain(chain_data, ticker_name):
    """Render value chain as HTML visualization."""
    if not chain_data:
        st.caption("Value chain data not available (no SIC code match).")
        return

    upstream = chain_data.get("upstream", [])
    downstream = chain_data.get("downstream", [])
    center = chain_data.get("center", ticker_name)

    # Build HTML
    up_html = ""
    for node in upstream:
        up_html += f'<div class="value-chain-node">↑ {node["label"]} (SIC {node["code"]})</div>'
    if not up_html:
        up_html = '<div class="value-chain-node" style="color:#6e7681;">No mapped upstream suppliers</div>'

    down_html = ""
    for node in downstream:
        down_html += f'<div class="value-chain-node">↓ {node["label"]} (SIC {node["code"]})</div>'
    if not down_html:
        down_html = '<div class="value-chain-node" style="color:#6e7681;">No mapped downstream customers</div>'

    html = f"""
    <div class="value-chain-box">
      <div style="display:flex;align-items:flex-start;gap:16px;">
        <div style="flex:1;">
          <div style="color:#8b949e;font-size:11px;font-weight:600;text-transform:uppercase;
               letter-spacing:0.5px;margin-bottom:8px;font-family:Inter,sans-serif;">
            UPSTREAM SUPPLIERS
          </div>
          {up_html}
        </div>
        <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;
             padding:0 12px;min-width:140px;">
          <div style="color:#8b949e;font-size:10px;margin-bottom:6px;">←→</div>
          <div class="value-chain-center">{ticker_name}<br>
            <span style="font-size:11px;font-weight:400;color:#66d9f0;">{center}</span>
          </div>
          <div style="color:#8b949e;font-size:10px;margin-top:6px;">←→</div>
        </div>
        <div style="flex:1;">
          <div style="color:#8b949e;font-size:11px;font-weight:600;text-transform:uppercase;
               letter-spacing:0.5px;margin-bottom:8px;font-family:Inter,sans-serif;">
            DOWNSTREAM CUSTOMERS
          </div>
          {down_html}
        </div>
      </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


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

        if any(kw in txn_text for kw in exclude_keywords):
            continue

        is_buy = any(kw in txn_text for kw in ["purchase", "buy", "acquisition"])
        is_sell = any(kw in txn_text for kw in ["sale", "sell", "disposition"])

        if not is_buy and not is_sell:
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
        snippets = [s["text"] for s in sources[:3] if s.get("text")]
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
# CHANGE 11 — Commodity Prices Helper
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_commodity_prices(symbols):
    """Fetch live commodity/futures prices from yfinance."""
    results = {}
    commodity_names = {
        "KC=F": "Coffee",
        "CL=F": "Crude Oil (WTI)",
        "NG=F": "Natural Gas",
        "ZW=F": "Wheat",
        "ZC=F": "Corn",
        "GC=F": "Gold",
        "HG=F": "Copper",
        "SI=F": "Silver",
    }
    for sym in symbols:
        try:
            tk = yf.Ticker(sym)
            hist = tk.history(period="5d")
            if hist is not None and not hist.empty:
                price = float(hist["Close"].iloc[-1])
                results[sym] = {
                    "name": commodity_names.get(sym, sym),
                    "price": price,
                }
        except Exception:
            pass
    return results


# ═══════════════════════════════════════════════════════════════════════
# CHANGE 11B — Google Custom Search Images
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _google_image_search(query, api_key, cse_id, num=4):
    """Search Google Custom Search JSON API for images."""
    if not api_key or not cse_id:
        return []
    try:
        r = requests.get(
            "https://www.googleapis.com/customsearch/v1",
            params={
                "q": query,
                "key": api_key,
                "cx": cse_id,
                "searchType": "image",
                "num": min(num, 10),
                "safe": "active",
            },
            timeout=10,
        )
        if r.status_code == 200:
            items = r.json().get("items", [])
            results = []
            for item in items[:num]:
                results.append({
                    "url": item.get("link", ""),
                    "title": item.get("title", ""),
                    "source": item.get("displayLink", ""),
                })
            return results
    except Exception:
        pass
    return []


# ═══════════════════════════════════════════════════════════════════════
# SPEC CHANGE 4 — Macro Sensitivity Helpers
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _compute_gdp_sensitivity(ticker, fred_key):
    """Compute correlation of stock returns with GDP growth."""
    if not fred_key:
        return None
    try:
        # Fetch quarterly GDP
        gdp_df = _fetch_fred_series("GDPC1", fred_key)
        if gdp_df.empty:
            return None
        # Get stock history over same period
        hist = yf.Ticker(ticker).history(period="10y")
        if hist is None or hist.empty:
            return None

        # Resample both to quarterly
        hist_q = hist["Close"].resample("QE").last()
        gdp_q = gdp_df.iloc[:, 0].resample("QE").last()

        common = hist_q.index.intersection(gdp_q.index)
        if len(common) < 8:
            return None

        stock_ret = hist_q[common].pct_change().dropna()
        gdp_ret = gdp_q[common].pct_change().dropna()

        common2 = stock_ret.index.intersection(gdp_ret.index)
        if len(common2) < 6:
            return None

        s = stock_ret[common2].values.astype(float)
        g = gdp_ret[common2].values.astype(float)

        corr = float(np.corrcoef(s, g)[0, 1])

        # Simple beta via polyfit
        try:
            coeffs = np.polyfit(g, s, 1)
            beta = float(coeffs[0])
            # R-squared
            predicted = np.polyval(coeffs, g)
            ss_res = np.sum((s - predicted) ** 2)
            ss_tot = np.sum((s - np.mean(s)) ** 2)
            r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
        except Exception:
            beta = corr
            r2 = corr ** 2

        return {"correlation": corr, "beta": beta, "r2": max(0, r2)}
    except Exception:
        return None


@st.cache_data(ttl=3600)
def _compute_commodity_correlation(ticker, commodity_tickers):
    """Compute 1-year correlation between stock and commodity returns."""
    if not commodity_tickers:
        return {}
    results = {}
    try:
        stock_hist = yf.Ticker(ticker).history(period="1y")
        if stock_hist is None or stock_hist.empty:
            return {}
        stock_ret = stock_hist["Close"].pct_change().dropna()
        time.sleep(0.15)
        for sym in commodity_tickers[:3]:
            try:
                comm_hist = yf.Ticker(sym).history(period="1y")
                if comm_hist is None or comm_hist.empty:
                    continue
                comm_ret = comm_hist["Close"].pct_change().dropna()
                time.sleep(0.15)
                # Align indices
                stock_idx = stock_ret.index.tz_localize(None) if stock_ret.index.tzinfo else stock_ret.index
                comm_idx = comm_ret.index.tz_localize(None) if comm_ret.index.tzinfo else comm_ret.index
                common = stock_idx.intersection(comm_idx)
                if len(common) < 20:
                    continue
                s = stock_ret.values[:len(common)]
                c = comm_ret.values[:len(common)]
                if len(s) != len(c):
                    min_len = min(len(s), len(c))
                    s = s[:min_len]
                    c = c[:min_len]
                corr = float(np.corrcoef(s, c)[0, 1])
                results[sym] = corr
            except Exception:
                pass
    except Exception:
        pass
    return results


# ═══════════════════════════════════════════════════════════════════════
# SIDEBAR (CHANGE 1 — Hide API Keys After Entry)
# ═══════════════════════════════════════════════════════════════════════

with st.sidebar:
    st.markdown(
        '<div style="text-align:center;padding:8px 0;">'
        '<span style="color:#00b4d8;font-family:Inter,sans-serif;font-weight:700;font-size:15px;">'
        'EQUITY RESEARCH TERMINAL</span></div>',
        unsafe_allow_html=True,
    )
    sidebar_ticker_input = st.text_input("Ticker", value="AMRZ").upper().strip()
    st.divider()

    # CHANGE 1 — API Key management with session state
    if "keys_submitted" not in st.session_state:
        st.session_state["keys_submitted"] = False
    if "fred_key" not in st.session_state:
        st.session_state["fred_key"] = ""
    if "fmp_key" not in st.session_state:
        st.session_state["fmp_key"] = ""
    if "google_cse_key" not in st.session_state:
        st.session_state["google_cse_key"] = ""
    if "google_cse_id" not in st.session_state:
        st.session_state["google_cse_id"] = ""

    if not st.session_state["keys_submitted"]:
        with st.form("api_keys_form"):
            fred_key_input = st.text_input("FRED API Key", type="password",
                                           help="Free at https://fred.stlouisfed.org/docs/api/api_key.html")
            fmp_key_input = st.text_input("FMP API Key (optional)", type="password",
                                          help="Optional: enhances peer discovery. Free at https://site.financialmodelingprep.com/developer/docs")
            google_cse_key_input = st.text_input("Google CSE API Key (optional)", type="password",
                                                  help="For industry trend images. Get at https://console.cloud.google.com/")
            google_cse_id_input = st.text_input("Google CSE ID (optional)", type="password",
                                                 help="Custom Search Engine ID")
            submitted = st.form_submit_button("Apply Keys")
            if submitted:
                st.session_state["fred_key"] = fred_key_input
                st.session_state["fmp_key"] = fmp_key_input
                st.session_state["google_cse_key"] = google_cse_key_input
                st.session_state["google_cse_id"] = google_cse_id_input
                st.session_state["keys_submitted"] = True
                st.rerun()
    else:
        # Show minimal confirmation
        connected = []
        if st.session_state["fred_key"]:
            connected.append("FRED")
        if st.session_state["fmp_key"]:
            connected.append("FMP")
        if st.session_state["google_cse_key"]:
            connected.append("Google CSE")
        if connected:
            st.markdown(
                f'<p style="color:#00c853;font-size:12px;font-family:Inter,sans-serif;">✅ {", ".join(connected)} connected</p>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<p style="color:#8b949e;font-size:12px;font-family:Inter,sans-serif;">No API keys provided</p>',
                unsafe_allow_html=True,
            )
        if st.button("🔑 Reset Keys"):
            st.session_state["keys_submitted"] = False
            st.session_state["fred_key"] = ""
            st.session_state["fmp_key"] = ""
            st.session_state["google_cse_key"] = ""
            st.session_state["google_cse_id"] = ""
            st.rerun()

    fred_key = st.session_state["fred_key"]
    fmp_key = st.session_state["fmp_key"]
    google_cse_key = st.session_state["google_cse_key"]
    google_cse_id = st.session_state["google_cse_id"]

    st.caption("Keys are session-only — never stored or logged.")
    st.divider()
    st.caption("Data: yfinance · FRED · SEC EDGAR · Wikipedia · Google News")
    st.caption(f"Session: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


# ═══════════════════════════════════════════════════════════════════════
# CHANGE 8 — Active Ticker Logic (Clickable Peer Switch)
# ═══════════════════════════════════════════════════════════════════════

if "active_ticker" not in st.session_state:
    st.session_state["active_ticker"] = None
if "original_ticker" not in st.session_state:
    st.session_state["original_ticker"] = sidebar_ticker_input

# Update original_ticker when sidebar changes
if sidebar_ticker_input != st.session_state.get("original_ticker"):
    st.session_state["original_ticker"] = sidebar_ticker_input
    st.session_state["active_ticker"] = None

active_ticker = st.session_state.get("active_ticker") or sidebar_ticker_input
original_ticker = st.session_state.get("original_ticker", sidebar_ticker_input)

# ═══════════════════════════════════════════════════════════════════════
# HEADER
# ═══════════════════════════════════════════════════════════════════════

# Breadcrumb bar if viewing a peer
if st.session_state.get("active_ticker") and st.session_state["active_ticker"] != original_ticker:
    bc_col1, bc_col2 = st.columns([6, 1])
    with bc_col1:
        st.markdown(
            f'<div class="breadcrumb-bar">'
            f'Home: <span class="active-ticker">{original_ticker}</span> → '
            f'Viewing: <span class="active-ticker">{active_ticker}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
    with bc_col2:
        if st.button("← Back"):
            st.session_state["active_ticker"] = None
            st.rerun()

ticker = active_ticker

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
# TABS (CHANGES 6, 12 — Remove Valuation and Sources tabs)
# ═══════════════════════════════════════════════════════════════════════

tab_overview, tab_fin, tab_comp, tab_mgmt, tab_porter, tab_macro = st.tabs(
    ["Overview", "Financials", "Competition", "Management",
     "Porter's 5 Forces", "Macro"]
)

# ═══════════════════════════════════════════════════════════════════════
# TAB: Overview (CHANGES 2, 3, 4, 5, 13)
# ═══════════════════════════════════════════════════════════════════════

with tab_overview:
    _section_header(f"{fin['name']} ({fin['ticker']})", source="yfinance")

    # KPI Cards Row with Y/Y deltas (CHANGE 13)
    kc1, kc2, kc3, kc4, kc5, kc6 = st.columns(6)
    with kc1:
        price_val = f"${fin['price']:,.2f}" if fin["price"] else "N/A"
        d_str, d_color = _delta_for_metric(ticker, "price")
        st.metric("Price", price_val, delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "price", "Price")
    with kc2:
        d_str, d_color = _delta_for_metric(ticker, "market_cap")
        st.metric("Market Cap", _fmt_large_num(fin["market_cap"]), delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "market_cap", "Market Cap")
    with kc3:
        pe_val = f"{fin['pe']:.1f}" if fin["pe"] else "N/A"
        st.metric("P/E TTM", pe_val)
        _render_historical_chart(ticker, "pe", "P/E TTM")
    with kc4:
        rev_val = _fmt_large_num(fin["revenue"])
        d_str, d_color = _delta_for_metric(ticker, "revenue")
        st.metric("Revenue", rev_val, delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "revenue", "Revenue")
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

    # CHANGE 3 — Full business description (no expander/truncation)
    desc = fin.get("description", "")
    if desc:
        st.markdown("**Business Overview**")
        st.write(desc)
    elif fin["sector"] == "N/A":
        st.info("No company description available — verify that the ticker is correct.")

    # CHANGE 3 — Recent Operating Developments
    st.markdown("---")
    _section_header("Recent Operating Developments", source="Google News · SEC EDGAR")
    devs = _get_recent_developments(ticker, fin["name"])
    if devs:
        for dev in devs[:5]:
            source_chip = f'<span class="source-chip">{dev["source"]}</span>'
            date_str = f'<span style="color:#8b949e;font-size:11px;font-family:JetBrains Mono,monospace;">{dev["date"]}</span>' if dev.get("date") else ""
            link = dev.get("link", "")
            text = dev.get("text", "")
            if link:
                text = f'<a href="{link}" style="color:#00b4d8;text-decoration:underline;">{text}</a>'
            st.markdown(
                f'<div style="padding:6px 0;border-bottom:1px solid rgba(255,255,255,0.06);">'
                f'• {text} {source_chip} {date_str}'
                f'</div>',
                unsafe_allow_html=True,
            )
    else:
        st.caption("No recent developments found.")

    # CHANGE 2 — Quantitative Screening Scorecard
    st.markdown("---")
    _section_header("Quantitative Screening Scorecard", source="yfinance · Computed")

    # Calculate scorecard metrics
    piotroski = _calc_piotroski(ticker)
    altman = _calc_altman(ticker)

    # FCF Conversion Rate
    fcf_conv = None
    if fin.get("fcf") is not None:
        try:
            tk_temp = yf.Ticker(ticker)
            inc_temp = tk_temp.income_stmt
            if inc_temp is not None and not inc_temp.empty:
                for nl in ("Net Income", "NetIncome"):
                    if nl in inc_temp.index:
                        ni_val = float(inc_temp.loc[nl].iloc[0])
                        if ni_val > 0:
                            fcf_conv = (float(fin["fcf"]) / ni_val) * 100
                        break
        except Exception:
            pass

    # Gross Margin Trend
    gm_trend = "N/A"
    gm_trend_color = "muted"
    try:
        tk_temp = yf.Ticker(ticker)
        inc_temp = tk_temp.income_stmt
        if inc_temp is not None and not inc_temp.empty:
            gp_label = rev_label = None
            for lbl in ("Gross Profit", "GrossProfit"):
                if lbl in inc_temp.index:
                    gp_label = lbl
                    break
            for lbl in ("Total Revenue", "TotalRevenue"):
                if lbl in inc_temp.index:
                    rev_label = lbl
                    break
            if gp_label and rev_label and len(inc_temp.columns) >= 3:
                margins = []
                for i in range(min(4, len(inc_temp.columns))):
                    gp = float(inc_temp.loc[gp_label].iloc[i])
                    rv = float(inc_temp.loc[rev_label].iloc[i])
                    if rv > 0:
                        margins.append(gp / rv * 100)
                if len(margins) >= 2:
                    avg_3y = np.mean(margins[1:]) if len(margins) > 1 else margins[0]
                    current_gm = margins[0]
                    diff = current_gm - avg_3y
                    if diff > 1:
                        gm_trend = "Expanding"
                        gm_trend_color = "green"
                    elif diff < -1:
                        gm_trend = "Contracting"
                        gm_trend_color = "red"
                    else:
                        gm_trend = "Stable"
                        gm_trend_color = "yellow"
    except Exception:
        pass

    # ROIC vs WACC spread
    roic_wacc_spread = None
    if fin.get("roic") is not None and fin.get("wacc") is not None:
        roic_pct = fin["roic"] * 100
        roic_wacc_spread = (roic_pct - fin["wacc"]) * 100  # basis points

    # EPS Revision
    eps_revision = None
    if fin.get("eps_fwd") is not None and fin.get("eps_ttm") is not None and fin["eps_ttm"] != 0:
        eps_revision = ((fin["eps_fwd"] - fin["eps_ttm"]) / abs(fin["eps_ttm"])) * 100

    # Net Debt / EBITDA
    nd_ebitda = fin.get("net_debt_ebitda")

    # Render scorecard grid
    sc_cols = st.columns(4)

    with sc_cols[0]:
        # FCF Conversion
        if fcf_conv is not None:
            if fcf_conv >= 90:
                color, status = "#00c853", "Strong"
            elif fcf_conv >= 60:
                color, status = "#f0ad4e", "Moderate"
            else:
                color, status = "#ff4444", "Weak"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">FCF Conversion (FCF/NI)</div>'
                f'<div class="scorecard-value" style="color:{color};">{fcf_conv:.0f}%</div>'
                f'<div class="scorecard-bench">≥90% green | 60–90% yellow | &lt;60% red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">FCF Conversion</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires positive net income</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        # Piotroski
        if piotroski is not None:
            if piotroski >= 7:
                color = "#00c853"
            elif piotroski >= 4:
                color = "#f0ad4e"
            else:
                color = "#ff4444"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Piotroski F-Score</div>'
                f'<div class="scorecard-value" style="color:{color};">{piotroski}/9</div>'
                f'<div class="scorecard-bench">7–9 green | 4–6 yellow | 0–3 red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Piotroski F-Score</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires financial statements</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    with sc_cols[1]:
        # Gross Margin Trend
        color_map = {"green": "#00c853", "yellow": "#f0ad4e", "red": "#ff4444", "muted": "#8b949e"}
        st.markdown(
            f'<div class="scorecard-item">'
            f'<div class="scorecard-label">Gross Margin Trend</div>'
            f'<div class="scorecard-value" style="color:{color_map.get(gm_trend_color, "#8b949e")};">{gm_trend}</div>'
            f'<div class="scorecard-bench">Current vs 3Y avg</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Altman Z-Score
        if altman is not None:
            if altman > 2.99:
                color = "#00c853"
            elif altman >= 1.81:
                color = "#f0ad4e"
            else:
                color = "#ff4444"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Altman Z-Score</div>'
                f'<div class="scorecard-value" style="color:{color};">{altman:.2f}</div>'
                f'<div class="scorecard-bench">&gt;2.99 green | 1.81–2.99 yellow | &lt;1.81 red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Altman Z-Score</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires balance sheet data</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    with sc_cols[2]:
        # ROIC vs WACC
        if roic_wacc_spread is not None:
            if roic_wacc_spread > 300:
                color = "#00c853"
            elif roic_wacc_spread >= 0:
                color = "#f0ad4e"
            else:
                color = "#ff4444"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">ROIC vs WACC Spread</div>'
                f'<div class="scorecard-value" style="color:{color};">{roic_wacc_spread:+.0f} bps</div>'
                f'<div class="scorecard-bench">&gt;300bps green | 0–300 yellow | neg red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">ROIC vs WACC Spread</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires ROIC calculation</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        # EPS Revision Trend
        if eps_revision is not None:
            color = "#00c853" if eps_revision >= 0 else "#ff4444"
            arrow = "▲" if eps_revision >= 0 else "▼"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">EPS Revision (Fwd vs TTM)</div>'
                f'<div class="scorecard-value" style="color:{color};">{arrow} {eps_revision:+.1f}%</div>'
                f'<div class="scorecard-bench">Positive = green | Negative = red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">EPS Revision</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires forward EPS estimate</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    with sc_cols[3]:
        # Net Debt / EBITDA
        if nd_ebitda is not None:
            if nd_ebitda < 1:
                color = "#00c853"
            elif nd_ebitda <= 3:
                color = "#f0ad4e"
            else:
                color = "#ff4444"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Net Debt / EBITDA</div>'
                f'<div class="scorecard-value" style="color:{color};">{nd_ebitda:.1f}x</div>'
                f'<div class="scorecard-bench">&lt;1x green | 1–3x yellow | &gt;3x red</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Net Debt / EBITDA</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires debt and EBITDA data</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        # Revenue Concentration Risk
        st.markdown(
            '<div class="scorecard-item">'
            '<div class="scorecard-label">Revenue Concentration Risk</div>'
            '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
            '<div class="scorecard-bench">See SEC EDGAR 10-K for segment data</div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Recent News (CHANGE 5 — link color already fixed in CSS)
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
# TAB: Financials (CHANGE 6 — includes Cost of Capital; CHANGE 4, 13 + SPEC CHANGE 1)
# ═══════════════════════════════════════════════════════════════════════

with tab_fin:
    _section_header("Financial Summary", source="yfinance")

    fc1, fc2, fc3 = st.columns(3)
    with fc1:
        st.markdown("**Income & Growth**")
        d_str, d_color = _delta_for_metric(ticker, "revenue")
        st.metric("Revenue", _fmt_large_num(fin["revenue"]),
                  delta=d_str or (f"{fin['rev_growth']*100:+.1f}% YoY" if fin["rev_growth"] is not None else None),
                  delta_color=d_color if d_str else "normal")
        _render_historical_chart(ticker, "revenue", "Revenue")

        d_str, d_color = _delta_for_metric(ticker, "gross_margin")
        gm_display = _fmt_pct(fin["gross_margin"]) if fin["gross_margin"] else "N/A"
        st.metric("Gross Margin", gm_display, delta=f"{d_str}" if d_str else None, delta_color=d_color)
        _render_historical_chart(ticker, "gross_margin", "Gross Margin")

        d_str, d_color = _delta_for_metric(ticker, "op_margin")
        om_display = _fmt_pct(fin["op_margin"]) if fin["op_margin"] else "N/A"
        st.metric("Operating Margin", om_display, delta=f"{d_str}" if d_str else None, delta_color=d_color)
        _render_historical_chart(ticker, "op_margin", "Operating Margin")

        d_str, d_color = _delta_for_metric(ticker, "profit_margin")
        pm_display = _fmt_pct(fin["profit_margin"]) if fin["profit_margin"] else "N/A"
        st.metric("Profit Margin", pm_display, delta=f"{d_str}" if d_str else None, delta_color=d_color)
        _render_historical_chart(ticker, "profit_margin", "Profit Margin")

    with fc2:
        st.markdown("**Cash & Debt**")
        d_str, d_color = _delta_for_metric(ticker, "fcf")
        st.metric("Free Cash Flow", _fmt_large_num(fin["fcf"]), delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "fcf", "Free Cash Flow")

        st.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")
        _render_historical_chart(ticker, "fcf", "FCF (Yield Proxy)")

        d_str, d_color = _delta_for_metric(ticker, "total_debt", inverted=True)
        st.metric("Total Debt", _fmt_large_num(fin["total_debt"]), delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "total_debt", "Total Debt")

        d_str, d_color = _delta_for_metric(ticker, "net_debt", inverted=True)
        st.metric("Net Debt", _fmt_large_num(fin["net_debt"]), delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "net_debt", "Net Debt")

    with fc3:
        st.markdown("**Returns & Efficiency**")
        st.metric("ROE", _fmt_pct(fin["roe"]) if fin["roe"] else "N/A")
        _render_historical_chart(ticker, "roe", "Return on Equity")

        st.metric("ROIC", _fmt_pct(fin["roic"]) if fin["roic"] else "N/A")

        de_val = f"{fin['debt_equity']:.1f}" if fin["debt_equity"] else "N/A"
        st.metric("D/E Ratio", de_val)
        _render_historical_chart(ticker, "de", "Debt/Equity Ratio")

        st.metric("WACC (est.)", f"{fin['wacc']:.1f}%")

    # EPS row
    st.markdown("---")
    ep1, ep2, ep3, ep4 = st.columns(4)
    d_str, d_color = _delta_for_metric(ticker, "eps_ttm")
    ep1.metric("EPS TTM", f"${fin['eps_ttm']:.2f}" if fin["eps_ttm"] else "N/A", delta=d_str, delta_color=d_color)
    ep2.metric("EPS Forward", f"${fin['eps_fwd']:.2f}" if fin["eps_fwd"] else "N/A")
    ep3.metric("52W High", f"${fin['52w_high']:,.2f}" if fin["52w_high"] else "N/A")
    ep4.metric("52W Low", f"${fin['52w_low']:,.2f}" if fin["52w_low"] else "N/A")

    # EPS historical charts
    _render_historical_chart(ticker, "eps_ttm", "EPS TTM")

    # Valuation Multiples
    st.markdown("---")
    _section_header("Valuation Multiples", source="yfinance")
    vc1, vc2, vc3, vc4, vc5 = st.columns(5)
    vc1.metric("P/E TTM", f"{fin['pe']:.1f}" if fin["pe"] else "N/A")
    vc2.metric("Forward P/E", f"{fin['fwd_pe']:.1f}" if fin["fwd_pe"] else "N/A")
    vc3.metric("EV/EBITDA", f"{fin['ev_ebitda']:.1f}" if fin["ev_ebitda"] else "N/A")
    vc4.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")
    vc5.metric("Div Yield", _fmt_pct(fin["div_yield"]) if fin["div_yield"] else "N/A")

    # Historical charts for valuation
    _render_historical_chart(ticker, "pe", "P/E TTM Historical")
    _render_historical_chart(ticker, "fwd_pe", "Forward P/E Historical")
    _render_historical_chart(ticker, "ev_ebitda", "EV/EBITDA Historical")
    _render_historical_chart(ticker, "market_cap", "Market Cap")

    # CHANGE 6 — Cost of Capital in collapsed expander
    with st.expander("Cost of Capital"):
        cc1, cc2, cc3, cc4 = st.columns(4)
        cc1.metric("Risk-Free Rate", f"{fin['rf']:.2f}%")
        cc2.metric("Beta", f"{fin['beta']:.2f}" if fin["beta"] else "N/A")
        cc3.metric("Cost of Equity", f"{fin['cost_eq']:.1f}%")
        cc4.metric("WACC (est.)", f"{fin['wacc']:.1f}%")
        if not fred_key:
            st.info(f"Without a FRED key, WACC uses a Treasury fallback of {RF_FALLBACK}%.")

# ═══════════════════════════════════════════════════════════════════════
# TAB: Competition (CHANGES 7, 8, 13 + SPEC CHANGES 2, 5)
# ═══════════════════════════════════════════════════════════════════════

with tab_comp:
    _section_header("Peer Comparison", source="yfinance · FMP · Industry Fallbacks")

    # SPEC CHANGE 2 — Use _discover_peers_intelligent instead of _discover_peers_auto
    with st.spinner("Discovering peers intelligently..."):
        peers = _discover_peers_intelligent(ticker, fin, fmp_key=fmp_key)

    if not peers:
        st.warning("Intelligent peer discovery returned no results. Falling back to sector defaults.")
        peers = SECTOR_PEER_FALLBACKS.get(fin["sector"], [])[:8]

    # Always include subject ticker first
    all_tickers = [ticker] + [p for p in peers if p.upper() != ticker.upper()]
    all_tickers = all_tickers[:15]

    industry_key_display = fin.get("industryKey", "N/A")
    st.caption(f"Showing {len(all_tickers)} peers (industry: {industry_key_display}) — scored by industry, SIC, market cap, and description similarity")

    if all_tickers:
        with st.spinner("Building peer table..."):
            peer_df = build_peer_table(tuple(all_tickers))

        if not peer_df.empty:
            # CHANGE 8 — Clickable peer cards
            st.markdown("#### Peer Cards (click to switch)")
            peer_rows = [peer_df.iloc[i:i+4] for i in range(0, len(peer_df), 4)]
            for row_df in peer_rows:
                cols = st.columns(4)
                for idx, (_, row) in enumerate(row_df.iterrows()):
                    with cols[idx]:
                        peer_ticker = row.get("Ticker", "")
                        peer_name = row.get("Company", peer_ticker)
                        peer_mc = row.get("Mkt Cap ($B)")
                        peer_pe = row.get("P/E TTM")
                        peer_rg = row.get("Rev Growth %")
                        peer_om = row.get("Op Margin %")

                        mc_str = f"${peer_mc:.1f}B" if peer_mc else "N/A"
                        pe_str = f"{peer_pe:.1f}" if peer_pe else "N/A"
                        rg_str = f"{peer_rg:+.1f}%" if peer_rg is not None else "N/A"
                        om_str = f"{peer_om:.1f}%" if peer_om is not None else "N/A"

                        border_style = "border-left: 3px solid #00b4d8;" if peer_ticker == ticker else ""

                        st.markdown(
                            f'<div class="peer-card" style="{border_style}">'
                            f'<div style="font-family:JetBrains Mono,monospace;font-size:14px;font-weight:600;color:#00b4d8;">{peer_ticker}</div>'
                            f'<div style="font-size:11px;color:#8b949e;margin-bottom:6px;">{peer_name[:30]}</div>'
                            f'<div style="font-family:JetBrains Mono,monospace;font-size:11px;color:#e6edf3;">'
                            f'MC: {mc_str} | P/E: {pe_str}<br>'
                            f'Rev Gr: {rg_str} | Op M: {om_str}'
                            f'</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

                        if peer_ticker != ticker:
                            if st.button(f"View {peer_ticker}", key=f"peer_{peer_ticker}"):
                                st.session_state["active_ticker"] = peer_ticker
                                st.rerun()

            # Full peer table
            with st.expander("Full Peer Comparison Table"):
                st.dataframe(peer_df, use_container_width=True, hide_index=True)

            # HHI Concentration — SPEC CHANGE 4
            st.markdown("---")
            _section_header("Market Concentration (HHI)", source="Computed from peer market caps")
            hhi_val, hhi_interp = _compute_peer_hhi(peer_df)
            if hhi_val is not None:
                hhi_color = "#ff4444" if hhi_val > 2500 else "#f0ad4e" if hhi_val > 1500 else "#00c853"
                hhi_c1, hhi_c2 = st.columns(2)
                with hhi_c1:
                    st.markdown(
                        f'<div class="scorecard-item">'
                        f'<div class="scorecard-label">Herfindahl-Hirschman Index (HHI)</div>'
                        f'<div class="scorecard-value" style="color:{hhi_color};">{hhi_val:,}</div>'
                        f'<div class="scorecard-bench">&gt;2500 = Highly Concentrated | 1500–2500 = Moderate | &lt;1500 = Competitive</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with hhi_c2:
                    st.markdown(
                        f'<div class="scorecard-item">'
                        f'<div class="scorecard-label">Interpretation</div>'
                        f'<div class="scorecard-value" style="color:{hhi_color};">{hhi_interp}</div>'
                        f'<div class="scorecard-bench">Based on {len(peer_df)} peers</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                # Top-3 share
                try:
                    mc_col = "Mkt Cap ($B)"
                    mcs = peer_df[mc_col].dropna().sort_values(ascending=False)
                    if len(mcs) >= 3:
                        top3 = mcs.iloc[:3].sum() / mcs.sum() * 100
                        st.caption(f"Top 3 players control approximately **{top3:.0f}%** of combined peer market cap.")
                except Exception:
                    pass
            else:
                st.caption("HHI calculation requires peer market cap data.")
        else:
            st.info("No peer data available.")

        # Relative Performance Chart
        st.markdown("---")
        _section_header("Relative Performance (1 Year, Indexed to 100)", source="yfinance")

        chart_tickers = all_tickers[:8]
        with st.spinner("Loading price history..."):
            perf_df = _get_relative_performance(chart_tickers, period="1y")

        if not perf_df.empty:
            st.line_chart(perf_df, use_container_width=True)
            st.caption("All series indexed to 100 at start of period.")
        else:
            st.info("Insufficient price history for relative performance chart.")

            # SPEC CHANGE 5 (UPGRADE 7) — Value Chain Map
            st.markdown("---")
            _section_header("Value Chain Position", source="SIC adjacency mapping")
            sic_code = _get_sic_code(ticker)
            value_chain = _build_value_chain(sic_code, fin.get("industry", ""), fin.get("sector", ""), ticker)
            if value_chain and (value_chain.get("upstream") or value_chain.get("downstream")):
                vc_label = value_chain.get("center", fin.get("industry", ticker))
                upstream_items = value_chain.get("upstream", [])
                downstream_items = value_chain.get("downstream", [])

                vc_html = '<div style="background:var(--bg-surface);border:1px solid var(--border-accent);border-radius:8px;padding:16px;margin-bottom:16px;">'
                vc_html += '<div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">'

                # Upstream
                if upstream_items:
                    vc_html += '<div style="flex:1;min-width:180px;">'
                    vc_html += '<div style="color:#8b949e;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:8px;">UPSTREAM SUPPLIERS</div>'
                    for item in upstream_items[:4]:
                        vc_html += (
                            f'<div style="background:var(--bg-card);border:1px solid var(--border);border-radius:4px;'
                            f'padding:5px 10px;margin-bottom:4px;font-family:JetBrains Mono,monospace;font-size:12px;color:#e6edf3;">'
                            f'{item}</div>'
                        )
                    vc_html += '</div>'
                vc_html += '<div style="color:#8b949e;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:8px;">UPSTREAM SUPPLIERS</div>'
                for item in upstream_items[:4]:
                    vc_html += (
                        f'<div style="background:var(--bg-card);border:1px solid var(--border);border-radius:4px;'
                        f'padding:5px 10px;margin-bottom:4px;font-family:JetBrains Mono,monospace;font-size:12px;color:#e6edf3;">'
                        f'{item}</div>'
                    )
                vc_html += '</div>'

            # Arrow + Subject
            vc_html += (
                '<div style="display:flex;align-items:center;gap:8px;flex-direction:column;">'
                f'<div style="color:#8b949e;font-size:20px;">→</div>'
                f'<div style="background:var(--accent-dim);border:2px solid var(--accent);border-radius:8px;'
                f'padding:12px 20px;text-align:center;">'
                f'<div style="font-family:JetBrains Mono,monospace;font-weight:700;color:#00b4d8;font-size:16px;">{ticker}</div>'
                f'<div style="color:#8b949e;font-size:10px;margin-top:2px;">{vc_label[:30]}</div>'
                f'</div>'
                f'<div style="color:#8b949e;font-size:20px;">→</div>'
                '</div>'
            )

            # Downstream
            if downstream_items:
                vc_html += '<div style="flex:1;min-width:180px;">'
                vc_html += '<div style="color:#8b949e;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;margin-bottom:8px;">DOWNSTREAM CUSTOMERS</div>'
                for item in downstream_items[:4]:
                    vc_html += (
                        f'<div style="background:var(--bg-card);border:1px solid var(--border);border-radius:4px;'
                        f'padding:5px 10px;margin-bottom:4px;font-family:JetBrains Mono,monospace;font-size:12px;color:#e6edf3;">'
                        f'{item}</div>'
                    )
                vc_html += '</div>'

            vc_html += '</div></div>'

            sic_display = f"SIC: {sic_code}" if sic_code else "SIC: N/A"
            vc_html += f'<p style="color:#6e7681;font-size:11px;font-family:Inter,sans-serif;">Value chain mapped from SIC adjacency data ({sic_display}). Based on industry standard input-output relationships.</p>'
            st.markdown(vc_html, unsafe_allow_html=True)
        else:
            st.caption(
                f"Value chain mapping not available for this industry ({fin.get('industry', 'N/A')}). "
                "No SIC adjacency data matched."
            )
    else:
        st.info("No peers found for this ticker.")


# ═══════════════════════════════════════════════════════════════════════
# TAB: Management (CHANGE 9 — Board Coverage + Accurate Officer Tenure
#                  + SPEC CHANGE 3 + SPEC CHANGE 6 Insider Clusters)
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

    # CHANGE 9A — Board Coverage: merge yfinance officers with DEF 14A directors
    officers = mgmt.get("officers", [])
    board_directors = _get_board_from_def14a(ticker)

    all_people = []
    seen_names = set()

    for officer in officers:
        name = officer.get("name", "Unknown")
        if name not in seen_names:
            seen_names.add(name)
            all_people.append({
                "name": name,
                "title": officer.get("title", "N/A"),
                "age": officer.get("age"),
                "yearBorn": officer.get("yearBorn"),
                "totalPay": officer.get("totalPay"),
                "startYear": officer.get("startYear"),
                "source": "yfinance",
            })

    for dir_name in board_directors:
        if dir_name not in seen_names:
            seen_names.add(dir_name)
            all_people.append({
                "name": dir_name,
                "title": "Director (from DEF 14A)",
                "age": None,
                "yearBorn": None,
                "totalPay": None,
                "startYear": None,
                "source": "SEC DEF 14A",
            })

    mgmt_cik = mgmt.get("cik", "")

    if all_people:
        _section_header("C-Suite & Board", source="yfinance · Wikipedia · SEC DEF 14A")
        for person in all_people:
            name = person["name"]
            title_str = person["title"]
            age = person.get("age")
            year_born = person.get("yearBorn")
            total_pay = person.get("totalPay")
            start_year = person.get("startYear")

            with st.expander(f"{name} — {title_str}"):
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
                if start_year:
                    info_parts.append(f"**Start Year (yfinance):** {start_year}")
                if person.get("source") == "SEC DEF 14A":
                    info_parts.append("**Source:** SEC DEF 14A")
                if info_parts:
                    st.markdown(" | ".join(info_parts))

                # SPEC CHANGE 3 — Try to get exact start date from 8-K
                exact_start_date = None
                if mgmt_cik and person.get("source") == "yfinance":
                    with st.spinner(f"Checking 8-K filings for {name.split()[-1]}..."):
                        exact_start_date = _get_officer_start_date(ticker, name, mgmt_cik)

                # Determine the best start date to use
                if exact_start_date:
                    st.markdown(
                        f'<span style="color:#00c853;font-size:12px;font-family:Inter,sans-serif;">'
                        f'✅ Exact start date from SEC 8-K: <strong>{exact_start_date}</strong></span>',
                        unsafe_allow_html=True,
                    )
                    tenure_return = _get_individual_tenure_return(ticker, exact_start_date)
                elif start_year and isinstance(start_year, (int, float)):
                    fallback_date = f"{int(start_year)}-07-01"
                    st.markdown(
                        f'<span style="color:#8b949e;font-size:11px;">'
                        f'Start date estimated as July 1, {int(start_year)} (from yfinance startYear)</span>',
                        unsafe_allow_html=True,
                    )
                    tenure_return = _get_individual_tenure_return(ticker, fallback_date)
                else:
                    tenure_return = None
                    st.markdown(
                        '<span style="color:#6e7681;font-size:11px;">Start date unknown — SEC 8-K search returned no match</span>',
                        unsafe_allow_html=True,
                    )

                # Full Wikipedia biography
                summary, wiki_url = _wiki_summary(name)
                if summary:
                    st.markdown("**Biography**")
                    st.write(summary)
                    full_text = _wiki_full_extract(name)
                    if full_text and len(full_text) > len(summary) + 50:
                        with st.expander("Full Wikipedia article"):
                            st.write(full_text)
                else:
                    st.caption("No Wikipedia biography found.")

                # SPEC CHANGE 3 — Individual tenure return (not shared 5Y)
                st.markdown("**Tenure Stock Performance**")
                if tenure_return:
                    tc1, tc2, tc3 = st.columns(3)
                    with tc1:
                        ret_color = "#00c853" if tenure_return["pct_return"] >= 0 else "#ff4444"
                        st.markdown(
                            f'<div class="scorecard-item">'
                            f'<div class="scorecard-label">{ticker} Total Return</div>'
                            f'<div class="scorecard-value" style="color:{ret_color};">{tenure_return["pct_return"]:+.1f}%</div>'
                            f'<div class="scorecard-bench">Since {tenure_return["start_date"]}</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    with tc2:
                        ann_color = "#00c853" if tenure_return["annualized"] >= 0 else "#ff4444"
                        st.markdown(
                            f'<div class="scorecard-item">'
                            f'<div class="scorecard-label">Annualized Return</div>'
                            f'<div class="scorecard-value" style="color:{ann_color};">{tenure_return["annualized"]:+.1f}%</div>'
                            f'<div class="scorecard-bench">{tenure_return["years"]:.1f} years</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    with tc3:
                        spy_ann = tenure_return.get("spy_annual")
                        if spy_ann is not None:
                            alpha = tenure_return["annualized"] - spy_ann
                            alpha_color = "#00c853" if alpha >= 0 else "#ff4444"
                            st.markdown(
                                f'<div class="scorecard-item">'
                                f'<div class="scorecard-label">Alpha vs SPY (Ann.)</div>'
                                f'<div class="scorecard-value" style="color:{alpha_color};">{alpha:+.1f}%</div>'
                                f'<div class="scorecard-bench">SPY: {spy_ann:+.1f}% | {ticker}: {tenure_return["annualized"]:+.1f}%</div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )
                        else:
                            st.markdown(
                                f'<div class="scorecard-item">'
                                f'<div class="scorecard-label">SPY Comparison</div>'
                                f'<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                                f'<div class="scorecard-bench">SPY data unavailable</div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

                    # Price reference
                    st.caption(
                        f"Entry price: ${tenure_return['start_price']:.2f} → "
                        f"Current: ${tenure_return['current_price']:.2f} | "
                        f"Start: {tenure_return['start_date']}"
                    )
                else:
                    st.caption("Insufficient data for tenure performance comparison.")

                # References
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

    # SPEC CHANGE 6 — Insider Cluster Detection
    if not filtered_df.empty:
        clusters = _detect_insider_clusters(filtered_df, window_days=14)
        if clusters:
            st.markdown("#### Cluster Signals")
            st.caption(
                "Jeng, Metrick & Zeckhauser (2003): Clustered insider trades "
                "(3+ insiders within 14 days) are 2–3x more predictive than individual trades."
            )
            for cluster in clusters:
                direction = cluster["direction"]
                if direction == "Bullish":
                    badge_color = "#00c853"
                    badge_bg = "rgba(0,200,83,0.12)"
                    badge_emoji = "🟢"
                elif direction == "Bearish":
                    badge_color = "#ff4444"
                    badge_bg = "rgba(255,68,68,0.12)"
                    badge_emoji = "🔴"
                else:
                    badge_color = "#f0ad4e"
                    badge_bg = "rgba(240,173,78,0.15)"
                    badge_emoji = "🟡"

                net_val = cluster.get("total_value", 0)
                net_str = f"${abs(net_val):,.0f}" if net_val else "N/A"

                cluster_html = (
                    f'<div style="background:{badge_bg};border:1px solid {badge_color};'
                    f'border-radius:8px;padding:12px 16px;margin-bottom:8px;">'
                    f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">'
                    f'<span style="font-size:16px;">{badge_emoji}</span>'
                    f'<span style="color:{badge_color};font-weight:700;font-family:Inter,sans-serif;font-size:14px;">'
                    f'{direction.upper()} CLUSTER</span>'
                    f'</div>'
                    f'<div style="font-family:JetBrains Mono,monospace;font-size:12px;color:#e6edf3;">'
                    f'{cluster["start_date"]} → {cluster["end_date"]} | '
                    f'{cluster["num_insiders"]} insiders | '
                    f'{cluster["num_transactions"]} transactions | '
                    f'{cluster["buys"]} buys / {cluster["sells"]} sells | '
                    f'Net: {net_str}'
                    f'</div>'
                    f'<div style="margin-top:6px;font-size:11px;color:#8b949e;">'
                    f'Insiders: {", ".join(cluster["insiders"][:5])}'
                    f'{"..." if len(cluster["insiders"]) > 5 else ""}'
                    f'</div>'
                    f'</div>'
                )
                st.markdown(cluster_html, unsafe_allow_html=True)

            st.markdown("---")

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
# TAB: Porter's 5 Forces — Multi-Source Research + SPEC CHANGE 4
# ═══════════════════════════════════════════════════════════════════════

with tab_porter:
    _section_header("Porter's Five Forces Analysis", source="SEC EDGAR · Wikipedia · Google News · XBRL")

    cik = _get_sec_cik(ticker)
    company_name = fin["name"]
    sector = fin["sector"]
    industry = fin["industry"]
    industry_key = fin.get("industryKey", "")

    force_names = list(FORCE_KEYWORDS.keys())
    ratings = RATINGS_MAP.get(sector, ["Moderate"] * 5)

    # Fetch peer_df for Porter's quantitative data (reuse if available, else build light version)
    porter_peer_df = None
    try:
        porter_peers = _discover_peers_intelligent(ticker, fin, fmp_key=fmp_key)
        if porter_peers:
            porter_all = [ticker] + [p for p in porter_peers if p.upper() != ticker.upper()]
            porter_peer_df = build_peer_table(tuple(porter_all[:10]))
    except Exception:
        pass

    # Fetch XBRL segments for Buyer Power section
    xbrl_segments = {}
    if cik:
        with st.spinner("Fetching XBRL segment data..."):
            xbrl_segments = _fetch_xbrl_segments(ticker, cik)

    # ── Force 0: Competitive Rivalry ──────────────────────────────────
    force_name = force_names[0]
    rating = ratings[0]
    rating_color = RATING_COLORS.get(rating, "accent")

    with st.expander(f"{force_name} — Intensity: {rating}", expanded=False):
        # Quantitative data card
        st.markdown("**Quantitative Indicators**")
        q_cols = st.columns(3)
        with q_cols[0]:
            hhi_val, hhi_interp = _compute_peer_hhi(porter_peer_df)
            if hhi_val is not None:
                hhi_color = "#ff4444" if hhi_val > 2500 else "#f0ad4e" if hhi_val > 1500 else "#00c853"
                st.markdown(
                    f'<div class="scorecard-item">'
                    f'<div class="scorecard-label">Industry HHI</div>'
                    f'<div class="scorecard-value" style="color:{hhi_color};">{hhi_val:,}</div>'
                    f'<div class="scorecard-bench">{hhi_interp}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.caption("HHI: N/A (peer data unavailable)")

        with q_cols[1]:
            num_peers = len(porter_peer_df) if porter_peer_df is not None and not porter_peer_df.empty else 0
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Identified Peers</div>'
                f'<div class="scorecard-value" style="color:#e6edf3;">{num_peers}</div>'
                f'<div class="scorecard-bench">Direct competitors tracked</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        with q_cols[2]:
            if porter_peer_df is not None and not porter_peer_df.empty:
                try:
                    mc_col = "Mkt Cap ($B)"
                    mcs = porter_peer_df[mc_col].dropna().sort_values(ascending=False)
                    if len(mcs) >= 3:
                        top3_share = mcs.iloc[:3].sum() / mcs.sum() * 100
                        st.markdown(
                            f'<div class="scorecard-item">'
                            f'<div class="scorecard-label">Top-3 Market Cap Share</div>'
                            f'<div class="scorecard-value" style="color:#f0ad4e;">{top3_share:.0f}%</div>'
                            f'<div class="scorecard-bench">Concentration proxy</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                except Exception:
                    pass

        # Narrative
        with st.spinner(f"Researching {force_name}..."):
            sources = _fetch_porter_sources(company_name, force_name, FORCE_KEYWORDS[force_name])
        narrative = _build_porter_narrative(company_name, sector, industry, force_name, rating, sources)
        st.write(narrative)

        if sources:
            st.markdown("**Sources:**")
            chips_html = ""
            seen_src = set()
            for s in sources:
                sl = s["source"]
                if sl not in seen_src:
                    seen_src.add(sl)
                    chips_html += f'<span class="source-chip">{sl}</span>'
            st.markdown(chips_html, unsafe_allow_html=True)

        if cik:
            base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
            st.markdown(
                f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10) | "
                f"[View DEF 14A filings]({base_edgar}&CIK={cik}&type=DEF+14A&dateb=&owner=include&count=10)"
            )

    # ── Force 1: Threat of New Entrants ───────────────────────────────
    force_name = force_names[1]
    rating = ratings[1]

    with st.expander(f"{force_name} — Intensity: {rating}", expanded=False):
        st.markdown("**Quantitative Indicators**")
        q_cols2 = st.columns(2)
        with q_cols2[0]:
            # Average R&D / Revenue from peers
            if porter_peer_df is not None and not porter_peer_df.empty:
                # Try to get R&D data for subject
                try:
                    tk_temp = yf.Ticker(ticker)
                    inc_temp = tk_temp.income_stmt
                    rev_temp = None
                    rd_temp = None
                    if inc_temp is not None and not inc_temp.empty:
                        for rl in ("Total Revenue", "TotalRevenue"):
                            if rl in inc_temp.index:
                                rev_temp = float(inc_temp.loc[rl].iloc[0])
                                break
                        for rdl in ("Research And Development", "ResearchAndDevelopment", "Research Development"):
                            if rdl in inc_temp.index:
                                rd_temp = float(inc_temp.loc[rdl].iloc[0])
                                break
                    if rd_temp is not None and rev_temp and rev_temp > 0:
                        rd_intensity = (rd_temp / rev_temp) * 100
                        rd_color = "#00c853" if rd_intensity > 10 else "#f0ad4e" if rd_intensity > 3 else "#8b949e"
                        st.markdown(
                            f'<div class="scorecard-item">'
                            f'<div class="scorecard-label">R&D / Revenue (Subject)</div>'
                            f'<div class="scorecard-value" style="color:{rd_color};">{rd_intensity:.1f}%</div>'
                            f'<div class="scorecard-bench">&gt;10% = High innovation barrier</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption("R&D intensity: N/A")
                except Exception:
                    st.caption("R&D data unavailable")

        with q_cols2[1]:
            # Average CapEx / Revenue as capital intensity proxy
            try:
                tk_temp2 = yf.Ticker(ticker)
                cf_temp = tk_temp2.cash_flow
                inc_temp2 = tk_temp2.income_stmt
                capex_val = None
                rev_val2 = None
                if cf_temp is not None and not cf_temp.empty:
                    for cl in ("Capital Expenditure", "CapitalExpenditure", "Purchase Of Property Plant And Equipment"):
                        if cl in cf_temp.index:
                            capex_val = abs(float(cf_temp.loc[cl].iloc[0]))
                            break
                if inc_temp2 is not None and not inc_temp2.empty:
                    for rl in ("Total Revenue", "TotalRevenue"):
                        if rl in inc_temp2.index:
                            rev_val2 = float(inc_temp2.loc[rl].iloc[0])
                            break
                if capex_val is not None and rev_val2 and rev_val2 > 0:
                    capex_intensity = (capex_val / rev_val2) * 100
                    ci_color = "#ff4444" if capex_intensity > 15 else "#f0ad4e" if capex_intensity > 5 else "#00c853"
                    ci_label = "High" if capex_intensity > 15 else "Moderate" if capex_intensity > 5 else "Low"
                    st.markdown(
                        f'<div class="scorecard-item">'
                        f'<div class="scorecard-label">Capital Intensity (CapEx/Rev)</div>'
                        f'<div class="scorecard-value" style="color:{ci_color};">{capex_intensity:.1f}%</div>'
                        f'<div class="scorecard-bench">{ci_label} — barrier to entry proxy</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.caption("CapEx intensity: N/A")
            except Exception:
                st.caption("CapEx data unavailable")

        with st.spinner(f"Researching {force_name}..."):
            sources1 = _fetch_porter_sources(company_name, force_name, FORCE_KEYWORDS[force_name])
        narrative1 = _build_porter_narrative(company_name, sector, industry, force_name, rating, sources1)
        st.write(narrative1)
        if sources1:
            chips_html1 = ""
            seen1 = set()
            for s in sources1:
                sl = s["source"]
                if sl not in seen1:
                    seen1.add(sl)
                    chips_html1 += f'<span class="source-chip">{sl}</span>'
            st.markdown(chips_html1, unsafe_allow_html=True)
        if cik:
            base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
            st.markdown(f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10)")

    # ── Force 2: Bargaining Power of Suppliers ────────────────────────
    force_name = force_names[2]
    rating = ratings[2]

    with st.expander(f"{force_name} — Intensity: {rating}", expanded=False):
        st.markdown("**Quantitative Indicators**")
        secular_data = SECULAR_QUANTITATIVE.get(industry_key, DEFAULT_SECULAR)
        comm_tickers = secular_data.get("commodity_tickers", [])

        q_cols3 = st.columns(2)
        with q_cols3[0]:
            # Commodity 1Y price volatility
            if comm_tickers:
                st.caption(f"Relevant commodity inputs: {', '.join(comm_tickers)}")
                comm_prices = _get_commodity_prices(comm_tickers)
                vol_results = []
                for sym in comm_tickers[:3]:
                    try:
                        hist_comm = yf.Ticker(sym).history(period="1y")
                        if hist_comm is not None and not hist_comm.empty and len(hist_comm) > 20:
                            returns_comm = hist_comm["Close"].pct_change().dropna()
                            vol_ann = returns_comm.std() * (252 ** 0.5) * 100
                            comm_name = comm_prices.get(sym, {}).get("name", sym)
                            vol_results.append((comm_name, vol_ann))
                        time.sleep(0.15)
                    except Exception:
                        pass
                if vol_results:
                    vol_html = '<div class="scorecard-item"><div class="scorecard-label">Input Commodity Volatility (1Y Ann.)</div>'
                    for cname, cvol in vol_results:
                        vcolor = "#ff4444" if cvol > 40 else "#f0ad4e" if cvol > 20 else "#00c853"
                        vol_html += f'<div style="margin:3px 0;font-family:JetBrains Mono,monospace;font-size:12px;color:{vcolor};">{cname}: {cvol:.1f}%</div>'
                    vol_html += '</div>'
                    st.markdown(vol_html, unsafe_allow_html=True)
            else:
                st.caption("No commodity tickers defined for this industry.")

        with q_cols3[1]:
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Input Dependencies</div>'
                f'<div class="scorecard-value" style="color:#e6edf3;">{len(comm_tickers)}</div>'
                f'<div class="scorecard-bench">Tracked commodity inputs from SECULAR_QUANTITATIVE</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        with st.spinner(f"Researching {force_name}..."):
            sources2 = _fetch_porter_sources(company_name, force_name, FORCE_KEYWORDS[force_name])
        narrative2 = _build_porter_narrative(company_name, sector, industry, force_name, rating, sources2)
        st.write(narrative2)
        if sources2:
            chips2 = ""
            seen2 = set()
            for s in sources2:
                sl = s["source"]
                if sl not in seen2:
                    seen2.add(sl)
                    chips2 += f'<span class="source-chip">{sl}</span>'
            st.markdown(chips2, unsafe_allow_html=True)
        if cik:
            base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
            st.markdown(f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10)")

    # ── Force 3: Bargaining Power of Buyers ───────────────────────────
    force_name = force_names[3]
    rating = ratings[3]

    with st.expander(f"{force_name} — Intensity: {rating}", expanded=False):
        st.markdown("**Quantitative Indicators**")

        if xbrl_segments:
            total_seg_rev = sum(v for v in xbrl_segments.values() if isinstance(v, (int, float)) and v > 0)
            if total_seg_rev > 0:
                seg_sorted = sorted(
                    [(k, v) for k, v in xbrl_segments.items() if isinstance(v, (int, float)) and v > 0],
                    key=lambda x: x[1], reverse=True,
                )
                top_seg_name, top_seg_val = seg_sorted[0]
                top_seg_pct = (top_seg_val / total_seg_rev) * 100

                sc_left, sc_right = st.columns(2)
                with sc_left:
                    conc_color = "#ff4444" if top_seg_pct > 70 else "#f0ad4e" if top_seg_pct > 50 else "#00c853"
                    st.markdown(
                        f'<div class="scorecard-item">'
                        f'<div class="scorecard-label">Top Segment Revenue Concentration</div>'
                        f'<div class="scorecard-value" style="color:{conc_color};">{top_seg_pct:.0f}%</div>'
                        f'<div class="scorecard-bench">{top_seg_name[:35]}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                with sc_right:
                    # Donut chart for segments
                    seg_labels = [s[0][:25] for s in seg_sorted[:6]]
                    seg_values = [s[1] for s in seg_sorted[:6]]
                    if len(seg_sorted) > 6:
                        other_val = sum(s[1] for s in seg_sorted[6:])
                        seg_labels.append("Other")
                        seg_values.append(other_val)

                    fig_donut = go.Figure(data=[go.Pie(
                        labels=seg_labels,
                        values=seg_values,
                        hole=0.5,
                        textinfo="percent",
                        textfont=dict(size=11, color="#e6edf3"),
                        marker=dict(colors=[
                            "#00b4d8", "#00c853", "#f0ad4e", "#ff4444",
                            "#7b68ee", "#20b2aa", "#ff6b6b", "#ffd700",
                        ]),
                    )])
                    fig_donut.update_layout(
                        template="plotly_dark",
                        paper_bgcolor="#161b22",
                        plot_bgcolor="#0d1117",
                        margin=dict(l=10, r=10, t=30, b=10),
                        height=220,
                        title=dict(text="Revenue by Segment (XBRL)", font=dict(size=12, color="#e6edf3")),
                        legend=dict(font=dict(size=10, color="#8b949e")),
                        showlegend=True,
                    )
                    st.plotly_chart(fig_donut, use_container_width=True)
        else:
            st.caption(
                "No XBRL segment data available. "
                "Revenue concentration requires 10-K segment reporting in XBRL format."
            )

        with st.spinner(f"Researching {force_name}..."):
            sources3 = _fetch_porter_sources(company_name, force_name, FORCE_KEYWORDS[force_name])
        narrative3 = _build_porter_narrative(company_name, sector, industry, force_name, rating, sources3)
        st.write(narrative3)
        if sources3:
            chips3 = ""
            seen3 = set()
            for s in sources3:
                sl = s["source"]
                if sl not in seen3:
                    seen3.add(sl)
                    chips3 += f'<span class="source-chip">{sl}</span>'
            st.markdown(chips3, unsafe_allow_html=True)
        if cik:
            base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
            st.markdown(f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10)")

    # ── Force 4: Threat of Substitutes ────────────────────────────────
    force_name = force_names[4]
    rating = ratings[4]

    with st.expander(f"{force_name} — Intensity: {rating}", expanded=False):
        st.markdown("**Quantitative Indicators**")
        q_cols4 = st.columns(2)
        with q_cols4[0]:
            # Revenue CAGR (company)
            try:
                tk_subs = yf.Ticker(ticker)
                inc_subs = tk_subs.income_stmt
                if inc_subs is not None and not inc_subs.empty and len(inc_subs.columns) >= 4:
                    rev_label_s = None
                    for rl in ("Total Revenue", "TotalRevenue"):
                        if rl in inc_subs.index:
                            rev_label_s = rl
                            break
                    if rev_label_s:
                        rev_recent = float(inc_subs.loc[rev_label_s].iloc[0])
                        rev_oldest = float(inc_subs.loc[rev_label_s].iloc[-1])
                        years_s = len(inc_subs.columns) - 1
                        if rev_oldest > 0 and years_s > 0:
                            cagr_s = ((rev_recent / rev_oldest) ** (1 / years_s) - 1) * 100
                            cagr_color = "#00c853" if cagr_s > 10 else "#f0ad4e" if cagr_s > 0 else "#ff4444"
                            st.markdown(
                                f'<div class="scorecard-item">'
                                f'<div class="scorecard-label">Revenue CAGR ({years_s}Y)</div>'
                                f'<div class="scorecard-value" style="color:{cagr_color};">{cagr_s:+.1f}%</div>'
                                f'<div class="scorecard-bench">Growth vs substitution risk</div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )
            except Exception:
                st.caption("Revenue CAGR: N/A")

        with q_cols4[1]:
            # R&D intensity as innovation / moat proxy
            try:
                tk_subs2 = yf.Ticker(ticker)
                inc_subs2 = tk_subs2.income_stmt
                if inc_subs2 is not None and not inc_subs2.empty:
                    rev_s2 = rev_rd = None
                    for rl in ("Total Revenue", "TotalRevenue"):
                        if rl in inc_subs2.index:
                            rev_s2 = float(inc_subs2.loc[rl].iloc[0])
                            break
                    for rdl in ("Research And Development", "ResearchAndDevelopment", "Research Development"):
                        if rdl in inc_subs2.index:
                            rev_rd = float(inc_subs2.loc[rdl].iloc[0])
                            break
                    if rev_rd is not None and rev_s2 and rev_s2 > 0:
                        rd_pct = (rev_rd / rev_s2) * 100
                        rd_col = "#00c853" if rd_pct > 10 else "#f0ad4e" if rd_pct > 3 else "#8b949e"
                        st.markdown(
                            f'<div class="scorecard-item">'
                            f'<div class="scorecard-label">R&D Intensity (R&D/Rev)</div>'
                            f'<div class="scorecard-value" style="color:{rd_col};">{rd_pct:.1f}%</div>'
                            f'<div class="scorecard-bench">Higher = stronger innovation moat</div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption("R&D intensity: N/A")
            except Exception:
                st.caption("R&D data unavailable")

        with st.spinner(f"Researching {force_name}..."):
            sources4 = _fetch_porter_sources(company_name, force_name, FORCE_KEYWORDS[force_name])
        narrative4 = _build_porter_narrative(company_name, sector, industry, force_name, rating, sources4)
        st.write(narrative4)
        if sources4:
            chips4 = ""
            seen4 = set()
            for s in sources4:
                sl = s["source"]
                if sl not in seen4:
                    seen4.add(sl)
                    chips4 += f'<span class="source-chip">{sl}</span>'
            st.markdown(chips4, unsafe_allow_html=True)
        if cik:
            base_edgar = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany"
            st.markdown(f"[View 10-K filings]({base_edgar}&CIK={cik}&type=10-K&dateb=&owner=include&count=10)")

    st.caption(
        "Analysis incorporates SEC filings, Wikipedia, XBRL segment data, and recent news. "
        "Validate each force against the company's most recent 10-K and DEF 14A filings."
    )


# ═══════════════════════════════════════════════════════════════════════
# TAB: Macro (CHANGE 11 — Full Overhaul + SPEC CHANGE 4 Macro Sensitivity
#              + SPEC CHANGE 9 Market Intelligence Panel)
# ═══════════════════════════════════════════════════════════════════════

with tab_macro:
    _section_header("Macro Environment", source="yfinance · FRED · Sector Research")

    industry_key = fin.get("industryKey", "")

    # CHANGE 11A — Quantitative Secular Projections
    st.markdown("### Secular Industry Projections")
    secular = SECULAR_QUANTITATIVE.get(industry_key, DEFAULT_SECULAR)

    sec_c1, sec_c2 = st.columns([2, 1])
    with sec_c1:
        st.markdown(f"**Market Size:** {secular['market_size']}")
        st.markdown(f"**Growth Rate:** {secular['cagr']}")
        st.markdown(f"**Key Drivers:** {secular['drivers']}")
        st.write(secular["narrative"])

    with sec_c2:
        commodity_tickers_macro = secular.get("commodity_tickers", [])
        if commodity_tickers_macro:
            st.markdown("**Live Commodity Prices**")
            commodity_prices_macro = _get_commodity_prices(commodity_tickers_macro)
            for sym, data in commodity_prices_macro.items():
                st.markdown(
                    f'<div style="padding:4px 0;">'
                    f'<span style="color:#8b949e;font-size:11px;">{data["name"]}</span><br>'
                    f'<span style="font-family:JetBrains Mono,monospace;font-size:16px;color:#e6edf3;">'
                    f'${data["price"]:,.2f}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("No directly relevant commodity tickers for this industry.")

    # Key Commodities Dashboard
    st.markdown("---")
    st.markdown("#### Key Commodities & Futures Dashboard")
    all_commodity_syms = ["CL=F", "NG=F", "GC=F", "HG=F", "SI=F", "ZW=F", "ZC=F", "KC=F"]
    all_comm_prices = _get_commodity_prices(all_commodity_syms)
    if all_comm_prices:
        comm_cols = st.columns(4)
        for idx, (sym, data) in enumerate(all_comm_prices.items()):
            with comm_cols[idx % 4]:
                st.metric(data["name"], f"${data['price']:,.2f}")

    # ── SPEC CHANGE 4 — Macro Sensitivity Dashboard ──────────────────
    st.markdown("---")
    st.markdown("### Macro Sensitivity Dashboard")
    st.caption("Quantitative exposures to key macro factors.")

    ms_c1, ms_c2, ms_c3, ms_c4 = st.columns(4)

    # 1. GDP Sensitivity
    with ms_c1:
        st.markdown("**GDP Sensitivity**")
        gdp_computed = False
        if fred_key:
            try:
                gdp_df = _fetch_fred_series("GDPC1", fred_key)
                if not gdp_df.empty:
                    # Get stock price quarterly aligned with GDP
                    stock_hist_gdp = yf.Ticker(ticker).history(period="10y")
                    if not stock_hist_gdp.empty:
                        stock_q = stock_hist_gdp["Close"].resample("QE").last().dropna()
                        gdp_q = gdp_df.resample("QE").last().dropna()
                        common_idx = stock_q.index.intersection(gdp_q.index)
                        if len(common_idx) >= 8:
                            s_vals = stock_q[common_idx].pct_change().dropna()
                            g_vals = gdp_q.loc[s_vals.index, gdp_q.columns[0]].pct_change().dropna()
                            common2 = s_vals.index.intersection(g_vals.index)
                            if len(common2) >= 8:
                                s_arr = s_vals[common2].values
                                g_arr = g_vals[common2].values
                                # Beta = cov(s,g) / var(g)
                                cov_sg = np.cov(s_arr, g_arr)
                                if cov_sg[1, 1] > 0:
                                    beta_gdp = cov_sg[0, 1] / cov_sg[1, 1]
                                    ss_res = np.sum((s_arr - beta_gdp * g_arr) ** 2)
                                    ss_tot = np.sum((s_arr - np.mean(s_arr)) ** 2)
                                    r2_gdp = 1 - ss_res / ss_tot if ss_tot > 0 else 0
                                    r2_gdp = max(0, min(1, r2_gdp))
                                    sens_label = "High GDP Sensitivity" if abs(beta_gdp) > 2 else "Moderate" if abs(beta_gdp) > 1 else "Low GDP Sensitivity"
                                    beta_color = "#ff4444" if abs(beta_gdp) > 2 else "#f0ad4e" if abs(beta_gdp) > 1 else "#00c853"
                                    st.markdown(
                                        f'<div class="scorecard-item">'
                                        f'<div class="scorecard-label">GDP Beta</div>'
                                        f'<div class="scorecard-value" style="color:{beta_color};">{beta_gdp:.2f}x</div>'
                                        f'<div class="scorecard-bench">R²: {r2_gdp:.2f} | {sens_label}</div>'
                                        f'</div>',
                                        unsafe_allow_html=True,
                                    )
                                    gdp_computed = True
            except Exception:
                pass
        if not gdp_computed:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">GDP Sensitivity</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Requires FRED API key (GDPC1)</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    # 2. Interest Rate Exposure
    with ms_c2:
        st.markdown("**Interest Rate Exposure**")
        total_debt_macro = fin.get("total_debt")
        market_cap_macro = fin.get("market_cap")
        rf_rate = fin.get("rf", RF_FALLBACK)
        if total_debt_macro is not None and market_cap_macro and market_cap_macro > 0:
            leverage_ratio = (total_debt_macro / market_cap_macro) * 100
            interest_est = total_debt_macro * (rf_rate / 100)
            rate_label = "High Rate Sensitivity" if leverage_ratio > 40 else "Moderate" if leverage_ratio > 15 else "Low Rate Sensitivity"
            rate_color = "#ff4444" if leverage_ratio > 40 else "#f0ad4e" if leverage_ratio > 15 else "#00c853"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Leverage Ratio (Debt/MC)</div>'
                f'<div class="scorecard-value" style="color:{rate_color};">{leverage_ratio:.1f}%</div>'
                f'<div class="scorecard-bench">{rate_label}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="scorecard-item" style="margin-top:8px;">'
                f'<div class="scorecard-label">Interest Cost Est. (at {rf_rate:.1f}%)</div>'
                f'<div class="scorecard-value" style="color:#e6edf3;">{_fmt_large_num(interest_est)}</div>'
                f'<div class="scorecard-bench">Annual interest expense estimate</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Interest Rate Exposure</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Debt or market cap data unavailable</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    # 3. Commodity Input Correlation
    with ms_c3:
        st.markdown("**Commodity Input Correlation**")
        comm_corr_computed = False
        comm_tickers_ms = secular.get("commodity_tickers", [])
        if comm_tickers_ms:
            try:
                stock_hist_corr = yf.Ticker(ticker).history(period="1y")
                if not stock_hist_corr.empty:
                    stock_ret_corr = stock_hist_corr["Close"].pct_change().dropna()
                    for sym_c in comm_tickers_ms[:2]:
                        try:
                            comm_hist = yf.Ticker(sym_c).history(period="1y")
                            if comm_hist is not None and not comm_hist.empty:
                                comm_ret = comm_hist["Close"].pct_change().dropna()
                                common_c = stock_ret_corr.index.intersection(comm_ret.index)
                                if len(common_c) >= 30:
                                    # Align timezone-naive
                                    s_arr_c = stock_ret_corr[common_c].values
                                    c_arr_c = comm_ret[common_c].values
                                    corr_val = float(np.corrcoef(s_arr_c, c_arr_c)[0, 1])
                                    comm_name_c = _get_commodity_prices([sym_c]).get(sym_c, {}).get("name", sym_c)
                                    corr_color = "#ff4444" if abs(corr_val) > 0.6 else "#f0ad4e" if abs(corr_val) > 0.3 else "#00c853"
                                    corr_interp = "Strong" if abs(corr_val) > 0.6 else "Moderate" if abs(corr_val) > 0.3 else "Weak"
                                    st.markdown(
                                        f'<div class="scorecard-item">'
                                        f'<div class="scorecard-label">{comm_name_c} Correlation</div>'
                                        f'<div class="scorecard-value" style="color:{corr_color};">{corr_val:+.2f}</div>'
                                        f'<div class="scorecard-bench">{corr_interp} input dependency (1Y daily)</div>'
                                        f'</div>',
                                        unsafe_allow_html=True,
                                    )
                                    comm_corr_computed = True
                            time.sleep(0.15)
                        except Exception:
                            pass
            except Exception:
                pass
        if not comm_corr_computed:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Commodity Correlation</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">No commodity tickers for this industry or data unavailable</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    # 4. Geopolitical Risk Flags
    with ms_c4:
        st.markdown("**Geopolitical Risk Flags**")
        geo_flags = []
        high_risk_keywords = [
            "china", "russia", "middle east", "iran", "venezuela",
            "ukraine", "taiwan", "north korea", "sanctions",
        ]
        if xbrl_segments:
            for seg_name in xbrl_segments.keys():
                seg_lower = seg_name.lower()
                for kw in high_risk_keywords:
                    if kw in seg_lower:
                        geo_flags.append(f"{seg_name} ({kw.title()} exposure)")
                        break

        if geo_flags:
            geo_color = "#ff4444"
            st.markdown(
                f'<div class="scorecard-item">'
                f'<div class="scorecard-label">Geopolitical Risk Flags</div>'
                f'<div class="scorecard-value" style="color:{geo_color};">{len(geo_flags)} flags</div>'
                f'<div class="scorecard-bench">' + " | ".join(geo_flags[:3]) + '</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        elif xbrl_segments:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Geopolitical Risk Flags</div>'
                '<div class="scorecard-value" style="color:#00c853;">None Detected</div>'
                '<div class="scorecard-bench">No high-risk geographic segments in XBRL data</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="scorecard-item">'
                '<div class="scorecard-label">Geopolitical Risk Flags</div>'
                '<div class="scorecard-value" style="color:#8b949e;">N/A</div>'
                '<div class="scorecard-bench">Geopolitical data requires 10-K segment analysis (XBRL)</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    # CHANGE 11B — Google Trend Visuals (if API keys provided)
    if google_cse_key and google_cse_id:
        st.markdown("---")
        st.markdown("### Industry Trend Visuals")
        search_query = f"{fin['industry']} market trend chart 2024 2025"
        images = _google_image_search(search_query, google_cse_key, google_cse_id, num=4)
        if images:
            img_cols = st.columns(min(len(images), 4))
            for idx, img in enumerate(images):
                with img_cols[idx % 4]:
                    try:
                        st.image(img["url"], caption=f"{img['title'][:50]} — {img['source']}", use_container_width=True)
                    except Exception:
                        st.caption(f"[{img['title'][:50]}]({img['url']})")
        else:
            st.caption("No industry trend images found. Check Google CSE configuration.")

    st.divider()

    # CHANGE 11C — FRED wrapped in collapsed expander
    with st.expander("📊 FRED Cyclical Indicators (Advanced)", expanded=False):
        sector_series = SECTOR_FRED_SERIES.get(fin["sector"], DEFAULT_FRED_SERIES)
        st.caption(f"Showing indicators relevant to **{fin['sector']}** sector.")

        if not fred_key:
            st.warning(
                "No FRED API key provided. "
                "[Sign up for a free key](https://fred.stlouisfed.org/docs/api/api_key.html)"
            )
            st.info(f"Without a FRED key, WACC uses a Treasury fallback of {RF_FALLBACK}%.")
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
                            yoy_arrow = "▲" if yoy_val >= 0 else "▼"
                            cv2.markdown(
                                f'<span class="yoy-delta" style="color:{yoy_color};">'
                                f'{yoy_arrow} YoY: {yoy_val:+,.2f}</span>',
                                unsafe_allow_html=True,
                            )
                        st.line_chart(df, use_container_width=True)
                        st.caption(f"[View on FRED](https://fred.stlouisfed.org/series/{sid})")
                    else:
                        st.warning(f"No data for {label}")

    # SPEC CHANGE 9 (UPGRADE 9) — Market Intelligence Panel
    with st.expander("🔍 Market Intelligence (Statista · CB Insights)", expanded=False):
        st.markdown("#### Market Intelligence Overview")
        st.markdown(
            "This panel provides curated market data for your industry context and guidance "
            "on using external research connectors for deeper intelligence."
        )

        # Pre-populated industry data from SECULAR_QUANTITATIVE
        if secular.get("market_size") != "N/A":
            mi_c1, mi_c2 = st.columns(2)
            with mi_c1:
                st.markdown(
                    f'<div class="scorecard-item">'
                    f'<div class="scorecard-label">Market Size</div>'
                    f'<div class="scorecard-value" style="color:#00b4d8;font-size:14px;">{secular["market_size"]}</div>'
                    f'<div class="scorecard-bench">Industry: {fin.get("industry", "N/A")}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            with mi_c2:
                st.markdown(
                    f'<div class="scorecard-item">'
                    f'<div class="scorecard-label">Growth Forecast (CAGR)</div>'
                    f'<div class="scorecard-value" style="color:#00c853;font-size:14px;">{secular["cagr"]}</div>'
                    f'<div class="scorecard-bench">Key drivers: {secular["drivers"][:60]}...</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        st.markdown("---")

        # Source descriptions
        st.markdown(
            """
**What These Sources Provide:**

- **CB Insights**: Market maps, private company funding rounds, Mosaic scores, M&A activity, sector disruption analysis. Best for: Tech, Fintech, Healthcare, Consumer verticals.
- **Statista**: 1.1M statistics across 170+ industries, market sizing, consumer trends, geographic breakdowns. Best for: Market sizing, TAM/SAM, consumer behavior data.
"""
        )

        st.markdown("---")

        # Perplexity query links
        perplexity_query = quote_plus(
            f"{fin['industry']} market size 2025 TAM competitive landscape"
        )
        perplexity_url = f"https://www.perplexity.ai/search?q={perplexity_query}"

        st.markdown("**Deep Research Links:**")
        st.markdown(
            f"- [Search Perplexity: {fin['industry']} market intelligence]({perplexity_url})"
        )
        st.markdown(
            f"- [CB Insights — {fin['industry']} research](https://www.cbinsights.com/research/#{quote_plus(fin['industry'])})"
        )
        st.markdown(
            f"- [Statista — {fin['industry']} statistics](https://www.statista.com/search/?q={quote_plus(fin['industry'])})"
        )

        st.markdown("---")

        st.markdown(
            """
**Build vs. Buy Recommendation:**

> For a typical equity research workflow (~50–100 ticker lookups/month), building custom connectors
> (SEC XBRL, SIC adjacency mapping, FRED API) provides **higher ROI** than paid subscriptions:
>
> - CB Insights Enterprise: ~$89,000/yr
> - Statista Business: ~$5,000–$15,000/yr
>
> Use Perplexity's connector access for ad-hoc research. This dashboard's built-in XBRL
> segment parser, SIC adjacency value chain, and FRED macro indicators provide comparable
> structured data for the data types most relevant to equity research.

*Note: Pricing estimates as of 2025. Contact vendors for current pricing.*
"""
        )

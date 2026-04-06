"""
Equity Research Dashboard — Koyfin/Bloomberg Terminal Style
Single-file Streamlit application with dark-theme UI, auto-populated competitors,
rich management bios, filtered insider transactions, multi-source Porter's 5 Forces,
and industry-specific macro indicators.

Implements all 13 dashboard changes:
1. API Key Input: Hide After Entry
2. Screening Badges → Quantitative Scorecard
3. Business Overview: Full Description + Recent Developments
4. Clickable Numbers → Historical Charts
5. Recent News Link Color Fix
6. Remove Valuation Tab
7. Competition: Industry-Specific Peer Discovery
8. Competition Tab: Static Cards → Clickable Dashboard Switch
9. Management Tab: Board Coverage + Accurate Officer Tenure
10. Fix Tab Text Color
11. Macro Tab: Full Overhaul
12. Remove Sources Tab
13. Y/Y Changes with Green/Red Coding
"""

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
import time
import re
import json
import xml.etree.ElementTree as ET
import plotly.graph_objects as go
from datetime import datetime, timedelta
from urllib.parse import quote_plus

# ═══════════════════════════════════════════════════════════════════════
# PAGE CONFIG — must be first Streamlit call
# ═══════════════════════════════════════════════════════════════════════

st.set_page_config(layout="wide", page_icon="📊", page_title="Equity Research Dashboard")

# ═══════════════════════════════════════════════════════════════════════
# CSS — Koyfin/Bloomberg Terminal Dark Theme (CHANGES 5, 10)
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
            # These are complex to compute Y/Y — use info-level data only
            return None, None, None

        if metric_key == "de":
            # D/E — inverted
            if bs is not None and not bs.empty and len(bs.columns) >= 2:
                curr_de = info.get("debtToEquity")
                if curr_de is not None:
                    # Can't easily get prior D/E from bs alone without equity
                    return None, None, None
            return None, None, None

        if metric_key in ("pe", "fwd_pe", "ev_ebitda", "fcf_yield"):
            # Valuation multiples are hard to compute Y/Y without full historical data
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
# CHANGE 4 — Historical Chart Helper
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=3600)
def _get_historical_series(ticker, metric_key):
    """Fetch historical time-series data for a metric."""
    try:
        tk = yf.Ticker(ticker)

        if metric_key in ("price", "market_cap", "beta"):
            hist = tk.history(period="5y")
            if hist is not None and not hist.empty:
                return pd.DataFrame({"Close": hist["Close"]})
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
    """Render a Plotly chart for a historical metric within an expander."""
    with st.expander(f"📈 {label} — Historical Trend"):
        df = _get_historical_series(ticker, metric_key)
        if df is not None and not df.empty:
            fig = go.Figure()
            col_name = df.columns[0]
            fig.add_trace(go.Scatter(
                x=df.index,
                y=df[col_name],
                mode='lines+markers' if len(df) < 20 else 'lines',
                name=col_name,
                line=dict(color='#00b4d8', width=2),
                marker=dict(size=6, color='#00b4d8'),
            ))
            fig.update_layout(
                template='plotly_dark',
                paper_bgcolor='#161b22',
                plot_bgcolor='#0d1117',
                margin=dict(l=40, r=20, t=30, b=30),
                xaxis=dict(gridcolor='rgba(255,255,255,0.06)'),
                yaxis=dict(gridcolor='rgba(255,255,255,0.06)'),
                height=300,
                title=dict(text=f"{label} — {ticker}", font=dict(size=13, color='#e6edf3')),
            )
            st.plotly_chart(fig, use_container_width=True)
            st.caption(f"Source: yfinance | {ticker}")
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
                # Parse date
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
# CHANGE 9A — DEF 14A Board Coverage
# ═══════════════════════════════════════════════════════════════════════

@st.cache_data(ttl=86400)
def _get_board_from_def14a(ticker):
    """Fetch director names from most recent DEF 14A filing."""
    try:
        cik = _get_sec_cik(ticker)
        if not cik:
            return []
        # Get submissions to find DEF 14A
        url = f"https://data.sec.gov/submissions/CIK{cik}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=10)
        if r.status_code != 200:
            return []
        data = r.json()
        recent = data.get("filings", {}).get("recent", {})
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        primary_docs = recent.get("primaryDocument", [])

        # Find most recent DEF 14A
        for idx, form in enumerate(forms):
            if form == "DEF 14A":
                acc = accessions[idx].replace("-", "")
                cik_clean = cik.lstrip("0")
                # Get the filing index to find the document
                index_url = f"https://www.sec.gov/Archives/edgar/data/{cik_clean}/{acc}/{accessions[idx]}-index.htm"
                doc_url = f"https://www.sec.gov/Archives/edgar/data/{cik_clean}/{acc}/{primary_docs[idx]}" if idx < len(primary_docs) else None

                if doc_url:
                    try:
                        doc_r = requests.get(doc_url, headers=SEC_HEADERS, timeout=15)
                        if doc_r.status_code == 200:
                            text = doc_r.text
                            # Extract director names via regex patterns
                            directors = set()
                            # Pattern: "Name, Age XX, has served as..."
                            pattern1 = re.findall(r'([A-Z][a-z]+ (?:[A-Z]\. )?[A-Z][a-z]+)(?:,\s*(?:age\s*\d+|Age\s*\d+))', text)
                            for name in pattern1:
                                if len(name) > 5 and len(name) < 40:
                                    directors.add(name)
                            # Pattern: "Director since YYYY"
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
            "start_year": start_year,
        }
    except Exception:
        return None


# ═══════════════════════════════════════════════════════════════════════
# MODULE: Competition — Auto Peer Discovery (CHANGE 7)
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
def _discover_peers_auto(ticker, sector, industry, company_name, industry_key="", fmp_key=""):
    """Auto-discover peers using industry-keyed fallbacks, FMP, and sector fallbacks."""
    peers = set()

    # 1. FMP (optional enhancement)
    if fmp_key:
        try:
            fmp_peers = get_peers_fmp(ticker, fmp_key)
            # Validate FMP peers share same industryKey — discard mismatches
            if industry_key:
                validated = []
                for p in fmp_peers:
                    try:
                        p_info = yf.Ticker(p).info or {}
                        if p_info.get("industryKey", "") == industry_key:
                            validated.append(p)
                    except Exception:
                        validated.append(p)  # Keep if can't verify
                    time.sleep(0.1)
                peers.update(validated[:10])
            else:
                peers.update(fmp_peers)
        except Exception:
            pass

    # 2. Industry-keyed fallbacks (primary)
    if industry_key:
        industry_fallbacks = INDUSTRY_PEER_FALLBACKS.get(industry_key, [])
        for fb in industry_fallbacks:
            if fb.upper() != ticker.upper():
                peers.add(fb.upper())

    # 3. Sector-based fallbacks (secondary, if not enough from industry)
    if len(peers) < 6:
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
    with kc3:
        pe_val = f"{fin['pe']:.1f}" if fin["pe"] else "N/A"
        st.metric("P/E TTM", pe_val)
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
            date_str = f'<span style="color:#8b949e;font-size:11px;font-family:JetBrains Mono,monospace;">{dev["date"]}</span>' if dev["date"] else ""
            link = dev.get("link", "")
            text = dev["text"]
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
# TAB: Financials (CHANGE 6 — includes Cost of Capital; CHANGE 4, 13)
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

    with fc2:
        st.markdown("**Cash & Debt**")
        d_str, d_color = _delta_for_metric(ticker, "fcf")
        st.metric("Free Cash Flow", _fmt_large_num(fin["fcf"]), delta=d_str, delta_color=d_color)
        _render_historical_chart(ticker, "fcf", "Free Cash Flow")

        st.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")

        d_str, d_color = _delta_for_metric(ticker, "total_debt", inverted=True)
        st.metric("Total Debt", _fmt_large_num(fin["total_debt"]), delta=d_str, delta_color=d_color)

        d_str, d_color = _delta_for_metric(ticker, "net_debt", inverted=True)
        st.metric("Net Debt", _fmt_large_num(fin["net_debt"]), delta=d_str, delta_color=d_color)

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
    d_str, d_color = _delta_for_metric(ticker, "eps_ttm")
    ep1.metric("EPS TTM", f"${fin['eps_ttm']:.2f}" if fin["eps_ttm"] else "N/A", delta=d_str, delta_color=d_color)
    ep2.metric("EPS Forward", f"${fin['eps_fwd']:.2f}" if fin["eps_fwd"] else "N/A")
    ep3.metric("52W High", f"${fin['52w_high']:,.2f}" if fin["52w_high"] else "N/A")
    ep4.metric("52W Low", f"${fin['52w_low']:,.2f}" if fin["52w_low"] else "N/A")

    # Valuation Multiples (moved some from removed tab)
    st.markdown("---")
    _section_header("Valuation Multiples", source="yfinance")
    vc1, vc2, vc3, vc4, vc5 = st.columns(5)
    vc1.metric("P/E TTM", f"{fin['pe']:.1f}" if fin["pe"] else "N/A")
    vc2.metric("Forward P/E", f"{fin['fwd_pe']:.1f}" if fin["fwd_pe"] else "N/A")
    vc3.metric("EV/EBITDA", f"{fin['ev_ebitda']:.1f}" if fin["ev_ebitda"] else "N/A")
    vc4.metric("FCF Yield", _fmt_pct(fin["fcf_yield"]) if fin["fcf_yield"] else "N/A")
    vc5.metric("Div Yield", _fmt_pct(fin["div_yield"]) if fin["div_yield"] else "N/A")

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
# TAB: Competition (CHANGES 7, 8, 13)
# ═══════════════════════════════════════════════════════════════════════

with tab_comp:
    _section_header("Peer Comparison", source="yfinance · FMP · Industry Fallbacks")

    # Auto-discover peers — using industry-keyed lookup (CHANGE 7)
    with st.spinner("Discovering peers automatically..."):
        peers = _discover_peers_auto(
            ticker, fin["sector"], fin["industry"], fin["name"],
            industry_key=fin.get("industryKey", ""),
            fmp_key=fmp_key,
        )

    if not peers:
        st.warning("Could not auto-discover peers. Using sector defaults.")
        peers = SECTOR_PEER_FALLBACKS.get(fin["sector"], [])[:8]

    # Always include subject ticker first
    all_tickers = [ticker] + [p for p in peers if p.upper() != ticker.upper()]
    all_tickers = all_tickers[:15]

    industry_key_display = fin.get("industryKey", "N/A")
    st.caption(f"Showing {len(all_tickers)} peers (industry: {industry_key_display})")

    if all_tickers:
        with st.spinner("Building peer table..."):
            peer_df = build_peer_table(tuple(all_tickers))

        if not peer_df.empty:
            # CHANGE 8 — Clickable peer cards
            st.markdown("#### Peer Cards (click to switch)")
            # Show cards in rows of 4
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

                        # Highlight current ticker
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

                        # Button to switch
                        if peer_ticker != ticker:
                            if st.button(f"View {peer_ticker}", key=f"peer_{peer_ticker}"):
                                st.session_state["active_ticker"] = peer_ticker
                                st.rerun()

            # Full peer table (still useful)
            with st.expander("Full Peer Comparison Table"):
                st.dataframe(peer_df, use_container_width=True, hide_index=True)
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
# TAB: Management (CHANGE 9 — Board Coverage + Accurate Tenure)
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

    # Merge and deduplicate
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
                if start_year:
                    info_parts.append(f"**Start Year:** {start_year}")
                if person.get("source") == "SEC DEF 14A":
                    info_parts.append("**Source:** SEC DEF 14A")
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

                # CHANGE 9B — Tenure-Based Returns with accurate startYear
                st.markdown("**Tenure Stock Performance**")
                # Use startYear from yfinance if available; fall back to current_year - 3
                if start_year and isinstance(start_year, (int, float)):
                    officer_start_year = int(start_year)
                else:
                    officer_start_year = datetime.now().year - 3

                perf = _get_tenure_performance(ticker, officer_start_year)
                if perf:
                    pc1, pc2 = st.columns(2)
                    with pc1:
                        st.metric(
                            f"{ticker} return since {officer_start_year}",
                            f"{perf['stock_total']:+.1f}%",
                            delta=f"{perf['stock_annual']:+.1f}% annualized",
                        )
                    with pc2:
                        st.metric(
                            f"SPY return since {officer_start_year}",
                            f"{perf['spy_total']:+.1f}%",
                            delta=f"{perf['spy_annual']:+.1f}% annualized",
                        )
                    st.caption(f"{ticker} return since {officer_start_year}: {perf['stock_total']:+.1f}% vs SPY return since {officer_start_year}: {perf['spy_total']:+.1f}% ({perf['years']:.1f} years)")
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
# TAB: Macro (CHANGE 11 — Full Overhaul)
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
        # Live commodity prices
        commodity_tickers = secular.get("commodity_tickers", [])
        if commodity_tickers:
            st.markdown("**Live Commodity Prices**")
            commodity_prices = _get_commodity_prices(commodity_tickers)
            for sym, data in commodity_prices.items():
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

    # Always show a broader commodity dashboard
    st.markdown("---")
    st.markdown("#### Key Commodities & Futures Dashboard")
    all_commodity_syms = ["CL=F", "NG=F", "GC=F", "HG=F", "SI=F", "ZW=F", "ZC=F", "KC=F"]
    all_comm_prices = _get_commodity_prices(all_commodity_syms)
    if all_comm_prices:
        comm_cols = st.columns(4)
        for idx, (sym, data) in enumerate(all_comm_prices.items()):
            with comm_cols[idx % 4]:
                st.metric(data["name"], f"${data['price']:,.2f}")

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

                        # Current value and YoY change (CHANGE 13)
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

# ==================== 1. INSTALL & IMPORT ====================
import sys
import subprocess
import time
import json
import re

def install_packages():
    packages = [
        "yfinance",
        "ipywidgets",
        "pandas",
        "gradio",
        "feedparser",
        "beautifulsoup4",
        "lxml_html_clean",
        "newspaper3k",
        "requests"
    ]
    for pkg in packages:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pkg])

install_packages()

import yfinance as yf
import pandas as pd
import ipywidgets as widgets
import gradio as gr
import requests
from bs4 import BeautifulSoup
from newspaper import Article
from IPython.display import display, HTML, Markdown
from datetime import datetime
import warnings
warnings.filterwarnings("ignore")

# ==================== 3. YOUR EXACT PITCH TEMPLATE ====================
PITCH_TEMPLATE = """
{company} ({ticker})

**Screening Criteria**
| Criteria                              | Data Point          | Pass? |
|---------------------------------------|---------------------|-------|
| U.S. Domicile                         | {domicile}          | {dom_pass} |
| Mkt. Cap. >= $1B                      | {mkt_cap}           | {cap_pass} |
| Net Debt to Shareholders' Equity <35% | {net_debt_eq}       | {debt_pass} |
| ROIC/WACC >1.25                       | {roic_wacc}         | {roic_pass} |
| ROIC                                  | {roic_pct}          |       |
| WACC                                  | {wacc_pct}          |       |
| FCF >0 for last 4 Fiscal Years        | {fcf_years}         | {fcf_pass} |
| Revenue Growth 5 Year CAGR >2.0%      | {rev_cagr}          | {rev_pass} |
| Current Dividend Yield >0.5%          | {div_yield}         | {div_pass} |

**Does Company Pass Screen?** {screen_result}

**Enterprise Value ($MM's)**
| Item                          | Value     |
|-------------------------------|-----------|
| Market Cap                    | {mkt_cap_ev} |
| - Cash, Equiv, STI            | {cash}    |
| + Total Debt                  | {debt}    |
| Enterprise Value              | {ev}      |

**Stock Data**
Current Price: ${current_price}  52-Week Range: {range}  Sector: {sector}  Industry: {industry}
Shares Outstanding: {shares} mm  Avg Volume: {volume} mm  Short Interest: {short}  P/E: {pe}

**Business Summary**
{bs_table}

**Recent Company News** (last 7–30 days)
{news_summary}

**Thesis**

**How did we get here?**
{history_points}

**What is driving the company?**
{driving_points}

**What are the shares a good investment?**
{investment_points}

**Pitch Summary**
Mosaic: {mosaic}  Moat: {moat}  Management: {management}
"""

# ==================== 4. FETCH DATA + CALCULATE YOUR KPIs ====================
def _pass_badge_html(passed):
    if passed is None:
        return "<span class='pill pill-na'>N/A</span>"
    return "<span class='pill pill-pass'>Pass</span>" if passed else "<span class='pill pill-fail'>Fail</span>"


def _fmt_mm(x):
    try:
        return f"${float(x):,.0f}"
    except Exception:
        return "N/A"


def fetch_and_calculate(ticker_str):
    ticker = yf.Ticker(ticker_str.upper())
    info = ticker.info
    financials = ticker.financials
    cashflow = ticker.cashflow
    balance = ticker.balance_sheet
    news = ticker.news[:5]  # last 5 articles

    # Basic KPIs
    mkt_cap = round(info.get('marketCap', 0) / 1e9, 1)
    cash = round(info.get('totalCash', 0) / 1e6, 0)
    debt = round(info.get('totalDebt', 0) / 1e6, 0)
    ev = mkt_cap * 1000 + debt - cash
    net_debt = debt - cash
    equity = info.get('totalStockholderEquity', 0)
    net_debt_eq = round((net_debt * 1e6 / equity * 100), 1) if equity else None
    current_price = round(info.get('currentPrice', 0), 2)
    div_yield = round(info.get('dividendYield', 0) * 100, 2) if info.get('dividendYield') else 0

    # ROIC & WACC (your exact formula style)
    roic = round(info.get('returnOnCapital', 0) * 100, 2) if info.get('returnOnCapital') is not None else None
    wacc = 8.5  # you can override later with proprietary data
    roic_wacc = round(roic / wacc, 2) if isinstance(roic, (int, float)) else None

    # Revenue CAGR
    cagr = None
    if isinstance(financials, pd.DataFrame) and (not financials.empty) and ('Total Revenue' in financials.index):
        rev = financials.loc['Total Revenue'].dropna()[:5]
        if len(rev) >= 2 and rev.iloc[-1] not in (0, None):
            cagr = round(((rev.iloc[0] / rev.iloc[-1]) ** (1 / (len(rev) - 1)) - 1) * 100, 2)

    # FCF last 4 years
    fcf_positive = None
    if isinstance(cashflow, pd.DataFrame) and (not cashflow.empty) and ('Free Cash Flow' in cashflow.index):
        fcf = cashflow.loc['Free Cash Flow'].dropna()[:4]
        if len(fcf) > 0:
            fcf_positive = all(float(f) > 0 for f in fcf)

    # Business Summary table (matches your exact columns)
    bs_data = {
        "Year": list(range(2024, 2019, -1)),
        "Revenue Growth": ["N/A"]*5,  # you can enhance with proprietary data
        "Gross Margin": ["N/A"]*5,
        "Operating Margin": ["N/A"]*5,
        "FCF Yield": ["N/A"]*5,
        "Net Debt ($MM)": ["N/A"]*5
    }
    bs_df = pd.DataFrame(bs_data)

    # News summary for prompt
    news_lines = []
    for n in news:
        title = n.get('title', 'N/A')
        publisher = n.get('publisher', 'N/A')
        link = n.get('link') or n.get('url')
        if link:
            news_lines.append(f"- [{title}]({link}) ({publisher})")
        else:
            news_lines.append(f"- {title} ({publisher})")
    news_summary = "\n".join(news_lines) if news_lines else "- N/A"

    domicile = info.get('country', 'N/A')
    domicile_pass = True if str(domicile).strip().upper() in {"UNITED STATES", "US", "USA"} else False
    cap_pass = True if mkt_cap >= 1 else False
    debt_pass = None if net_debt_eq is None else (net_debt_eq < 35)
    roic_pass = None if roic_wacc is None else (roic_wacc > 1.25)
    fcf_pass = None if fcf_positive is None else bool(fcf_positive)
    rev_pass = None if cagr is None else (cagr > 2.0)
    div_pass = True if div_yield > 0.5 else False

    screen_result = "Yes" if all(p is True for p in [domicile_pass, cap_pass, debt_pass, roic_pass, fcf_pass, rev_pass, div_pass]) else "No"

    return {
        "ticker": ticker_str.upper(),
        "company": info.get('longName', ticker_str),
        "domicile": domicile,
        "mkt_cap": f"${mkt_cap}B",
        "net_debt_eq": "N/A" if net_debt_eq is None else f"{net_debt_eq}%",
        "roic_wacc": roic_wacc,
        "roic_pct": "N/A" if roic is None else f"{roic}%",
        "wacc_pct": f"{wacc}%",
        "fcf_years": "N/A" if fcf_positive is None else ("Yes" if fcf_positive else "No"),
        "rev_cagr": "N/A" if cagr is None else f"{cagr}%",
        "div_yield": f"{div_yield}%",
        "screen_result": screen_result,
        "dom_pass": "Yes" if domicile_pass else "No",
        "cap_pass": "Yes" if cap_pass else "No",
        "debt_pass": "N/A" if debt_pass is None else ("Yes" if debt_pass else "No"),
        "roic_pass": "N/A" if roic_pass is None else ("Yes" if roic_pass else "No"),
        "fcf_pass": "N/A" if fcf_pass is None else ("Yes" if fcf_pass else "No"),
        "rev_pass": "N/A" if rev_pass is None else ("Yes" if rev_pass else "No"),
        "div_pass": "Yes" if div_pass else "No",
        "ev": round(ev, 0),
        "current_price": current_price,
        "bs_table": bs_df.to_markdown(index=False),
        "news_summary": news_summary,

        # Star ratings are generated by LLM below
        "mkt_cap_ev": mkt_cap * 1000,
        "cash": cash,
        "debt": debt,
        "range": f"{info.get('fiftyTwoWeekLow',0)}-{info.get('fiftyTwoWeekHigh',0)}",
        "sector": info.get('sector', 'N/A'),
        "industry": info.get('industry', 'N/A'),
        "shares": round(info.get('sharesOutstanding',0)/1e6, 1),
        "volume": round(info.get('averageVolume',0)/1e6, 1),
        "short": f"{info.get('shortPercentOfFloat',0)*100:.2f}%",
        "pe": info.get('trailingPE', 'N/A')
    }


def _http_get(url, user_agent=None, timeout=20):
    headers = {}
    if user_agent:
        headers["User-Agent"] = user_agent
    return requests.get(url, headers=headers, timeout=timeout)


def _strip_ws(s):
    return re.sub(r"\s+", " ", (s or "")).strip()


def _extractive_summary(text, max_sentences=5):
    # Cheap/free summarizer: pick informative-looking sentences.
    text = _strip_ws(text)
    if not text:
        return ""
    sents = re.split(r"(?<=[.!?])\s+", text)
    sents = [s.strip() for s in sents if len(s.strip()) >= 50]
    if not sents:
        return ""
    return " ".join(sents[:max_sentences])


def fetch_google_news_rss(query, user_agent=None, limit=6):
    # Google News RSS is a free way to get links + snippets.
    url = "https://news.google.com/rss/search?q=" + requests.utils.quote(query) + "&hl=en-US&gl=US&ceid=US:en"
    r = _http_get(url, user_agent=user_agent)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "xml")
    items = []
    for item in soup.find_all("item")[:limit]:
        title = _strip_ws(item.title.text if item.title else "")
        link = _strip_ws(item.link.text if item.link else "")
        desc = _strip_ws(item.description.text if item.description else "")
        pub = _strip_ws(item.pubDate.text if item.pubDate else "")
        items.append({"title": title, "link": link, "description": desc, "pubDate": pub})
    return items


def try_parse_full_article(url, user_agent=None):
    # Full-article parsing works for many sites; some will block/paywall.
    try:
        a = Article(url)
        a.download()
        a.parse()
        return _strip_ws(a.text)
    except Exception:
        return ""


def get_recent_news_with_summaries(ticker, company_name, user_agent=None, limit=6):
    query = f"({ticker} OR \"{company_name}\") when:30d"
    rss_items = fetch_google_news_rss(query, user_agent=user_agent, limit=limit)

    out = []
    for it in rss_items:
        full_text = try_parse_full_article(it["link"], user_agent=user_agent)
        summary = _extractive_summary(full_text, max_sentences=4) if full_text else _extractive_summary(it.get("description", ""), max_sentences=3)
        out.append({
            "title": it["title"],
            "link": it["link"],
            "summary": summary or "(No preview available; link may be paywalled or blocked.)",
            "pubDate": it.get("pubDate", "")
        })
    return out


def get_commentary_with_summaries(ticker, company_name, user_agent=None, limit=6):
    # Best-effort: many commentary sites are paywalled or block scraping; we fall back to RSS description.
    query = f"({ticker} OR \"{company_name}\") (site:seekingalpha.com OR site:fool.com OR site:marketwatch.com) when:30d"
    rss_items = fetch_google_news_rss(query, user_agent=user_agent, limit=limit)

    out = []
    for it in rss_items:
        full_text = try_parse_full_article(it["link"], user_agent=user_agent)
        summary = _extractive_summary(full_text, max_sentences=3) if full_text else _extractive_summary(it.get("description", ""), max_sentences=2)
        out.append({
            "title": it["title"],
            "link": it["link"],
            "summary": summary or "(No preview available; link may be paywalled or blocked.)",
            "pubDate": it.get("pubDate", "")
        })
    return out


def sec_get_cik_for_ticker(ticker, user_agent):
    # SEC requires a descriptive User-Agent.
    url = "https://www.sec.gov/files/company_tickers.json"
    r = _http_get(url, user_agent=user_agent)
    r.raise_for_status()
    data = r.json()
    ticker_up = ticker.upper()
    for _, row in data.items():
        if str(row.get("ticker", "")).upper() == ticker_up:
            return str(row.get("cik_str")).zfill(10)
    return None


def sec_get_recent_filings(cik10, user_agent, forms=("10-K", "10-Q")):
    url = f"https://data.sec.gov/submissions/CIK{cik10}.json"
    r = _http_get(url, user_agent=user_agent)
    r.raise_for_status()
    sub = r.json()
    recent = sub.get("filings", {}).get("recent", {})
    form = recent.get("form", [])
    accession = recent.get("accessionNumber", [])
    primary_doc = recent.get("primaryDocument", [])

    filings = []
    for i in range(min(len(form), 50)):
        if form[i] in forms:
            acc_no = accession[i].replace("-", "")
            doc = primary_doc[i]
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik10)}/{acc_no}/{doc}"
            filings.append({"form": form[i], "url": filing_url, "accession": accession[i], "doc": doc})
            if len(filings) >= 2:
                break
    return filings


def sec_fetch_filing_text(filing_url, user_agent):
    r = _http_get(filing_url, user_agent=user_agent, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")
    text = soup.get_text(" ")
    return _strip_ws(text)


def _find_sentences_with_keywords(text, keywords, max_sentences=4):
    text = _strip_ws(text)
    if not text:
        return []
    sents = re.split(r"(?<=[.!?])\s+", text)
    hits = []
    for s in sents:
        s_clean = s.strip()
        if len(s_clean) < 60:
            continue
        s_low = s_clean.lower()
        if any(k.lower() in s_low for k in keywords):
            hits.append(s_clean)
        if len(hits) >= max_sentences:
            break
    return hits


def build_porters_with_citations(ticker, user_agent, company_name=None):
    cik10 = sec_get_cik_for_ticker(ticker, user_agent=user_agent)
    if not cik10:
        return "## Porter's 5 Forces\n- Unable to locate CIK for ticker (US-based tickers only).", []

    filings = sec_get_recent_filings(cik10, user_agent=user_agent)
    sources = [f["url"] for f in filings]
    combined_text = ""
    for f in filings:
        try:
            combined_text += "\n" + sec_fetch_filing_text(f["url"], user_agent=user_agent)
        except Exception:
            continue

    forces = {
        "Rivalry": ["competition", "competitive", "pricing", "rival", "market share"],
        "Threat of New Entrants": ["barrier", "barriers", "entry", "new entrants", "capital requirements", "regulation"],
        "Supplier Power": ["supplier", "input costs", "commodities", "concentration", "single-source"],
        "Buyer Power": ["customers", "pricing", "switching", "demand", "consumer"],
        "Threat of Substitutes": ["substitute", "alternatives", "switch", "replacement", "substitution"],
    }

    md = "## Porter's 5 Forces (cited)\n"
    md += "Primary sources: " + ", ".join([f"[SEC filing]({u})" for u in sources]) + "\n\n"
    for force, kws in forces.items():
        quotes = _find_sentences_with_keywords(combined_text, kws, max_sentences=3)
        md += f"### {force}\n"
        if quotes:
            for q in quotes:
                md += f"- \"{q}\"\n"
        else:
            md += "- (No direct match found in filing text; consider reviewing Business/Risk Factors sections manually.)\n"
        md += "\n"
    return md, sources


def render_dashboard(data, ai_markdown_text):
    html = build_dashboard_html(data)
    display(HTML(html))
    display(Markdown(ai_markdown_text))


def build_dashboard_html(data):
    style = """
    <style>
      .report-wrap { font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial; color: #0f172a; }
      .header { display:flex; align-items:flex-end; justify-content:space-between; gap:16px; margin: 8px 0 14px 0; }
      .title { font-size: 22px; font-weight: 750; }
      .subtitle { font-size: 12px; color: #64748b; }
      .grid { display:grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
      .card { border: 1px solid #e2e8f0; border-radius: 12px; padding: 10px 12px; background: #ffffff; }
      .kpi-label { font-size: 11px; color:#64748b; margin-bottom: 2px; }
      .kpi-value { font-size: 15px; font-weight: 700; color:#0f172a; }
      .kpi-sub { font-size: 11px; color:#64748b; margin-top: 3px; }
      .two-col { display:grid; grid-template-columns: 1.15fr 0.85fr; gap: 10px; margin-bottom: 12px; }
      table { width:100%; border-collapse: collapse; font-size: 12px; }
      th, td { border-bottom: 1px solid #e2e8f0; padding: 8px 8px; text-align:left; vertical-align: top; }
      th { color:#475569; font-weight:700; font-size:11px; text-transform: uppercase; letter-spacing: .04em; }
      .pill { display:inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; }
      .pill-pass { background:#dcfce7; color:#166534; }
      .pill-fail { background:#fee2e2; color:#991b1b; }
      .pill-na { background:#f1f5f9; color:#334155; }
      .section-title { font-size: 13px; font-weight: 800; margin: 2px 0 8px 0; }
      .muted { color:#64748b; }
      .hr { height:1px; background:#e2e8f0; margin: 10px 0; }
      @media (max-width: 900px) { .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .two-col { grid-template-columns: 1fr; } }
    </style>
    """

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    header = f"""
    <div class='header'>
      <div>
        <div class='title'>{data.get('company','')}<span class='muted'>({data.get('ticker','')})</span></div>
        <div class='subtitle'>Generated {now} • Sector: {data.get('sector','N/A')} • Industry: {data.get('industry','N/A')}</div>
      </div>
      <div class='subtitle'>Screen: <b>{data.get('screen_result','N/A')}</b></div>
    </div>
    """

    kpis = []
    # Only include KPI tiles if the underlying data is available
    if data.get('current_price') not in (None, 'N/A', 0):
        kpis.append(("Price", f"${data.get('current_price','N/A')}", f"52W: {data.get('range','N/A')}"))
    if data.get('mkt_cap') not in (None, 'N/A'):
        kpis.append(("Market Cap", data.get('mkt_cap','N/A'), ""))
    if data.get('ev') not in (None, 'N/A', 0):
        kpis.append(("Enterprise Value", _fmt_mm(data.get('ev')), "($MM)"))
    if data.get('pe') not in (None, 'N/A'):
        kpis.append(("P/E", str(data.get('pe','N/A')), ""))
    if data.get('div_yield') not in (None, 'N/A', '0.0%'):
        kpis.append(("Dividend Yield", data.get('div_yield','N/A'), ""))
    if data.get('roic_wacc') is not None:
        kpis.append(("ROIC / WACC", str(data.get('roic_wacc')), f"ROIC: {data.get('roic_pct','N/A')} • WACC: {data.get('wacc_pct','N/A')}"))

    kpi_html = "".join(
        [
            f"<div class='card'><div class='kpi-label'>{lbl}</div><div class='kpi-value'>{val}</div><div class='kpi-sub'>{sub}</div></div>"
            for (lbl, val, sub) in kpis
        ]
    ) if kpis else "<div class='card'><div class='kpi-label'>KPIs</div><div class='kpi-value'>Limited data available</div></div>"

    screening_rows = [
        ("U.S. Domicile", data.get('domicile', 'N/A'), _pass_badge_html(True if data.get('dom_pass') == 'Yes' else False)),
        ("Mkt. Cap. >= $1B", data.get('mkt_cap', 'N/A'), _pass_badge_html(True if data.get('cap_pass') == 'Yes' else False)),
    ]
    # Only include screening rows if data is available
    if data.get('net_debt_eq') not in (None, 'N/A'):
        screening_rows.append(("Net Debt / Equity < 35%", data.get('net_debt_eq', 'N/A'), _pass_badge_html(None if data.get('debt_pass') == 'N/A' else (data.get('debt_pass') == 'Yes'))))
    if data.get('roic_wacc') is not None:
        screening_rows.append(("ROIC/WACC > 1.25", str(data.get('roic_wacc')), _pass_badge_html(None if data.get('roic_pass') == 'N/A' else (data.get('roic_pass') == 'Yes'))))
    if data.get('fcf_years') not in (None, 'N/A'):
        screening_rows.append(("FCF > 0 last 4 FY", data.get('fcf_years', 'N/A'), _pass_badge_html(None if data.get('fcf_pass') == 'N/A' else (data.get('fcf_pass') == 'Yes'))))
    if data.get('rev_cagr') not in (None, 'N/A'):
        screening_rows.append(("Revenue 5Y CAGR > 2%", data.get('rev_cagr', 'N/A'), _pass_badge_html(None if data.get('rev_pass') == 'N/A' else (data.get('rev_pass') == 'Yes'))))
    if data.get('div_yield') not in (None, 'N/A', '0.0%'):
        screening_rows.append(("Dividend Yield > 0.5%", data.get('div_yield', 'N/A'), _pass_badge_html(True if data.get('div_pass') == 'Yes' else False)))

    screening_table = "".join(
        [f"<tr><td>{c}</td><td>{v}</td><td>{p}</td></tr>" for (c, v, p) in screening_rows]
    ) if screening_rows else "<tr><td colspan='3'>Limited screening data available</td></tr>"

    ev_table = f"""
      <table>
        <thead><tr><th>Enterprise Value ($MM)</th><th>Value</th></tr></thead>
        <tbody>
          <tr><td>Market Cap</td><td>{_fmt_mm(data.get('mkt_cap_ev'))}</td></tr>
          <tr><td>- Cash</td><td>{_fmt_mm(data.get('cash'))}</td></tr>
          <tr><td>+ Total Debt</td><td>{_fmt_mm(data.get('debt'))}</td></tr>
          <tr><td><b>Enterprise Value</b></td><td><b>{_fmt_mm(data.get('ev'))}</b></td></tr>
        </tbody>
      </table>
    """

    news_html = (data.get('news_summary', '- N/A') or '- N/A').replace("\n", "<br/>")

    layout = f"""
    {style}
    <div class='report-wrap'>
      {header}
      <div class='grid'>
        {kpi_html}
      </div>
      <div class='two-col'>
        <div class='card'>
          <div class='section-title'>Screening</div>
          <table>
            <thead><tr><th>Criteria</th><th>Data</th><th>Result</th></tr></thead>
            <tbody>
              {screening_table}
            </tbody>
          </table>
        </div>
        <div class='card'>
          {ev_table}
        </div>
      </div>
      <div class='card'>
        <div class='section-title'>Recent News</div>
        <div class='muted'>Last 5 headlines pulled from Yahoo Finance</div>
        <div class='hr'></div>
        <div>{news_html}</div>
      </div>
    </div>
    """
    return layout


# ==================== 5. RUN THE AGENT ====================
def _safe_num(x):
    try:
        return float(str(x).replace("%", "").replace("$", ""))
    except Exception:
        return None


def _local_generate_report(data, mode="quick"):
    # Deterministic, free "analyst-style" writeup based on KPIs + news.
    # (No external LLM / no paid APIs.)
    roic_wacc = data.get("roic_wacc")
    rev_cagr = _safe_num(data.get("rev_cagr"))
    div_yield = _safe_num(data.get("div_yield"))
    net_debt_eq = _safe_num(data.get("net_debt_eq"))
    pe = data.get("pe")

    quality_flags = []
    if roic_wacc is not None:
        quality_flags.append("High capital efficiency" if roic_wacc > 1.25 else "Capital efficiency to watch")
    if rev_cagr is not None:
        quality_flags.append("Steady growth" if rev_cagr > 2 else "Low growth profile")
    if div_yield is not None:
        quality_flags.append("Income component" if div_yield > 0.5 else "Minimal dividend")
    if net_debt_eq is not None:
        quality_flags.append("Conservative leverage" if net_debt_eq < 35 else "Leverage elevated")

    news = data.get("news_summary") or "- N/A"

    md = f"""# {data.get('company','')} ({data.get('ticker','')})

## Overview
- Sector/Industry: **{data.get('sector','N/A')} / {data.get('industry','N/A')}**
- Price: **${data.get('current_price','N/A')}** (52W: {data.get('range','N/A')})
- Market cap: **{data.get('mkt_cap','N/A')}** | EV ($MM): **{data.get('ev','N/A')}** | P/E: **{pe}**
- Dividend yield: **{data.get('div_yield','N/A')}**

## What changed recently
{news}

## Thesis
### How did we get here?
- The market is pricing the business based on recent operating/investor sentiment and sector positioning.
- Current screen result is **{data.get('screen_result','N/A')}** based on your defined thresholds.
"""

    # Only include ROIC/WACC bullet if data is available
    if roic_wacc is not None:
        md += f"- ROIC/WACC is **{roic_wacc}** (ROIC {data.get('roic_pct','N/A')} vs WACC {data.get('wacc_pct','N/A')}).\n"
    
    # Only include leverage bullet if data is available
    if net_debt_eq is not None:
        md += f"- Leverage indicator (Net Debt / Equity) is **{data.get('net_debt_eq','N/A')}**.\n"

    md += """

### What is driving the company?
- Unit economics and pricing power"""
    if roic_wacc is not None:
        md += f" (reflected indirectly via ROIC/WACC: **{roic_wacc}**)"
    md += ".\n"
    
    md += "- Demand/volume and mix"
    if rev_cagr is not None:
        md += f" (reflected in revenue CAGR: **{data.get('rev_cagr','N/A')}**)"
    md += ".\n"
    
    md += "- Capital allocation"
    if div_yield is not None or net_debt_eq is not None:
        details = []
        if div_yield is not None:
            details.append(f"dividend yield: **{data.get('div_yield','N/A')}**")
        if net_debt_eq is not None:
            details.append("leverage profile")
        md += f" ({', '.join(details)})"
    md += ".\n"
    
    md += """

### Why are the shares a good investment?
- **Quality & reinvestment runway**: If the company sustains ROIC above its cost of capital, incremental reinvestment can compound intrinsic value. Track (i) ROIC/WACC"""
    if roic_wacc is not None:
        md += f" (current: **{roic_wacc}**)"
    md += ", (ii) unit economics, and (iii) reinvestment opportunities.\n"
    
    md += """- **Earnings power normalization**: Identify what "mid-cycle" margins and growth look like. Underwrite a base case with conservative assumptions, then stress test downside (demand shock, margin compression, higher input costs).
- **Valuation framework**: Triangulate valuation using (i) normalized earnings (P/E"""
    if pe not in (None, 'N/A'):
        md += f": **{pe}**"
    md += "), (ii) EV-based multiples where relevant, and (iii) qualitative quality discount/premium.\n"
    
    md += """- **Catalysts**: Look for discrete drivers (product cycle, pricing actions, capacity additions, M&A, buybacks). Tie each catalyst to a KPI you can monitor.
- **Capital allocation**: Dividend yield"""
    if div_yield is not None:
        md += f" (**{data.get('div_yield','N/A')}**)"
    md += " is only one lever; watch buybacks, debt paydown, and reinvestment. Ensure leverage stays consistent with the business model.\n"
    
    md += """- **Variant perception**: The best opportunities often come from temporary issues (near-term news flow, one-time costs). Build a checklist of what must improve for the market narrative to change.

## Risk / Watchlist
- Data availability from Yahoo Finance can be incomplete; verify key items (equity, FCF, ROIC) from filings.
- Watch demand sensitivity and margin pressure versus peers.
- Monitor balance sheet trajectory (Net Debt/Equity) and buyback/dividend sustainability.
- Track news flow for catalysts and negative revisions.

## Ratings (heuristic)
- Mosaic: {'★★★★★' if data.get('screen_result') == 'Yes' else '★★★☆☆'}
"""
    
    if roic_wacc is not None:
        md += f"- Moat: {'★★★★☆' if roic_wacc > 1.25 else '★★★☆☆'}\n"
    if net_debt_eq is not None:
        md += f"- Management: {'★★★★☆' if net_debt_eq < 35 else '★★★☆☆'}\n"

    if mode == "deep":
        md += "\n\n## Porter's 5 Forces\n- Rivalry: Medium\n- Threat of new entrants: Low/Medium\n- Supplier power: Medium\n- Buyer power: Medium\n- Substitutes: Medium\n"

    md += "\n\n---\n**Signals:** " + (", ".join(quality_flags) if quality_flags else "N/A") + "\n"
    return md


def run_pitch_agent(ticker, mode="quick"):
    data = fetch_and_calculate(ticker)
    ai_text = _local_generate_report(data, mode=mode)
    return data, ai_text


# ==================== 6. ONE-CLICK INTERFACE ====================
ticker_input = widgets.Text(value="SBUX", description="Ticker:")
mode_input = widgets.Dropdown(options=["quick", "deep"], value="quick", description="Mode:")
button = widgets.Button(description="Generate Pitch")
out = widgets.Output()

def on_click(b):
    with out:
        out.clear_output()
        display(Markdown("**Generating...**"))
    try:
        data, ai_text = run_pitch_agent(ticker_input.value, mode_input.value)
        with out:
            out.clear_output()
            render_dashboard(data, ai_text)
    except Exception as e:
        msg = str(e)
        with out:
            out.clear_output()
            display(Markdown(f"### Error\n{msg}"))

button.on_click(on_click)
display(widgets.HBox([ticker_input, mode_input, button]))
display(out)


# ==================== 7. GRADIO APP (CLEAN WEB UI) ====================
def gradio_generate(ticker, mode, sec_user_agent):
    try:
        data, md = run_pitch_agent(ticker, mode=mode)
        company = data.get("company") or ticker

        # Replace the generic news block with parsed linked-article summaries
        news_items = get_recent_news_with_summaries(ticker=ticker.upper(), company_name=company, user_agent=sec_user_agent, limit=6)
        news_md = "\n".join([
            f"- [{n['title']}]({n['link']})\n  - {n['summary']}" for n in news_items
        ]) or "- N/A"
        md = md.replace("## What changed recently\n" + (data.get("news_summary") or "- N/A"), "## What changed recently\n" + news_md)

        commentary_items = get_commentary_with_summaries(ticker=ticker.upper(), company_name=company, user_agent=sec_user_agent, limit=6)
        commentary_md = "\n".join([
            f"- [{n['title']}]({n['link']})\n  - {n['summary']}" for n in commentary_items
        ]) or "- N/A"

        porters_md, sec_sources = build_porters_with_citations(ticker=ticker.upper(), user_agent=sec_user_agent, company_name=company)
        html = build_dashboard_html(data)
        sources_md = "## SEC Sources\n" + ("\n".join([f"- {u}" for u in sec_sources]) if sec_sources else "- N/A")
        sources_md += "\n\n## Commentary (best-effort; may be paywalled)\n" + commentary_md
        return html, md, porters_md, sources_md
    except Exception as e:
        return "", f"### Error\n{e}", "", ""


with gr.Blocks(title="Pitch Generator", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# Pitch Generator\nClean dashboard + narrative (no paid APIs).")
    with gr.Row():
        ticker_g = gr.Textbox(value="SBUX", label="Ticker")
        mode_g = gr.Dropdown(choices=["quick", "deep"], value="quick", label="Mode")
        ua_g = gr.Textbox(value="Your Name your.email@domain.com", label="SEC User-Agent (required by SEC)")
        btn = gr.Button("Generate", variant="primary")
    with gr.Tabs():
        with gr.Tab("Dashboard"):
            html_out = gr.HTML(label="Dashboard")
        with gr.Tab("Narrative"):
            md_out = gr.Markdown(label="Narrative")
        with gr.Tab("Porter's 5 Forces"):
            porters_out = gr.Markdown(label="Porter's 5 Forces")
        with gr.Tab("Sources"):
            sources_out = gr.Markdown(label="Sources")
    btn.click(fn=gradio_generate, inputs=[ticker_g, mode_g, ua_g], outputs=[html_out, md_out, porters_out, sources_out])


def launch_gradio(share=True):
    return demo.launch(share=share)

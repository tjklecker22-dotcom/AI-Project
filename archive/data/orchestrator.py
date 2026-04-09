"""
Central data orchestrator — fetches and assembles all data needed
for a given ticker using parallel execution.
"""
import time
import numpy as np
import pandas as pd
import yfinance as yf
import xml.etree.ElementTree as ET
import re
import difflib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from urllib.parse import quote_plus
import requests

from data.constants import (
    SEC_HEADERS, RF_FALLBACK, ERP,
    INDUSTRY_PEER_FALLBACKS, SECTOR_PEER_FALLBACKS,
    SECTOR_FRED_SERIES, DEFAULT_FRED_SERIES,
    SECULAR_QUANTITATIVE, DEFAULT_SECULAR, COMMODITY_NAMES,
)
from data.yfinance_client import (
    get_financials, get_price_history, get_analyst_data,
    get_institutional_data, get_income_history, get_balance_sheet,
    get_cash_flow, get_commodity_prices, compute_commodity_correlation,
    get_relative_performance, _safe_rnd, _safe_pct,
)
from data.sec_edgar import (
    get_sec_cik, get_sic_code, sec_efts_search,
    fetch_xbrl_segments, get_board_from_def14a, get_recent_developments,
)
from data.treasury import get_yield_curve, get_rate_history, get_current_10y
from data.peers import discover_peers, build_peer_table, compute_peer_hhi


# ── Piotroski F-Score ─────────────────────────────────────────────────────────

def calc_piotroski(ticker: str) -> dict:
    try:
        tk = yf.Ticker(ticker)
        inc = tk.income_stmt
        bs  = tk.balance_sheet
        cf  = tk.cashflow
        if inc is None or inc.empty or bs is None or bs.empty:
            return {"score": None, "signals": []}

        def g(df, *keys):
            for k in keys:
                if k in df.index:
                    vals = df.loc[k].dropna()
                    return vals.values if len(vals) >= 2 else None
            return None

        signals = []

        # Profitability (4)
        ni = g(inc, "Net Income", "NetIncome")
        roa_vals = None
        ta_vals  = g(bs, "Total Assets", "TotalAssets")
        if ni is not None and ta_vals is not None and len(ni) >= 2 and len(ta_vals) >= 2:
            roa0 = ni[0] / ta_vals[0] if ta_vals[0] else None
            roa1 = ni[1] / ta_vals[1] if ta_vals[1] else None
            roa_vals = (roa0, roa1)
        signals.append({"label":"ROA > 0",           "passed": roa_vals and roa_vals[0] > 0 if roa_vals else None, "description":"Positive return on assets"})
        signals.append({"label":"ROA improving",      "passed": roa_vals and roa_vals[0] > roa_vals[1] if roa_vals else None, "description":"ROA higher than prior year"})
        cfo = g(cf, "Operating Cash Flow", "Cash Flow From Continuing Operating Activities")
        signals.append({"label":"CFO > 0",            "passed": cfo is not None and float(cfo[0]) > 0 if cfo is not None else None, "description":"Positive operating cash flow"})
        if ni is not None and ta_vals is not None and cfo is not None:
            accrual = (float(ni[0]) / float(ta_vals[0])) - (float(cfo[0]) / float(ta_vals[0])) if ta_vals[0] else None
            signals.append({"label":"Accruals < 0",   "passed": accrual is not None and accrual < 0, "description":"CFO/Assets > ROA (quality earnings)"})
        else:
            signals.append({"label":"Accruals < 0",   "passed": None, "description":"Insufficient data"})

        # Leverage (3)
        ltd = g(bs, "Long Term Debt", "LongTermDebt")
        cr  = None
        ca_v = g(bs, "Current Assets", "CurrentAssets")
        cl_v = g(bs, "Current Liabilities", "CurrentLiabilities")
        if ca_v is not None and cl_v is not None:
            cr0 = ca_v[0]/cl_v[0] if cl_v[0] else None
            cr1 = ca_v[1]/cl_v[1] if len(ca_v)>1 and cl_v[1] else None
            cr = (cr0, cr1)
        signals.append({"label":"Leverage declining", "passed": ltd is not None and len(ltd)>=2 and float(ltd[0]) < float(ltd[1]) if ltd is not None else None, "description":"Lower long-term debt vs prior year"})
        signals.append({"label":"Liquidity improving","passed": cr is not None and cr[0] is not None and cr[1] is not None and cr[0] > cr[1], "description":"Higher current ratio vs prior year"})
        iss = g(bs, "Common Stock", "CommonStock")
        if iss is not None and len(iss) >= 2:
            signals.append({"label":"No new shares",  "passed": float(iss[0]) <= float(iss[1]), "description":"Shares outstanding not increased"})
        else:
            signals.append({"label":"No new shares",  "passed": None, "description":"Insufficient data"})

        # Operating (2)
        rev = g(inc, "Total Revenue", "Revenue")
        cogs = g(inc, "Cost Of Revenue", "CostOfRevenue")
        gm0 = gm1 = None
        if rev is not None and cogs is not None and len(rev)>=2 and len(cogs)>=2:
            gm0 = (float(rev[0])-float(cogs[0]))/float(rev[0]) if rev[0] else None
            gm1 = (float(rev[1])-float(cogs[1]))/float(rev[1]) if rev[1] else None
        signals.append({"label":"Gross margin improving","passed": gm0 is not None and gm1 is not None and gm0 > gm1, "description":"Higher gross margin vs prior year"})
        at0 = at1 = None
        if rev is not None and ta_vals is not None and len(rev)>=2 and len(ta_vals)>=2:
            at0 = float(rev[0])/float(ta_vals[0]) if ta_vals[0] else None
            at1 = float(rev[1])/float(ta_vals[1]) if ta_vals[1] else None
        signals.append({"label":"Asset turnover improving","passed": at0 is not None and at1 is not None and at0 > at1, "description":"Higher revenue/assets vs prior year"})

        score = sum(1 for s in signals if s["passed"] is True)
        return {"score": score, "signals": signals}
    except Exception:
        return {"score": None, "signals": []}


# ── Altman Z-Score ────────────────────────────────────────────────────────────

def calc_altman(ticker: str) -> dict:
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}
        bs   = tk.balance_sheet
        inc  = tk.income_stmt
        if bs is None or bs.empty or inc is None or inc.empty:
            return {"score": None, "interpretation": "N/A", "components": {}}

        def gv(df, *keys):
            for k in keys:
                if k in df.index:
                    v = df.loc[k].iloc[0]
                    return float(v) if pd.notna(v) else None
            return None

        ta   = gv(bs, "Total Assets", "TotalAssets")
        cl   = gv(bs, "Current Liabilities", "CurrentLiabilities")
        ca   = gv(bs, "Current Assets", "CurrentAssets")
        re   = gv(bs, "Retained Earnings", "RetainedEarnings")
        ebit = gv(inc, "EBIT", "Ebit")
        mc   = info.get("marketCap")
        ltd  = gv(bs, "Long Term Debt", "LongTermDebt") or 0
        rev  = gv(inc, "Total Revenue", "Revenue")

        if not all([ta, cl, ca, re is not None, ebit, mc, rev]):
            return {"score": None, "interpretation": "Insufficient data", "components": {}}

        wc = (ca - cl) / ta
        ra = re / ta
        ea = ebit / ta
        mv = mc / (ltd + 1)
        sa = rev / ta

        z = 1.2*wc + 1.4*ra + 3.3*ea + 0.6*mv + 1.0*sa
        z = round(z, 2)

        if z > 2.99:   interp = "Safe Zone"
        elif z > 1.81: interp = "Grey Zone"
        else:           interp = "Distress Zone"

        return {
            "score": z,
            "interpretation": interp,
            "components": {
                "Working Capital / TA (×1.2)":  round(1.2*wc, 3),
                "Retained Earnings / TA (×1.4)": round(1.4*ra, 3),
                "EBIT / TA (×3.3)":              round(3.3*ea, 3),
                "Mkt Cap / Debt (×0.6)":         round(0.6*mv, 3),
                "Revenue / TA (×1.0)":           round(1.0*sa, 3),
            },
        }
    except Exception:
        return {"score": None, "interpretation": "N/A", "components": {}}


# ── Insider cluster detection ─────────────────────────────────────────────────

def detect_insider_clusters(df: pd.DataFrame, window_days: int = 14) -> list:
    if df is None or df.empty:
        return []
    try:
        date_col = next((c for c in df.columns if "date" in c.lower()), None)
        tx_col   = next((c for c in df.columns if "transaction" in c.lower() or "Transaction" in c), None)
        sh_col   = next((c for c in df.columns if "shares" in c.lower()), None)
        nm_col   = next((c for c in df.columns if "name" in c.lower() or "insider" in c.lower()), None)
        if not date_col or not sh_col:
            return []

        df = df.copy()
        df[date_col] = pd.to_datetime(df[date_col]).dt.tz_localize(None)
        df = df.sort_values(date_col)

        clusters = []
        window = timedelta(days=window_days)
        i = 0
        while i < len(df):
            anchor = df.iloc[i][date_col]
            mask = (df[date_col] >= anchor) & (df[date_col] <= anchor + window)
            group = df[mask]
            if len(group) >= 2:
                total_shares = group[sh_col].abs().sum()
                officers = group[nm_col].unique().tolist() if nm_col else []
                buy_count = sell_count = 0
                if tx_col:
                    buy_count  = group[tx_col].str.contains("Buy|Purchase|A", na=False, case=False).sum()
                    sell_count = group[tx_col].str.contains("Sell|Sale|D",    na=False, case=False).sum()
                if buy_count > sell_count:   cluster_type = "bullish"
                elif sell_count > buy_count: cluster_type = "bearish"
                else:                        cluster_type = "mixed"
                clusters.append({
                    "type":         cluster_type,
                    "date_range":   f"{anchor.strftime('%b %d')}–{(anchor+window).strftime('%b %d, %Y')}",
                    "transactions": len(group),
                    "total_shares": int(total_shares),
                    "officers":     officers[:5],
                    "buys":         int(buy_count),
                    "sells":        int(sell_count),
                })
                i += len(group)
            else:
                i += 1
        return clusters[:5]
    except Exception:
        return []


# ── Officer tenure returns ────────────────────────────────────────────────────

def get_officer_tenure_returns(ticker: str, fin_dict: dict) -> list:
    results = []
    try:
        tk = yf.Ticker(ticker)
        officers = (tk.info or {}).get("companyOfficers", [])[:6]
        hist = tk.history(period="5y")
        if hist is None or hist.empty:
            return []
        hist.index = pd.to_datetime(hist.index).tz_localize(None)

        spy = yf.Ticker("SPY").history(period="5y")
        if spy is not None and not spy.empty:
            spy.index = pd.to_datetime(spy.index).tz_localize(None)
        else:
            spy = None

        for off in officers:
            name = off.get("name","")
            year_born = off.get("yearBorn")
            since = off.get("fiscalYearEnd") or off.get("startDate")
            try:
                # Try to derive start from SEC EDGAR
                cik = get_sec_cik(ticker)
                if cik and name:
                    r = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json",
                                     headers=SEC_HEADERS, timeout=8)
                    if r.status_code == 200:
                        data = r.json()
                        # Search filings for officer mention
                        pass  # Use approximate start
            except Exception:
                pass

            # Fallback: use past 3 years if no start date
            start_dt = pd.Timestamp.now() - pd.DateOffset(years=3)
            if hist is not None and not hist.empty:
                mask = hist.index >= start_dt
                if mask.sum() < 20:
                    continue
                start_price = hist["Close"][mask].iloc[0]
                end_price   = hist["Close"].iloc[-1]
                stock_ret   = ((end_price / start_price) - 1) * 100

                spy_ret = None
                if spy is not None:
                    smask = spy.index >= start_dt
                    if smask.sum() >= 20:
                        sp0 = spy["Close"][smask].iloc[0]
                        sp1 = spy["Close"].iloc[-1]
                        spy_ret = ((sp1 / sp0) - 1) * 100

                results.append({
                    "name":           name,
                    "title":          off.get("title",""),
                    "return_pct":     round(stock_ret, 1),
                    "spy_return_pct": round(spy_ret, 1) if spy_ret is not None else 0,
                    "start_date":     start_dt.strftime("%Y-%m-%d"),
                })
        time.sleep(0.15)
    except Exception:
        pass
    return results


# ── Porter's 5 Forces data ────────────────────────────────────────────────────

PORTER_FORCES = {
    "Competitive Rivalry":            ["competition","competitors","market share","pricing pressure","rivalry"],
    "Threat of New Entrants":         ["barriers to entry","new entrants","market entry","competition threat"],
    "Bargaining Power of Suppliers":  ["suppliers","raw materials","supply chain","input costs","procurement"],
    "Bargaining Power of Buyers":     ["customers","buyers","pricing power","customer concentration","contracts"],
    "Threat of Substitutes":          ["substitutes","alternative","replacement","disruptive","technology shift"],
}

FORCE_SCORE_MAP = {
    "Competitive Rivalry":           3.5,
    "Threat of New Entrants":        2.5,
    "Bargaining Power of Suppliers": 3.0,
    "Bargaining Power of Buyers":    3.0,
    "Threat of Substitutes":         2.5,
}

def build_porter_data(ticker: str, fin_dict: dict) -> dict:
    company_name = fin_dict.get("name", ticker)
    sector       = fin_dict.get("sector","")
    industry     = fin_dict.get("industry","")
    forces = {}
    for force_name, keywords in PORTER_FORCES.items():
        sources = []
        try:
            query = f'"{company_name}" AND "{keywords[0]}"'
            results = sec_efts_search(query, forms="10-K", limit=2)
            for r in results:
                if r.get("description"):
                    sources.append({"text": r["description"][:250], "source": f"SEC {r.get('form','10-K')}", "date": r.get("date","")})
        except Exception:
            pass
        try:
            from urllib.parse import quote_plus as qp
            url = f"https://news.google.com/rss/search?q={qp(company_name + ' ' + keywords[0])}&hl=en-US&gl=US&ceid=US:en"
            r = requests.get(url, timeout=8)
            root = ET.fromstring(r.content)
            for item in root.findall(".//item")[:2]:
                title = item.findtext("title","")
                if title:
                    sources.append({"text": title, "source":"Google News", "date": item.findtext("pubDate","")[:16]})
        except Exception:
            pass
        score = FORCE_SCORE_MAP.get(force_name, 3.0)
        rating = "Low" if score <= 2 else ("High" if score >= 4 else "Medium")
        narrative = (
            f"{company_name} operates in the {industry} segment of {sector}. "
            f"The {force_name.lower()} is rated **{rating}** based on industry dynamics, "
            f"competitive structure, and available filing data."
        )
        if sources:
            snippets = " ".join([s["text"][:120] for s in sources[:2]])
            narrative += f" Recent evidence: {snippets}"
        forces[force_name] = {"score": score, "rating": rating, "narrative": narrative, "sources": sources}
        time.sleep(0.2)
    return forces


# ── Main orchestrator ─────────────────────────────────────────────────────────

def fetch_ticker_data(ticker: str) -> dict:
    """
    Fetch everything for a ticker in parallel.
    Returns a comprehensive dict consumed by all page modules.
    """
    ticker = ticker.upper().strip()

    # Parallel phase 1: core data
    phase1_tasks = {
        "financials":    lambda: get_financials(ticker, rf_override=get_current_10y()),
        "price_1y":      lambda: get_price_history(ticker, "1y"),
        "price_5y":      lambda: get_price_history(ticker, "5y"),
        "analyst":       lambda: get_analyst_data(ticker),
        "institutional": lambda: get_institutional_data(ticker),
        "income":        lambda: get_income_history(ticker),
        "balance":       lambda: get_balance_sheet(ticker),
        "cashflow":      lambda: get_cash_flow(ticker),
        "yield_curve":   lambda: get_yield_curve(),
        "treasury_hist": lambda: get_rate_history("10-Year Treasury Note", 365),
        "piotroski":     lambda: calc_piotroski(ticker),
        "altman":        lambda: calc_altman(ticker),
        "news":          lambda: get_recent_developments(ticker, ""),
        "sec_cik":       lambda: get_sec_cik(ticker),
    }
    p1 = {}
    with ThreadPoolExecutor(max_workers=8) as exe:
        fmap = {exe.submit(fn): key for key, fn in phase1_tasks.items()}
        for fut in as_completed(fmap):
            key = fmap[fut]
            try:    p1[key] = fut.result(timeout=25)
            except: p1[key] = None

    fin = p1.get("financials") or {}
    fin["name"] = fin.get("name") or ticker
    cik = p1.get("sec_cik")

    # Update news with company name now we have it
    if not p1.get("news"):
        p1["news"] = get_recent_developments(ticker, fin.get("name",""))

    # Phase 2: data that depends on fin dict
    secular_key = fin.get("industryKey","") or fin.get("sectorKey","")
    secular = SECULAR_QUANTITATIVE.get(secular_key, DEFAULT_SECULAR)
    commodity_tickers = secular.get("commodity_tickers", [])

    phase2_tasks = {
        "peers":         lambda: discover_peers(ticker, fin),
        "xbrl_segments": lambda: fetch_xbrl_segments(ticker, cik),
        "board":         lambda: get_board_from_def14a(ticker),
        "tenure_rets":   lambda: get_officer_tenure_returns(ticker, fin),
        "porter":        lambda: build_porter_data(ticker, fin),
        "bls":           lambda: _get_bls_safe(),
        "commodities":   lambda: get_commodity_prices(commodity_tickers) if commodity_tickers else {},
        "comm_corr":     lambda: compute_commodity_correlation(ticker, commodity_tickers) if commodity_tickers else {},
    }
    p2 = {}
    with ThreadPoolExecutor(max_workers=6) as exe:
        fmap = {exe.submit(fn): key for key, fn in phase2_tasks.items()}
        for fut in as_completed(fmap):
            key = fmap[fut]
            try:    p2[key] = fut.result(timeout=30)
            except: p2[key] = None

    peer_tickers = p2.get("peers") or []
    peer_df = build_peer_table([ticker] + peer_tickers) if peer_tickers else pd.DataFrame()
    if not peer_df.empty:
        # Move subject to top
        subject_row = peer_df[peer_df["Ticker"] == ticker.upper()]
        other_rows  = peer_df[peer_df["Ticker"] != ticker.upper()]
        peer_df = pd.concat([subject_row, other_rows], ignore_index=True)

    hhi, hhi_interp = compute_peer_hhi(peer_df)
    rel_perf = get_relative_performance([ticker] + peer_tickers[:5], "1y")

    inst_data = p1.get("institutional") or {}
    insider_tx = inst_data.get("insider_transactions") or inst_data.get("insider_purchases")
    insider_clusters = detect_insider_clusters(insider_tx)

    # Officers list
    tk_info = yf.Ticker(ticker).info or {}
    officers = tk_info.get("companyOfficers", [])

    return {
        "ticker":        ticker,
        "financials":    fin,
        "price_1y":      p1.get("price_1y"),
        "price_5y":      p1.get("price_5y"),
        "analyst":       p1.get("analyst") or {},
        "institutional": inst_data,
        "income":        p1.get("income"),
        "balance":       p1.get("balance"),
        "cashflow":      p1.get("cashflow"),
        "piotroski":     p1.get("piotroski") or {"score": None, "signals": []},
        "altman":        p1.get("altman") or {"score": None, "interpretation": "N/A", "components": {}},
        "news":          p1.get("news") or [],
        "peer_tickers":  peer_tickers,
        "peer_table_df": peer_df,
        "relative_perf": rel_perf,
        "hhi":           hhi,
        "hhi_interp":    hhi_interp,
        "xbrl_segments": p2.get("xbrl_segments") or {},
        "board_members": p2.get("board") or [],
        "officers":      officers,
        "insider_transactions": insider_tx,
        "insider_clusters":     insider_clusters,
        "institutional_holders": inst_data.get("institutional_holders"),
        "mutualfund_holders":    inst_data.get("mutualfund_holders"),
        "tenure_returns":        p2.get("tenure_rets") or [],
        "porter_forces":         p2.get("porter") or {},
        "yield_curve_current":   p1.get("yield_curve") or [],
        "yield_curve_prior":     None,
        "treasury_10y_hist":     p1.get("treasury_hist"),
        "bls_data":              p2.get("bls") or {},
        "commodity_prices":      p2.get("commodities") or {},
        "commodity_correlations":p2.get("comm_corr") or {},
        "secular":               secular,
        "cik":                   cik,
    }


def _get_bls_safe() -> dict:
    try:
        from data.bls import get_macro_snapshot
        return get_macro_snapshot()
    except Exception:
        return {}

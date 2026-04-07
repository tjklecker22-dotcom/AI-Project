"""All yfinance data fetching — parallel with ThreadPoolExecutor."""
import time
import numpy as np
import pandas as pd
import yfinance as yf
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

from data.constants import RF_FALLBACK, ERP


def _safe_rnd(val, d=1):
    try:
        return round(float(val), d) if val is not None and not (isinstance(val, float) and np.isnan(val)) else None
    except Exception:
        return None


def _safe_pct(val, mult=100):
    try:
        v = float(val) * mult
        return round(v, 2) if not np.isnan(v) else None
    except Exception:
        return None


def _fmt_large_num(val):
    if val is None:
        return "N/A"
    try:
        v = float(val)
        if abs(v) >= 1e12: return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:  return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:  return f"${v/1e6:.2f}M"
        return f"${v:,.0f}"
    except Exception:
        return "N/A"


def get_financials(ticker: str, rf_override: float = None) -> dict:
    tk = yf.Ticker(ticker)
    info = tk.info or {}

    rf = rf_override if rf_override else RF_FALLBACK
    beta = info.get("beta")
    cost_eq = rf + (beta if beta else 1.0) * ERP

    market_cap = info.get("marketCap")
    fcf = info.get("freeCashflow")
    total_debt = info.get("totalDebt")
    total_cash = info.get("totalCash")
    ebitda = info.get("ebitda")
    net_debt = (total_debt - total_cash) if (total_debt is not None and total_cash is not None) else None
    fcf_yield = (fcf / market_cap) if (fcf and market_cap and market_cap > 0) else None
    net_debt_ebitda = (net_debt / ebitda) if (net_debt is not None and ebitda and ebitda > 0) else None

    roic = None
    try:
        inc = tk.income_stmt
        bs  = tk.balance_sheet
        if inc is not None and not inc.empty and bs is not None and not bs.empty:
            ebit_val = None
            for lbl in ("EBIT", "Ebit"):
                if lbl in inc.index:
                    ebit_val = inc.loc[lbl].iloc[0]; break
            if ebit_val is not None and pd.notna(ebit_val):
                nopat = float(ebit_val) * 0.79
                ta = cl_val = None
                for lbl in ("Total Assets", "TotalAssets"):
                    if lbl in bs.index: ta = float(bs.loc[lbl].iloc[0]); break
                for lbl in ("Current Liabilities", "CurrentLiabilities"):
                    if lbl in bs.index: cl_val = float(bs.loc[lbl].iloc[0]); break
                if ta and cl_val and (ta - cl_val) > 0:
                    roic = nopat / (ta - cl_val)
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
        "website": info.get("website", ""),
        "employees": info.get("fullTimeEmployees"),
        "country": info.get("country", ""),
        "beta": beta, "wacc": cost_eq, "rf": rf, "cost_eq": cost_eq,
        "market_cap": market_cap,
        "pe": info.get("trailingPE"),
        "fwd_pe": info.get("forwardPE"),
        "price": info.get("currentPrice") or info.get("regularMarketPrice"),
        "52w_high": info.get("fiftyTwoWeekHigh"),
        "52w_low":  info.get("fiftyTwoWeekLow"),
        "div_yield": info.get("dividendYield"),
        "revenue": info.get("totalRevenue"),
        "rev_growth": info.get("revenueGrowth"),
        "gross_margin": info.get("grossMargins"),
        "op_margin": info.get("operatingMargins"),
        "profit_margin": info.get("profitMargins"),
        "fcf": fcf, "fcf_yield": fcf_yield,
        "total_debt": total_debt, "total_cash": total_cash, "net_debt": net_debt,
        "eps_ttm": info.get("trailingEps"),
        "eps_fwd": info.get("forwardEps"),
        "roic": roic,
        "recommendation": info.get("recommendationKey", "N/A"),
        "roe": info.get("returnOnEquity"),
        "debt_equity": info.get("debtToEquity"),
        "ev_ebitda": info.get("enterpriseToEbitda"),
        "ebitda": ebitda,
        "net_debt_ebitda": net_debt_ebitda,
        "short_pct_float": info.get("shortPercentOfFloat"),
        "shares_short": info.get("sharesShort"),
        "short_ratio": info.get("shortRatio"),
        "float_shares": info.get("floatShares"),
    }


def get_price_history(ticker: str, period: str = "1y") -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).history(period=period)
        if df is not None and not df.empty:
            df.index = pd.to_datetime(df.index).tz_localize(None)
        return df
    except Exception:
        return pd.DataFrame()


def get_analyst_data(ticker: str) -> dict:
    tk = yf.Ticker(ticker)
    result = {}
    for attr in ("analyst_price_targets", "upgrades_downgrades",
                 "recommendations_summary", "earnings_estimate",
                 "revenue_estimate", "eps_trend", "eps_revisions",
                 "earnings_dates", "calendar"):
        try:
            val = getattr(tk, attr)
            result[attr] = val
        except Exception:
            result[attr] = None
    return result


def get_institutional_data(ticker: str) -> dict:
    tk = yf.Ticker(ticker)
    result = {}
    for attr in ("institutional_holders", "mutualfund_holders",
                 "insider_purchases", "insider_roster_holders",
                 "insider_transactions"):
        try:
            val = getattr(tk, attr)
            result[attr] = val
        except Exception:
            result[attr] = None
    return result


def get_income_history(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).income_stmt
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


def get_balance_sheet(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).balance_sheet
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


def get_cash_flow(ticker: str) -> pd.DataFrame:
    try:
        df = yf.Ticker(ticker).cashflow
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


def get_commodity_prices(symbols: list) -> dict:
    results = {}
    from data.constants import COMMODITY_NAMES
    for sym in symbols:
        try:
            hist = yf.Ticker(sym).history(period="5d")
            if hist is not None and not hist.empty:
                results[sym] = {"name": COMMODITY_NAMES.get(sym, sym), "price": float(hist["Close"].iloc[-1])}
        except Exception:
            pass
    return results


def compute_commodity_correlation(ticker: str, commodity_tickers: list) -> dict:
    if not commodity_tickers:
        return {}
    results = {}
    try:
        stock_hist = yf.Ticker(ticker).history(period="1y")
        if stock_hist is None or stock_hist.empty:
            return {}
        stock_ret = stock_hist["Close"].pct_change().dropna()
        for sym in commodity_tickers[:3]:
            try:
                comm_hist = yf.Ticker(sym).history(period="1y")
                if comm_hist is None or comm_hist.empty:
                    continue
                comm_ret = comm_hist["Close"].pct_change().dropna()
                n = min(len(stock_ret), len(comm_ret))
                if n < 20:
                    continue
                corr = float(np.corrcoef(stock_ret.values[:n], comm_ret.values[:n])[0, 1])
                results[sym] = corr
            except Exception:
                pass
    except Exception:
        pass
    return results


def get_relative_performance(tickers: list, period: str = "1y") -> pd.DataFrame:
    frames = {}
    for t in tickers[:10]:
        try:
            hist = yf.Ticker(t).history(period=period)
            if hist is not None and not hist.empty and len(hist) > 1:
                prices = hist["Close"]
                frames[t.upper()] = (prices / prices.iloc[0]) * 100
            time.sleep(0.1)
        except Exception:
            pass
    if frames:
        df = pd.DataFrame(frames)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        return df
    return pd.DataFrame()


def fetch_all_data_parallel(ticker: str) -> dict:
    """Fetch all data concurrently. ~12-15s vs ~60s sequential."""
    tasks = {
        "financials":    lambda: get_financials(ticker),
        "price_1y":      lambda: get_price_history(ticker, "1y"),
        "price_5y":      lambda: get_price_history(ticker, "5y"),
        "analyst":       lambda: get_analyst_data(ticker),
        "institutional": lambda: get_institutional_data(ticker),
        "income":        lambda: get_income_history(ticker),
        "balance":       lambda: get_balance_sheet(ticker),
        "cashflow":      lambda: get_cash_flow(ticker),
    }
    results = {}
    with ThreadPoolExecutor(max_workers=8) as exe:
        fmap = {exe.submit(fn): key for key, fn in tasks.items()}
        for fut in as_completed(fmap):
            key = fmap[fut]
            try:
                results[key] = fut.result(timeout=25)
            except Exception:
                results[key] = None
    return results

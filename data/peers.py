"""Peer discovery: SEC EDGAR EFTS + yfinance scoring + TF-IDF similarity."""
import time
import numpy as np
import yfinance as yf
from data.constants import INDUSTRY_PEER_FALLBACKS, SECTOR_PEER_FALLBACKS
from data.sec_edgar import get_sec_cik, get_sic_code

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_OK = True
except ImportError:
    SKLEARN_OK = False

import difflib


def _tfidf_similarity(text_a: str, text_b: str) -> float:
    if not text_a or not text_b:
        return 0.0
    if SKLEARN_OK:
        try:
            vect = TfidfVectorizer(max_features=200, stop_words="english")
            mat = vect.fit_transform([text_a[:800], text_b[:800]])
            return float(cosine_similarity(mat[0], mat[1])[0][0])
        except Exception:
            pass
    return difflib.SequenceMatcher(None, text_a[:500], text_b[:500]).ratio()


def discover_peers(ticker: str, fin_dict: dict) -> list:
    """
    Multi-signal peer discovery:
      1. Industry / sector fallback lists
      2. SIC code match (SEC EDGAR)
      3. Market cap proximity
      4. TF-IDF description similarity
    Returns up to 12 peer tickers ranked by composite score.
    """
    industry_key = fin_dict.get("industryKey", "")
    sector       = fin_dict.get("sector", "")
    description  = fin_dict.get("description", "")
    subject_mc   = fin_dict.get("market_cap")
    subject_sic  = get_sic_code(ticker)

    # Build candidate pool
    candidate_pool: set[str] = set()
    for p in INDUSTRY_PEER_FALLBACKS.get(industry_key, []):
        candidate_pool.add(p.upper())
    for p in SECTOR_PEER_FALLBACKS.get(sector, []):
        candidate_pool.add(p.upper())
    candidate_pool.discard(ticker.upper())

    if not candidate_pool:
        return []

    # Cheap pre-score (no API calls)
    def cheap_score(c):
        s = 0
        if industry_key and c in [p.upper() for p in INDUSTRY_PEER_FALLBACKS.get(industry_key, [])]:
            s += 4
        if sector and c in [p.upper() for p in SECTOR_PEER_FALLBACKS.get(sector, [])]:
            s += 1
        return s

    sorted_pool = sorted(candidate_pool, key=cheap_score, reverse=True)
    top_20 = sorted_pool[:20]

    # Full score for top 20
    final_scores: dict[str, float] = {}
    for candidate in top_20:
        score = cheap_score(candidate)
        try:
            c_info = yf.Ticker(candidate).info or {}
            c_industry_key = c_info.get("industryKey", "")
            c_sector        = c_info.get("sector", "")
            c_mc            = c_info.get("marketCap")
            c_desc          = c_info.get("longBusinessSummary", "")

            if industry_key and c_industry_key == industry_key:
                score += 4
            if sector and c_sector == sector:
                score += 1

            # SIC code match
            c_sic = get_sic_code(candidate)
            if subject_sic and c_sic:
                ss, cs = str(subject_sic), str(c_sic)
                if len(ss) >= 3 and ss[:3] == cs[:3]:
                    score += 4
                elif len(ss) >= 2 and ss[:2] == cs[:2]:
                    score += 3

            # Market cap proximity
            if subject_mc and c_mc and subject_mc > 0 and c_mc > 0:
                ratio = c_mc / subject_mc
                if 0.25 <= ratio <= 4.0:
                    score += 3
                elif 0.1 <= ratio <= 10.0:
                    score += 1

            # TF-IDF similarity
            sim = _tfidf_similarity(description, c_desc)
            if sim > 0.5:
                score += 3
            elif sim > 0.25:
                score += 2
            elif sim > 0.1:
                score += 1

            final_scores[candidate] = score
            time.sleep(0.1)
        except Exception:
            final_scores[candidate] = score

    # Add remaining with cheap scores
    for c in sorted_pool[20:]:
        if c not in final_scores:
            final_scores[c] = cheap_score(c)

    ranked = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)
    return [c for c, _ in ranked[:12]]


def build_peer_table(tickers: list) -> "pd.DataFrame":
    import pandas as pd
    from data.yfinance_client import _safe_rnd, _safe_pct
    rows = []
    for t in tickers[:15]:
        try:
            info = yf.Ticker(t).info or {}
            mc = info.get("marketCap")
            rows.append({
                "Ticker":        t.upper(),
                "Company":       info.get("shortName") or info.get("longName") or t,
                "Mkt Cap ($B)":  round(mc / 1e9, 2) if mc else None,
                "P/E TTM":       _safe_rnd(info.get("trailingPE")),
                "Fwd P/E":       _safe_rnd(info.get("forwardPE")),
                "EV/EBITDA":     _safe_rnd(info.get("enterpriseToEbitda")),
                "Rev Growth %":  _safe_pct(info.get("revenueGrowth")),
                "Gross Margin %":_safe_pct(info.get("grossMargins")),
                "Op Margin %":   _safe_pct(info.get("operatingMargins")),
                "ROE %":         _safe_pct(info.get("returnOnEquity")),
                "Div Yield %":   _safe_pct(info.get("dividendYield")),
                "Beta":          _safe_rnd(info.get("beta")),
                "D/E":           _safe_rnd(info.get("debtToEquity"), 2),
                "Mkt Cap Raw":   mc or 0,
                "EV/EBITDA Raw": info.get("enterpriseToEbitda"),
                "Rev Growth Raw":info.get("revenueGrowth"),
                "Sector":        info.get("sector",""),
            })
            time.sleep(0.1)
        except Exception:
            rows.append({"Ticker": t.upper(), "Company": t})
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def compute_peer_hhi(peer_df: "pd.DataFrame") -> tuple[int | None, str]:
    if peer_df is None or peer_df.empty:
        return None, "N/A"
    try:
        mcs = peer_df["Mkt Cap ($B)"].dropna()
        if len(mcs) < 2:
            return None, "N/A"
        total = mcs.sum()
        if total <= 0:
            return None, "N/A"
        shares = mcs / total
        hhi = int((shares ** 2).sum() * 10000)
        if hhi > 2500:   interp = "Highly Concentrated"
        elif hhi > 1500: interp = "Moderately Concentrated"
        else:            interp = "Competitive"
        return hhi, interp
    except Exception:
        return None, "N/A"

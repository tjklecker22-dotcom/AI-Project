"""SEC EDGAR data: CIK lookup, EFTS search, XBRL, DEF 14A, SIC codes."""
import re
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from data.constants import SEC_HEADERS


def get_sec_cik(ticker: str) -> str | None:
    try:
        r = requests.get("https://www.sec.gov/files/company_tickers.json",
                         headers=SEC_HEADERS, timeout=10)
        for entry in r.json().values():
            if str(entry.get("ticker", "")).upper() == ticker.upper():
                return str(entry["cik_str"]).zfill(10)
    except Exception:
        pass
    return None


def get_sic_code(ticker: str) -> int | None:
    try:
        cik = get_sec_cik(ticker)
        if not cik:
            return None
        r = requests.get(f"https://data.sec.gov/submissions/CIK{cik}.json",
                         headers=SEC_HEADERS, timeout=10)
        if r.status_code == 200:
            return r.json().get("sic")
    except Exception:
        pass
    return None


def sec_efts_search(query: str, forms: str = "10-K,10-Q", limit: int = 5) -> list:
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=365)).strftime("%Y-%m-%d")
        r = requests.get(
            "https://efts.sec.gov/LATEST/search-index",
            params={"q": query, "dateRange": "custom", "startdt": start,
                    "enddt": today, "forms": forms},
            headers=SEC_HEADERS, timeout=12,
        )
        if r.status_code == 200:
            hits = r.json().get("hits", {}).get("hits", [])
            return [{
                "company": h["_source"].get("display_names", [""])[0] if h["_source"].get("display_names") else "",
                "form": h["_source"].get("form_type", ""),
                "date": h["_source"].get("file_date", ""),
                "description": h["_source"].get("display_description", ""),
                "accession": h["_source"].get("accession_no", ""),
            } for h in hits[:limit]]
    except Exception:
        pass
    return []


def fetch_xbrl_segments(ticker: str, cik: str = None) -> dict:
    if not cik:
        cik = get_sec_cik(ticker)
    if not cik:
        return {}
    try:
        r = requests.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
                         headers=SEC_HEADERS, timeout=15)
        if r.status_code != 200:
            return {}
        data = r.json()
        us_gaap = data.get("facts", {}).get("us-gaap", {})
        revenue_concepts = [
            "RevenueFromContractWithCustomerExcludingAssessedTax",
            "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax",
        ]
        for concept in revenue_concepts:
            if concept not in us_gaap:
                continue
            units = us_gaap[concept].get("units", {})
            usd_data = units.get("USD", [])
            segmented = [e for e in usd_data
                         if e.get("segment") and e.get("form") == "10-K" and e.get("val")]
            if not segmented:
                continue
            # Get most recent year
            segmented.sort(key=lambda x: x.get("end", ""), reverse=True)
            cutoff = segmented[0].get("end", "")[:4]
            recent = [e for e in segmented if e.get("end", "")[:4] == cutoff]
            if recent:
                result = {}
                for e in recent:
                    seg_name = e.get("segment", {})
                    if isinstance(seg_name, dict):
                        seg_name = seg_name.get("value", str(seg_name))
                    result[str(seg_name)] = float(e["val"])
                return result
    except Exception:
        pass
    return {}


def get_board_from_def14a(ticker: str) -> list:
    try:
        cik = get_sec_cik(ticker)
        if not cik:
            return []
        r = requests.get(
            f"https://data.sec.gov/submissions/CIK{cik}.json",
            headers=SEC_HEADERS, timeout=10,
        )
        if r.status_code != 200:
            return []
        filings = r.json().get("filings", {}).get("recent", {})
        forms = filings.get("form", [])
        accessions = filings.get("accessionNumber", [])
        docs = filings.get("primaryDocument", [])
        dates = filings.get("filingDate", [])

        def14a_idx = next(
            (i for i, f in enumerate(forms) if f in ("DEF 14A", "DEF14A")), None
        )
        if def14a_idx is None:
            return []

        acc = accessions[def14a_idx].replace("-", "")
        doc = docs[def14a_idx]
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc}/{doc}"
        pr = requests.get(url, headers=SEC_HEADERS, timeout=15)
        text = pr.text

        # Extract director names and compensation from proxy
        directors = []
        name_pattern = re.compile(
            r'(?:Director|Board Member|Independent Director)[^<]*?([A-Z][a-z]+ [A-Z][a-z]+)',
            re.IGNORECASE,
        )
        for m in name_pattern.finditer(text):
            name = m.group(1).strip()
            if name not in [d.get("name") for d in directors]:
                directors.append({"name": name, "source": "DEF 14A", "date": dates[def14a_idx]})
        return directors[:10]
    except Exception:
        return []


def get_recent_developments(ticker: str, company_name: str) -> list:
    import time
    from urllib.parse import quote_plus
    items = []
    # Google News RSS
    try:
        url = f"https://news.google.com/rss/search?q={quote_plus(company_name + ' earnings results')}&hl=en-US&gl=US&ceid=US:en"
        r = requests.get(url, timeout=8)
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:5]:
            items.append({
                "text": item.findtext("title", ""),
                "link": item.findtext("link", ""),
                "source": item.findtext("source", "Google News"),
                "date": item.findtext("pubDate", "")[:16],
            })
    except Exception:
        pass
    # SEC EDGAR recent filings
    try:
        results = sec_efts_search(f'"{company_name}"', forms="8-K,10-Q", limit=3)
        for r in results:
            if r.get("description"):
                items.append({
                    "text": r["description"][:200],
                    "source": f"SEC {r.get('form','')}",
                    "date": r.get("date",""),
                    "link": "",
                })
    except Exception:
        pass
    return items[:8]

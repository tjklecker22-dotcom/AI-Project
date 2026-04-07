"""U.S. Treasury.gov API — yield curve, rates. Zero API key required."""
import requests
import pandas as pd
from datetime import datetime, timedelta

BASE = "https://api.fiscaldata.treasury.gov/services/api/v1"


def get_yield_curve() -> list:
    """Current yield curve — list of {tenor, rate}."""
    TENOR_MAP = {
        "3-Month Treasury Bill": "3M",
        "6-Month Treasury Bill": "6M",
        "1-Year Treasury Note": "1Y",
        "2-Year Treasury Note": "2Y",
        "5-Year Treasury Note": "5Y",
        "10-Year Treasury Note": "10Y",
        "20-Year Treasury Bond": "20Y",
        "30-Year Treasury Bond": "30Y",
    }
    TENOR_ORDER = ["3M","6M","1Y","2Y","5Y","10Y","20Y","30Y"]
    try:
        r = requests.get(
            f"{BASE}/accounting/od/avg_interest_rates",
            params={
                "fields": "record_date,security_desc,avg_interest_rate_amt",
                "filter": "security_type_desc:eq:Marketable",
                "sort": "-record_date",
                "page[size]": "60",
            },
            timeout=12,
        )
        rows = r.json().get("data", [])
        latest_date = rows[0]["record_date"] if rows else None
        result = {}
        for row in rows:
            if row["record_date"] != latest_date:
                break
            tenor = TENOR_MAP.get(row["security_desc"])
            if tenor:
                try:
                    result[tenor] = float(row["avg_interest_rate_amt"])
                except Exception:
                    pass
        ordered = [(t, result[t]) for t in TENOR_ORDER if t in result]
        return ordered
    except Exception:
        return []


def get_rate_history(security_desc: str = "10-Year Treasury Note", days: int = 365) -> pd.DataFrame:
    """Historical rate series for a given tenor."""
    try:
        r = requests.get(
            f"{BASE}/accounting/od/avg_interest_rates",
            params={
                "fields": "record_date,avg_interest_rate_amt",
                "filter": f"security_desc:eq:{security_desc},security_type_desc:eq:Marketable",
                "sort": "-record_date",
                "page[size]": str(days),
            },
            timeout=12,
        )
        rows = r.json().get("data", [])
        if not rows:
            return pd.DataFrame()
        df = pd.DataFrame(rows)
        df["record_date"] = pd.to_datetime(df["record_date"])
        df["rate"] = pd.to_numeric(df["avg_interest_rate_amt"], errors="coerce")
        df = df[["record_date","rate"]].dropna().sort_values("record_date")
        return df.set_index("record_date")
    except Exception:
        return pd.DataFrame()


def get_current_10y() -> float | None:
    """Return the current 10Y treasury rate."""
    curve = get_yield_curve()
    for tenor, rate in curve:
        if tenor == "10Y":
            return rate / 100.0  # convert pct to decimal
    return None

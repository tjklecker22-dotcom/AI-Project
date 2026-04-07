"""BLS API v1 — no key required, 25 calls/day, up to 20 series per call."""
import requests
import pandas as pd

BLS_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"

SERIES = {
    "CPI_ALL":       ("CUUR0000SA0",   "CPI-U All Items"),
    "CPI_ENERGY":    ("CUUR0000SA0E",  "CPI Energy"),
    "CPI_FOOD":      ("CUUR0000SAF1",  "CPI Food"),
    "UNEMPLOYMENT":  ("LNS14000000",   "Unemployment Rate (%)"),
    "NONFARM":       ("CES0000000001", "Nonfarm Payrolls (000s)"),
    "PPI_CHEMICALS": ("PCU325325",     "PPI Chemicals"),
    "PPI_OIL_GAS":   ("PCU211211",     "PPI Oil & Gas Extraction"),
}


def get_series(series_ids: list[str], start_year: str = None, end_year: str = None) -> dict:
    """Fetch multiple BLS series. Returns {series_id: pd.DataFrame}."""
    if not start_year:
        from datetime import datetime
        start_year = str(datetime.now().year - 5)
    if not end_year:
        from datetime import datetime
        end_year = str(datetime.now().year)
    try:
        payload = {"seriesid": series_ids, "startyear": start_year, "endyear": end_year}
        r = requests.post(BLS_URL, json=payload,
                          headers={"Content-Type": "application/json"}, timeout=15)
        results = {}
        for series in r.json().get("Results", {}).get("series", []):
            sid = series["seriesID"]
            rows = []
            for d in series.get("data", []):
                try:
                    # BLS month codes M01–M12, M13 = annual
                    period = d["period"]
                    if not period.startswith("M") or period == "M13":
                        continue
                    month = int(period[1:])
                    date_str = f"{d['year']}-{month:02d}-01"
                    rows.append({"date": pd.to_datetime(date_str), "value": float(d["value"])})
                except Exception:
                    pass
            if rows:
                df = pd.DataFrame(rows).sort_values("date").set_index("date")
                results[sid] = df
        return results
    except Exception:
        return {}


def get_macro_snapshot() -> dict:
    """Returns latest values for key macro series."""
    ids = [v[0] for v in SERIES.values()]
    data = get_series(ids)
    snapshot = {}
    for key, (sid, label) in SERIES.items():
        df = data.get(sid)
        if df is not None and not df.empty:
            latest = float(df["value"].iloc[-1])
            prior_yoy = float(df["value"].iloc[-13]) if len(df) > 12 else None
            snapshot[key] = {
                "label": label,
                "value": latest,
                "yoy_delta": (latest - prior_yoy) if prior_yoy is not None else None,
                "series": df,
            }
    return snapshot

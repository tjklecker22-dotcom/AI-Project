"""Management page — officers, insider activity, institutional holders, board."""
from __future__ import annotations

import pandas as pd
from dash import dcc, html
from datetime import datetime, date

from components.cards import (
    badge,
    badge_row,
    card,
    empty_state,
    fmt_large,
    kpi_grid,
    kpi_stat,
    section_header,
)
from components.charts import insider_timeline_chart, tenure_return_chart
from components.tables import simple_table
from theme import (
    BG_BORDER,
    BG_RAISED,
    BG_SURFACE,
    DOWN,
    ORANGE,
    TEAL,
    TEXT_MUTED,
    TEXT_SEC,
    UP,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _calc_tenure(since) -> str:
    """Return human-readable tenure string from a year int, date, or ISO string."""
    if since is None:
        return "N/A"
    try:
        if isinstance(since, (int, float)):
            years = datetime.now().year - int(since)
        else:
            start = pd.to_datetime(since)
            if hasattr(start, "tzinfo") and start.tzinfo:
                start = start.tz_localize(None)
            delta = datetime.now() - start.to_pydatetime()
            years = delta.days / 365.25
        if years < 1:
            months = int(years * 12)
            return f"{months}mo"
        return f"{years:.1f}yr"
    except Exception:
        return "N/A"


def _fmt_pay(pay) -> str:
    """Format executive compensation."""
    if pay is None:
        return "N/A"
    try:
        v = float(pay)
        if v == 0:
            return "N/A"
        return fmt_large(v)
    except Exception:
        return "N/A"


def _officer_card(officer: dict) -> html.Div:
    """Single officer card in the 3-column grid."""
    name = officer.get("name") or "—"
    title = officer.get("title") or "—"
    age = officer.get("age")
    since = officer.get("since")
    pay = officer.get("pay")

    age_str = str(int(age)) if age is not None else "N/A"
    tenure_str = _calc_tenure(since)
    pay_str = _fmt_pay(pay)

    return html.Div(
        className="card",
        style={"padding": "14px 16px", "minHeight": "120px"},
        children=[
            html.Div(
                name,
                style={
                    "fontWeight": "600",
                    "fontSize": "13px",
                    "color": "#E6EDF3",
                    "fontFamily": "Inter, sans-serif",
                    "marginBottom": "4px",
                },
            ),
            html.Div(
                title,
                style={
                    "fontSize": "11px",
                    "color": ORANGE,
                    "fontFamily": "Inter, sans-serif",
                    "marginBottom": "8px",
                    "lineHeight": "1.4",
                },
            ),
            html.Div(
                style={"display": "flex", "gap": "8px", "flexWrap": "wrap"},
                children=[
                    html.Span(
                        f"Age {age_str}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                    html.Span(
                        "·",
                        style={"color": TEXT_MUTED},
                    ),
                    html.Span(
                        f"Tenure {tenure_str}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                    html.Span(
                        "·",
                        style={"color": TEXT_MUTED},
                    ),
                    html.Span(
                        f"Pay {pay_str}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                ],
            ),
        ],
    )


def _cluster_card(cluster: dict) -> html.Div:
    """Render a single insider cluster detection card."""
    cluster_type: str = cluster.get("type", "")
    date_range: str = cluster.get("date_range", "")
    total_shares = cluster.get("total_shares", 0)
    officers: list = cluster.get("officers") or []
    tx_count: int = cluster.get("transactions", 0)

    is_buy = "buy" in cluster_type.lower()
    is_sell = "sell" in cluster_type.lower()

    type_label = "Buy Cluster" if is_buy else ("Sell Cluster" if is_sell else cluster_type)
    accent = UP if is_buy else (DOWN if is_sell else TEAL)
    badge_variant = "green" if is_buy else ("red" if is_sell else "teal")
    css_class = "cluster-bullish" if is_buy else ("cluster-bearish" if is_sell else "cluster-mixed")

    shares_str = f"{int(total_shares):,}" if total_shares else "N/A"
    officers_str = ", ".join(officers[:4]) if officers else "N/A"

    return html.Div(
        className=f"card {css_class}",
        style={
            "borderLeft": f"3px solid {accent}",
            "padding": "12px 16px",
            "marginBottom": "8px",
        },
        children=[
            html.Div(
                style={"display": "flex", "alignItems": "center",
                       "gap": "8px", "marginBottom": "6px"},
                children=[
                    badge(type_label, badge_variant),
                    html.Span(
                        date_range,
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                ],
            ),
            html.Div(
                style={"display": "grid",
                       "gridTemplateColumns": "1fr 1fr",
                       "gap": "4px 16px"},
                children=[
                    html.Span(
                        f"Transactions: {tx_count}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                    html.Span(
                        f"Total shares: {shares_str}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif"},
                    ),
                    html.Span(
                        f"Officers: {officers_str}",
                        style={"fontSize": "11px", "color": TEXT_SEC,
                               "fontFamily": "Inter, sans-serif",
                               "gridColumn": "1 / -1"},
                    ),
                ],
            ),
        ],
    )


def _insider_tx_rows(df: pd.DataFrame, limit: int = 30) -> list[dict]:
    """Normalise insider transactions DataFrame to simple_table rows."""
    if df is None or df.empty:
        return []

    df = df.copy()

    # Map common column name variants
    col_map = {}
    for c in df.columns:
        cl = c.lower()
        if "date" in cl and "Date" not in col_map:
            col_map["Date"] = c
        elif "name" in cl and "filer" not in cl and "Name" not in col_map:
            col_map["Name"] = c
        elif ("title" in cl or "position" in cl) and "Title" not in col_map:
            col_map["Title"] = c
        elif ("transaction" in cl or "type" in cl or "form" in cl) and "Transaction" not in col_map:
            col_map["Transaction"] = c
        elif "shares" in cl and "Shares" not in col_map:
            col_map["Shares"] = c
        elif ("value" in cl or "amount" in cl) and "Value" not in col_map:
            col_map["Value"] = c

    rows = []
    for _, row in df.tail(limit).iterrows():
        tx_type = str(row.get(col_map.get("Transaction", ""), "—"))

        date_val = row.get(col_map.get("Date", ""), "")
        try:
            date_str = pd.to_datetime(date_val).strftime("%Y-%m-%d")
        except Exception:
            date_str = str(date_val)[:10] if date_val else "—"

        shares_val = row.get(col_map.get("Shares", ""), None)
        try:
            shares_str = f"{int(float(shares_val)):,}"
        except Exception:
            shares_str = str(shares_val) if shares_val is not None else "—"

        value_val = row.get(col_map.get("Value", ""), None)
        try:
            value_str = fmt_large(float(value_val))
        except Exception:
            value_str = str(value_val) if value_val is not None else "—"

        rows.append({
            "Date": date_str,
            "Name": str(row.get(col_map.get("Name", ""), "—")),
            "Title": str(row.get(col_map.get("Title", ""), "—"))[:40],
            "Transaction": tx_type,
            "Shares": shares_str,
            "Value": value_str,
        })

    return rows


def _holders_rows(df: pd.DataFrame, limit: int = 10) -> list[dict]:
    """Normalise institutional/mutual fund holders DataFrame."""
    if df is None or df.empty:
        return []

    df = df.copy().head(limit)
    rows = []
    for _, row in df.iterrows():
        # Find holder name col
        name_col = next(
            (c for c in df.columns if "holder" in c.lower() or "name" in c.lower()), None
        )
        shares_col = next(
            (c for c in df.columns if "shares" in c.lower()), None
        )
        value_col = next(
            (c for c in df.columns if "value" in c.lower()), None
        )
        pct_col = next(
            (c for c in df.columns
             if "pct" in c.lower() or "percent" in c.lower() or "%" in c), None
        )

        name_val = str(row[name_col]) if name_col else "—"
        shares_val = row[shares_col] if shares_col else None
        value_val = row[value_col] if value_col else None
        pct_val = row[pct_col] if pct_col else None

        try:
            shares_str = f"{int(float(shares_val)):,}"
        except Exception:
            shares_str = "—"

        try:
            val_str = fmt_large(float(value_val))
        except Exception:
            val_str = "—"

        try:
            pct_str = f"{float(pct_val)*100:.2f}%" if float(pct_val) < 1 else f"{float(pct_val):.2f}%"
        except Exception:
            pct_str = "—"

        rows.append({
            "Holder": name_val,
            "Shares": shares_str,
            "Value": val_str,
            "% Out": pct_str,
        })

    return rows


# ── main layout builder ───────────────────────────────────────────────────────

def build_management_layout(ticker: str, fin_dict, data: dict) -> html.Div:
    """
    Build the management tab layout.

    Parameters
    ----------
    ticker : str
        Subject company ticker.
    fin_dict : object
        Financial data object (unused directly here, kept for API consistency).
    data : dict
        Keys: officers, board_members, insider_transactions, insider_clusters,
              institutional_holders, mutualfund_holders, tenure_returns, price_1y
    """
    officers: list = data.get("officers") or []
    board_members: list = data.get("board_members") or []
    insider_transactions: pd.DataFrame = data.get("insider_transactions")
    insider_clusters: list = data.get("insider_clusters") or []
    institutional_holders: pd.DataFrame = data.get("institutional_holders")
    mutualfund_holders: pd.DataFrame = data.get("mutualfund_holders")
    tenure_returns: list = data.get("tenure_returns") or []
    price_1y: pd.DataFrame = data.get("price_1y")

    # ── 1. Executive Officers ─────────────────────────────────────────────────
    if officers:
        officer_cards = [_officer_card(o) for o in officers]
        officers_grid = html.Div(
            style={
                "display": "grid",
                "gridTemplateColumns": "repeat(3, 1fr)",
                "gap": "12px",
            },
            children=officer_cards,
        )
        officers_content = officers_grid
    else:
        officers_content = empty_state("No executive officer data available.")

    # ── 2. Officer Tenure vs SPY Return ──────────────────────────────────────
    if tenure_returns:
        tenure_fig = tenure_return_chart(tenure_returns)
        tenure_content = dcc.Graph(
            figure=tenure_fig,
            config={"displayModeBar": False},
            style={"height": "280px"},
        )
        tenure_section = [
            section_header("Officer Tenure vs SPY Return"),
            card(
                title="Stock return since officer hire date vs SPY benchmark",
                children=tenure_content,
            ),
        ]
    else:
        tenure_section = []

    # ── 3. Insider Activity ───────────────────────────────────────────────────
    has_transactions = (
        insider_transactions is not None
        and not (hasattr(insider_transactions, "empty") and insider_transactions.empty)
    )

    timeline_fig = insider_timeline_chart(
        insider_transactions if has_transactions else None,
        price_df=price_1y,
    )
    insider_chart = dcc.Graph(
        figure=timeline_fig,
        config={"displayModeBar": False},
        style={"height": "280px"},
    )

    # Cluster cards
    if insider_clusters:
        cluster_cards = [_cluster_card(c) for c in insider_clusters]
        clusters_div = html.Div(
            style={"marginTop": "12px"},
            children=cluster_cards,
        )
    else:
        clusters_div = html.Div()

    # ── 4. Insider Transactions table ────────────────────────────────────────
    tx_rows = _insider_tx_rows(insider_transactions, limit=30)
    if tx_rows:
        insider_table = simple_table(
            tx_rows,
            table_id=f"insider-tx-{ticker}",
            height=400,
        )
    else:
        insider_table = empty_state("No insider transaction data available.")

    # ── 5. Institutional Holders ──────────────────────────────────────────────
    inst_rows = _holders_rows(institutional_holders, limit=10)
    mf_rows = _holders_rows(mutualfund_holders, limit=10)

    inst_table_el = (
        simple_table(inst_rows, table_id=f"inst-holders-{ticker}", height=360)
        if inst_rows
        else empty_state("No institutional holder data.")
    )
    mf_table_el = (
        simple_table(mf_rows, table_id=f"mf-holders-{ticker}", height=360)
        if mf_rows
        else empty_state("No mutual fund holder data.")
    )

    holders_two_col = html.Div(
        style={
            "display": "grid",
            "gridTemplateColumns": "1fr 1fr",
            "gap": "16px",
        },
        children=[
            card(title="Top Institutional Holders", children=inst_table_el),
            card(title="Top Mutual Fund Holders", children=mf_table_el),
        ],
    )

    # ── 6. Board of Directors ─────────────────────────────────────────────────
    board_section: list = []
    if board_members:
        board_rows = []
        for member in board_members:
            name = member.get("name") or "—"
            source = member.get("source") or ""
            date_val = member.get("date") or ""
            try:
                date_str = pd.to_datetime(date_val).strftime("%Y-%m-%d") if date_val else "—"
            except Exception:
                date_str = str(date_val)[:10] if date_val else "—"

            board_rows.append({
                "Name": name,
                "Source": source,
                "Date": date_str,
            })

        board_table = simple_table(
            board_rows,
            table_id=f"board-{ticker}",
            height=max(120, 48 + len(board_rows) * 42),
        )

        board_section = [
            html.Div(style={"marginTop": "24px"}),
            section_header("Board of Directors", source="DEF 14A · SEC EDGAR"),
            card(title="Directors on record", children=board_table),
        ]

    # ── Assemble layout ───────────────────────────────────────────────────────
    return html.Div(
        className="page-content",
        children=[
            # ── Officers ────────────────────────────────────────────────────
            section_header("Executive Officers", source="yfinance · SEC EDGAR"),
            card(
                title=f"{ticker.upper()} — Named Executive Officers",
                children=officers_content,
            ),

            # ── Tenure vs SPY (conditional) ──────────────────────────────────
            *([html.Div(style={"marginTop": "24px"})] + tenure_section
              if tenure_section else []),

            # ── Insider Activity ─────────────────────────────────────────────
            html.Div(style={"marginTop": "24px"}),
            section_header("Insider Activity"),
            card(
                title="Insider transactions overlaid on price",
                children=html.Div(children=[
                    insider_chart,
                    clusters_div,
                ]),
            ),

            # ── Insider Transactions table ────────────────────────────────────
            html.Div(style={"marginTop": "24px"}),
            section_header("Insider Transactions", source="SEC EDGAR"),
            card(
                title=f"Last {min(30, len(tx_rows))} transactions",
                children=insider_table,
            ),

            # ── Institutional Holders ─────────────────────────────────────────
            html.Div(style={"marginTop": "24px"}),
            section_header("Institutional Holders", source="yfinance"),
            holders_two_col,

            # ── Board of Directors (conditional) ─────────────────────────────
            *board_section,
        ],
    )

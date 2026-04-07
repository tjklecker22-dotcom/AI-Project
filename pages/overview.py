"""Overview page — company snapshot, price chart, analyst targets, news."""
from __future__ import annotations

import pandas as pd
from datetime import datetime, date
from dash import html, dcc

from theme import (
    ORANGE, TEAL, UP, DOWN, TEXT_SEC, TEXT_MUTED,
    BG_SURFACE, BG_RAISED, BG_BORDER,
)
from components.cards import (
    section_header, card, kpi_stat, kpi_grid,
    badge, badge_row, news_item, empty_state,
    fmt_large, fmt_pct, delta_dir,
)
from components.charts import (
    candlestick_chart,
    price_target_gauge,
    earnings_surprise_chart,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _safe(d: dict, key, default=None):
    """Safely retrieve a value from a dict."""
    if d is None:
        return default
    return d.get(key, default)


def _fmt_num(val, decimals: int = 2, suffix: str = "") -> str:
    if val is None:
        return "N/A"
    try:
        return f"{float(val):.{decimals}f}{suffix}"
    except Exception:
        return "N/A"


def _recommendation_badge(rec: str | None) -> html.Div:
    if not rec:
        return html.Div()
    rec_lower = rec.lower()
    if "strong buy" in rec_lower or "strongbuy" in rec_lower:
        variant = "green"
    elif "buy" in rec_lower:
        variant = "green"
    elif "sell" in rec_lower:
        variant = "red"
    elif "underperform" in rec_lower or "underweight" in rec_lower:
        variant = "red"
    else:
        variant = "muted"
    return html.Div(
        [badge(f"Consensus: {rec.title()}", variant)],
        style={"marginTop": "8px", "textAlign": "center"},
    )


def _upgrade_downgrade_feed(df: pd.DataFrame | None) -> html.Div:
    """Render last 15 analyst rating changes as styled rows."""
    if df is None or (hasattr(df, "empty") and df.empty):
        return empty_state("No analyst rating changes available.")

    try:
        rows = df.tail(15).copy()
        # Normalise column names to lower
        rows.columns = [c.lower().strip() for c in rows.columns]

        # Identify action/type column
        action_col = next(
            (c for c in rows.columns if c in ("action", "tograde", "gradechange", "type")),
            None,
        )
        firm_col = next(
            (c for c in rows.columns if c in ("firm", "firmname", "analyst", "tograde")),
            None,
        )
        from_col = next((c for c in rows.columns if "from" in c), None)
        to_col = next(
            (c for c in rows.columns if c in ("tograde", "to", "newgrade")),
            None,
        )

        items = []
        for idx, row in rows.iloc[::-1].iterrows():
            action_raw = str(row.get(action_col, "") if action_col else "").strip()
            action_lower = action_raw.lower()

            if "upgrade" in action_lower:
                dot_color = UP
                label = "Upgrade"
            elif "downgrade" in action_lower:
                dot_color = DOWN
                label = "Downgrade"
            else:
                dot_color = TEXT_MUTED
                label = action_raw or "Maintain"

            firm = str(row.get(firm_col, "") if firm_col else "").strip() or "Unknown"
            from_grade = str(row.get(from_col, "") if from_col else "").strip()
            to_grade = str(row.get(to_col, "") if to_col else "").strip()

            detail_parts = [firm]
            if from_grade and to_grade and from_grade != to_grade:
                detail_parts.append(f"{from_grade} → {to_grade}")
            elif to_grade:
                detail_parts.append(to_grade)

            # Date
            try:
                ts = idx if isinstance(idx, (str, datetime, date)) else None
                date_str = pd.Timestamp(ts).strftime("%b %d, %Y") if ts else ""
            except Exception:
                date_str = ""

            items.append(
                html.Div(
                    className="news-item",
                    children=[
                        html.Div(
                            className="news-dot",
                            style={"backgroundColor": dot_color},
                        ),
                        html.Div([
                            html.Div(
                                f"{label} — {' · '.join(detail_parts)}",
                                style={
                                    "fontSize": "12px",
                                    "color": dot_color,
                                    "fontFamily": "Inter, sans-serif",
                                    "fontWeight": "500",
                                },
                            ),
                            html.Div(
                                date_str,
                                style={"fontSize": "11px", "color": TEXT_MUTED,
                                       "fontFamily": "Inter, sans-serif"},
                            ),
                        ]),
                    ],
                )
            )

        return html.Div(items, style={"maxHeight": "340px", "overflowY": "auto"})

    except Exception as exc:
        return empty_state(f"Could not render rating changes: {exc}")


def _next_earnings_countdown(calendar: dict | None) -> html.Div:
    """Show days until next earnings from calendar dict."""
    if not calendar:
        return empty_state("Next earnings date unavailable.")

    # yfinance calendar dict typically has 'Earnings Date' key
    try:
        raw = None
        for key in ("Earnings Date", "earningsDate", "earnings_date"):
            val = calendar.get(key)
            if val is not None:
                raw = val
                break

        if raw is None:
            return empty_state("Next earnings date unavailable.")

        # raw may be a list or Timestamp
        if isinstance(raw, (list, tuple)) and len(raw) > 0:
            raw = raw[0]

        next_date = pd.Timestamp(raw)
        if next_date.tzinfo:
            next_date = next_date.tz_localize(None)

        today = pd.Timestamp(datetime.today().date())
        delta = (next_date - today).days

        if delta < 0:
            msg = f"Last earnings: {next_date.strftime('%b %d, %Y')} ({abs(delta)}d ago)"
            color = TEXT_MUTED
        elif delta == 0:
            msg = "Earnings today!"
            color = ORANGE
        elif delta <= 14:
            msg = f"Earnings in {delta} day{'s' if delta != 1 else ''} · {next_date.strftime('%b %d, %Y')}"
            color = ORANGE
        else:
            msg = f"Next earnings in {delta} days · {next_date.strftime('%b %d, %Y')}"
            color = TEXT_SEC

        return html.Div(
            msg,
            style={
                "fontSize": "14px",
                "color": color,
                "fontFamily": "Inter, sans-serif",
                "padding": "12px 16px",
                "background": BG_RAISED,
                "borderRadius": "6px",
                "border": f"1px solid {BG_BORDER}",
                "fontWeight": "500",
            },
        )

    except Exception:
        return empty_state("Next earnings date unavailable.")


def _short_kpis(fin: dict) -> html.Div:
    short_pct = _safe(fin, "short_pct_float")
    short_ratio = _safe(fin, "short_ratio")

    pct_val = f"{float(short_pct)*100:.1f}%" if short_pct is not None else "N/A"
    ratio_val = f"{float(short_ratio):.1f}x" if short_ratio is not None else "N/A"

    return kpi_grid([
        kpi_stat("Short % Float", pct_val,
                 tooltip="Shares sold short as % of float"),
        kpi_stat("Short Ratio (Days)", ratio_val,
                 tooltip="Days to cover short interest at avg volume"),
    ])


# ── main layout ───────────────────────────────────────────────────────────────

def build_overview_layout(ticker: str, data: dict) -> html.Div:
    """Return the full Overview page layout."""
    fin: dict = data.get("financials") or {}
    price_df: pd.DataFrame = data.get("price_1y")
    analyst: dict = data.get("analyst") or {}
    news_list: list = data.get("news") or []

    price_targets: dict = analyst.get("analyst_price_targets") or {}
    upgrades_df: pd.DataFrame | None = analyst.get("upgrades_downgrades")
    earnings_dates_df: pd.DataFrame | None = analyst.get("earnings_dates")
    calendar: dict | None = analyst.get("calendar")
    rec_summary: pd.DataFrame | None = analyst.get("recommendations_summary")

    # ── 1. KPI grid ───────────────────────────────────────────────────────────
    price_val = _safe(fin, "price")
    market_cap_val = _safe(fin, "market_cap")
    pe_val = _safe(fin, "pe")
    fwd_pe_val = _safe(fin, "fwd_pe")
    rev_growth_val = _safe(fin, "rev_growth")
    ev_ebitda_val = _safe(fin, "ev_ebitda")
    fcf_yield_val = _safe(fin, "fcf_yield")
    beta_val = _safe(fin, "beta")

    hi52 = _safe(fin, "52w_high")
    lo52 = _safe(fin, "52w_low")
    price_52w_pos = None
    if price_val and hi52 and lo52:
        try:
            rng = float(hi52) - float(lo52)
            if rng > 0:
                price_52w_pos = (float(price_val) - float(lo52)) / rng
        except Exception:
            pass

    kpi_items = [
        kpi_stat(
            "Price",
            f"${float(price_val):.2f}" if price_val is not None else "N/A",
            delta=f"52w: ${float(lo52):.0f}–${float(hi52):.0f}" if hi52 and lo52 else None,
            tooltip="Last close price",
        ),
        kpi_stat(
            "Market Cap",
            fmt_large(market_cap_val),
            tooltip="Market capitalisation",
        ),
        kpi_stat(
            "P/E TTM",
            _fmt_num(pe_val, 1, "x"),
            delta_dir=delta_dir(-1) if pe_val and float(pe_val) > 30 else "flat",
            tooltip="Trailing twelve months price-to-earnings",
        ),
        kpi_stat(
            "Fwd P/E",
            _fmt_num(fwd_pe_val, 1, "x"),
            tooltip="Forward price-to-earnings (NTM consensus)",
        ),
        kpi_stat(
            "Revenue Growth",
            fmt_pct(rev_growth_val),
            delta_dir=delta_dir(rev_growth_val),
            tooltip="YoY revenue growth",
        ),
        kpi_stat(
            "EV/EBITDA",
            _fmt_num(ev_ebitda_val, 1, "x"),
            tooltip="Enterprise value / EBITDA",
        ),
        kpi_stat(
            "FCF Yield",
            fmt_pct(fcf_yield_val),
            delta_dir=delta_dir(fcf_yield_val),
            tooltip="Free cash flow yield (FCF / Market Cap)",
        ),
        kpi_stat(
            "Beta",
            _fmt_num(beta_val, 2),
            delta_dir="up" if beta_val and float(beta_val) > 1 else "flat",
            tooltip="3-year monthly beta vs S&P 500",
        ),
    ]

    # ── 2. Badge row ──────────────────────────────────────────────────────────
    sector = _safe(fin, "sector") or ""
    industry = _safe(fin, "industry") or ""
    badges = []
    if sector:
        badges.append((sector, "orange"))
    if industry:
        badges.append((industry, "muted"))

    # ── 3. Business description ───────────────────────────────────────────────
    description = _safe(fin, "description") or ""

    # ── 4. Candlestick chart ──────────────────────────────────────────────────
    candle_fig = candlestick_chart(price_df, ticker=ticker,
                                   earnings_dates=earnings_dates_df)

    # ── 5. Price target + upgrades/downgrades ─────────────────────────────────
    gauge_fig = price_target_gauge(price_targets)
    rec_badge = _recommendation_badge(_safe(fin, "recommendation"))

    # ── 6. Earnings surprise ──────────────────────────────────────────────────
    surprise_fig = earnings_surprise_chart(earnings_dates_df)

    # ── 7. Next earnings countdown ────────────────────────────────────────────
    countdown_el = _next_earnings_countdown(calendar)

    # ── 8. Short interest ─────────────────────────────────────────────────────
    short_el = _short_kpis(fin)

    # ── 9. News feed ──────────────────────────────────────────────────────────
    news_els = [
        news_item(
            title=n.get("text", ""),
            link=n.get("link", ""),
            source=n.get("source", ""),
            date=n.get("date", ""),
        )
        for n in news_list
    ] if news_list else [empty_state("No recent news available.")]

    # ── Assemble ──────────────────────────────────────────────────────────────
    return html.Div(
        style={"fontFamily": "Inter, sans-serif"},
        children=[

            # ── KPI grid ──────────────────────────────────────────────────────
            section_header(f"{_safe(fin, 'name') or ticker} — Snapshot", source="yfinance"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=html.Div([
                    kpi_grid(kpi_items),
                    badge_row(badges) if badges else html.Div(),
                ]),
                style={"minHeight": "60px"},
            ),

            # ── Business description ──────────────────────────────────────────
            section_header("Business Description"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=card(
                    title="",
                    children=html.P(
                        description or "No description available.",
                        style={
                            "fontSize": "13px",
                            "color": TEXT_SEC,
                            "lineHeight": "1.7",
                            "margin": "0",
                            "fontFamily": "Inter, sans-serif",
                        },
                    ),
                ) if description else empty_state("No business description available."),
                style={"minHeight": "60px"},
            ),

            # ── Price chart ───────────────────────────────────────────────────
            section_header("Price Chart (1Y)", source="yfinance"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=dcc.Graph(
                    figure=candle_fig,
                    config={"displayModeBar": False},
                    style={"height": "420px"},
                ),
                style={"minHeight": "420px"},
            ),

            # ── Analyst targets + upgrades ────────────────────────────────────
            section_header("Analyst Coverage"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=html.Div(
                    style={"display": "grid", "gridTemplateColumns": "1fr 1fr",
                           "gap": "16px", "alignItems": "start"},
                    children=[
                        # Left — gauge
                        html.Div([
                            card(
                                title="Price Target",
                                children=[
                                    dcc.Graph(
                                        figure=gauge_fig,
                                        config={"displayModeBar": False},
                                        style={"height": "180px"},
                                    ),
                                    rec_badge,
                                ],
                            ),
                        ]),
                        # Right — rating changes
                        html.Div([
                            card(
                                title="Recent Rating Changes",
                                children=_upgrade_downgrade_feed(upgrades_df),
                            ),
                        ]),
                    ],
                ),
                style={"minHeight": "220px"},
            ),

            # ── Earnings surprise ─────────────────────────────────────────────
            section_header("Earnings Surprise History"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=(
                    dcc.Graph(
                        figure=surprise_fig,
                        config={"displayModeBar": False},
                        style={"height": "200px"},
                    )
                    if earnings_dates_df is not None and not earnings_dates_df.empty
                    else empty_state("No earnings surprise data available.")
                ),
                style={"minHeight": "200px"},
            ),

            # ── Next earnings countdown ───────────────────────────────────────
            section_header("Earnings Calendar"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=countdown_el,
                style={"minHeight": "48px"},
            ),

            # ── Short interest ────────────────────────────────────────────────
            section_header("Short Interest"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=short_el,
                style={"minHeight": "60px"},
            ),

            # ── News feed ─────────────────────────────────────────────────────
            section_header("Recent News", source="yfinance"),
            dcc.Loading(
                type="circle",
                color=ORANGE,
                children=html.Div(
                    news_els,
                    style={"maxHeight": "480px", "overflowY": "auto"},
                ),
                style={"minHeight": "80px"},
            ),

        ],
    )

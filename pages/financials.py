"""Financials page — income, balance, cashflow, estimates, Piotroski, Altman."""
from __future__ import annotations

import pandas as pd
from dash import html, dcc

from theme import (
    ORANGE, TEAL, UP, DOWN, TEXT_SEC, TEXT_MUTED,
    BG_SURFACE, BG_RAISED, BG_BORDER,
)
from components.cards import (
    section_header, card, kpi_stat, kpi_grid,
    badge, badge_row, score_row, empty_state,
    fmt_large, fmt_pct, delta_dir,
)
from components.charts import bar_with_yoy, margin_waterfall
from components.tables import financial_table, simple_table


# ── helpers ───────────────────────────────────────────────────────────────────

def _safe(d: dict, key, default=None):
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


def _fmt_pct_raw(val, decimals: int = 1) -> str:
    """Value already in percent form (e.g. 45.3 not 0.453)."""
    if val is None:
        return "N/A"
    try:
        return f"{float(val):.{decimals}f}%"
    except Exception:
        return "N/A"


def _extract_row(df: pd.DataFrame, keywords: list[str]) -> tuple[list, list]:
    """Return (labels, values) for the first matching row in a financial DataFrame.

    Searches index values (case-insensitive) for any keyword in *keywords*.
    Columns are assumed to be year labels; values are floats.
    """
    if df is None or df.empty:
        return [], []
    idx_lower = [str(i).lower() for i in df.index]
    for kw in keywords:
        for pos, label in enumerate(idx_lower):
            if kw.lower() in label:
                row = df.iloc[pos]
                labels = [str(c) for c in row.index]
                values = []
                for v in row.values:
                    try:
                        values.append(float(v))
                    except Exception:
                        values.append(None)
                return labels, values
    return [], []


def _df_is_empty(df) -> bool:
    if df is None:
        return True
    if isinstance(df, pd.DataFrame):
        return df.empty
    return True


# ── estimate tables ───────────────────────────────────────────────────────────

def _estimate_table(df: pd.DataFrame, table_id: str, beat_col: str | None = None) -> html.Div:
    """Render an analyst estimate DataFrame as a styled AG Grid table."""
    if _df_is_empty(df):
        return empty_state("No estimate data available.")

    try:
        reset = df.reset_index()
        # Attempt beat/miss colour coding on numeric columns
        records = []
        for _, row in reset.iterrows():
            rec = {}
            for col in reset.columns:
                val = row[col]
                # Keep raw value; formatting done by AG Grid
                rec[str(col)] = val
            records.append(rec)
        return simple_table(records, table_id=table_id, height=min(360, 48 + len(records) * 42))
    except Exception as exc:
        return empty_state(f"Could not render estimates: {exc}")


# ── EPS revision scorecard ────────────────────────────────────────────────────

def _eps_revision_scorecard(df: pd.DataFrame | None) -> html.Div:
    if _df_is_empty(df):
        return empty_state("No EPS revision data available.")

    try:
        df = df.copy()
        df.columns = [str(c).lower().strip() for c in df.columns]
        df.index = [str(i).lower().strip() for i in df.index]

        # Count up vs down revisions across all cells
        up_count = 0
        dn_count = 0
        for col in df.columns:
            if "up" in col:
                up_count += int(df[col].sum() or 0)
            elif "down" in col:
                dn_count += int(df[col].sum() or 0)

        # Fallback: try to read epsstrongup / epsup / epsdown / epsstrongdown rows
        for idx_label in df.index:
            row_vals = df.loc[idx_label]
            try:
                total = int(row_vals.sum())
            except Exception:
                total = 0
            if "up" in idx_label:
                up_count += total
            elif "down" in idx_label:
                dn_count += total

        total_revisions = up_count + dn_count
        net = up_count - dn_count

        if total_revisions == 0:
            # Show table as-is
            return financial_table(df.reset_index(), table_id="eps-rev-tbl")

        net_color = UP if net >= 0 else DOWN
        net_label = f"+{net}" if net >= 0 else str(net)

        summary = html.Div(
            style={"display": "flex", "gap": "16px", "flexWrap": "wrap",
                   "marginBottom": "12px", "alignItems": "center"},
            children=[
                badge(f"▲ {up_count} Up", "green"),
                badge(f"▼ {dn_count} Down", "red"),
                html.Span(
                    f"Net: {net_label}",
                    style={"fontSize": "13px", "color": net_color,
                           "fontFamily": "Inter, sans-serif", "fontWeight": "600"},
                ),
            ],
        )
        return html.Div([summary, financial_table(df.reset_index(), table_id="eps-rev-detail")])

    except Exception as exc:
        return empty_state(f"Could not render EPS revisions: {exc}")


# ── Piotroski F-Score ─────────────────────────────────────────────────────────

def _piotroski_section(piotroski: dict | None) -> html.Div:
    if not piotroski:
        return empty_state("Piotroski F-Score data not available.")

    try:
        score = int(_safe(piotroski, "score", 0))
        signals: list[dict] = _safe(piotroski, "signals") or []

        # Score colour
        if score >= 7:
            score_color = UP
            interp = "Strong"
            badge_variant = "green"
        elif score >= 4:
            score_color = ORANGE
            interp = "Neutral"
            badge_variant = "orange"
        else:
            score_color = DOWN
            interp = "Weak"
            badge_variant = "red"

        score_display = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "16px",
                   "marginBottom": "16px"},
            children=[
                html.Div(
                    f"{score}/9",
                    style={
                        "fontSize": "40px",
                        "fontWeight": "700",
                        "color": score_color,
                        "fontFamily": "JetBrains Mono, monospace",
                        "lineHeight": "1",
                    },
                ),
                html.Div([
                    html.Div("Piotroski F-Score",
                             style={"fontSize": "12px", "color": TEXT_MUTED,
                                    "fontFamily": "Inter, sans-serif"}),
                    badge(interp, badge_variant),
                ]),
            ],
        )

        signal_rows = [
            score_row(
                label=sig.get("label", ""),
                passed=sig.get("passed"),
                description=sig.get("description", ""),
            )
            for sig in signals
        ] if signals else [empty_state("No individual signal data.")]

        return html.Div([score_display, *signal_rows])

    except Exception as exc:
        return empty_state(f"Could not render Piotroski score: {exc}")


# ── Altman Z-Score ────────────────────────────────────────────────────────────

def _altman_section(altman: dict | None) -> html.Div:
    if not altman:
        return empty_state("Altman Z-Score data not available.")

    try:
        score = _safe(altman, "score")
        interp = _safe(altman, "interpretation") or ""
        components: dict = _safe(altman, "components") or {}

        if score is None:
            return empty_state("Altman Z-Score not computed.")

        score_f = float(score)

        if score_f > 2.99:
            score_color = UP
            badge_variant = "green"
        elif score_f >= 1.81:
            score_color = ORANGE
            badge_variant = "orange"
        else:
            score_color = DOWN
            badge_variant = "red"

        score_display = html.Div(
            style={"display": "flex", "alignItems": "center", "gap": "16px",
                   "marginBottom": "16px"},
            children=[
                html.Div(
                    f"{score_f:.2f}",
                    style={
                        "fontSize": "40px",
                        "fontWeight": "700",
                        "color": score_color,
                        "fontFamily": "JetBrains Mono, monospace",
                        "lineHeight": "1",
                    },
                ),
                html.Div([
                    html.Div("Altman Z-Score",
                             style={"fontSize": "12px", "color": TEXT_MUTED,
                                    "fontFamily": "Inter, sans-serif"}),
                    badge(interp or ("Safe" if score_f > 2.99 else
                                     "Grey Zone" if score_f >= 1.81 else "Distress"),
                          badge_variant),
                ]),
            ],
        )

        # Component breakdown table
        if components:
            comp_records = [
                {"Component": k, "Value": f"{float(v):.4f}" if v is not None else "N/A"}
                for k, v in components.items()
            ]
            comp_tbl = simple_table(comp_records, table_id="altman-comp-tbl", height=200)
        else:
            comp_tbl = html.Div()

        return html.Div([score_display, comp_tbl])

    except Exception as exc:
        return empty_state(f"Could not render Altman Z-Score: {exc}")


# ── main layout ───────────────────────────────────────────────────────────────

def build_financials_layout(ticker: str, data: dict) -> html.Div:
    """Return the full Financials page layout."""
    fin: dict = data.get("financials") or {}
    income_df: pd.DataFrame | None = data.get("income")
    balance_df: pd.DataFrame | None = data.get("balance")
    cashflow_df: pd.DataFrame | None = data.get("cashflow")
    analyst: dict = data.get("analyst") or {}
    piotroski: dict | None = data.get("piotroski")
    altman: dict | None = data.get("altman")

    earnings_est_df: pd.DataFrame | None = analyst.get("earnings_estimate")
    revenue_est_df: pd.DataFrame | None = analyst.get("revenue_estimate")
    eps_rev_df: pd.DataFrame | None = analyst.get("eps_revisions")

    # ── 1. KPI grid (6 stats) ─────────────────────────────────────────────────
    gross_m = _safe(fin, "gross_margin")
    op_m = _safe(fin, "op_margin")
    net_m = _safe(fin, "profit_margin")
    roic = _safe(fin, "roic")
    roe = _safe(fin, "roe")

    # Revenue from income statement (most recent year)
    rev_labels, rev_values = _extract_row(income_df, ["total revenue", "revenue", "totalrevenue"])
    revenue_latest = rev_values[-1] if rev_values else None

    kpi_items = [
        kpi_stat(
            "Revenue",
            fmt_large(revenue_latest) if revenue_latest else (fmt_large(_safe(fin, "market_cap"))),
            tooltip="Most recent annual revenue",
        ),
        kpi_stat(
            "Gross Margin",
            _fmt_pct_raw(float(gross_m) * 100 if gross_m is not None else None),
            delta_dir=delta_dir(gross_m),
            tooltip="Gross profit / Revenue",
        ),
        kpi_stat(
            "EBIT Margin",
            _fmt_pct_raw(float(op_m) * 100 if op_m is not None else None),
            delta_dir=delta_dir(op_m),
            tooltip="Operating income / Revenue",
        ),
        kpi_stat(
            "Net Margin",
            _fmt_pct_raw(float(net_m) * 100 if net_m is not None else None),
            delta_dir=delta_dir(net_m),
            tooltip="Net income / Revenue",
        ),
        kpi_stat(
            "ROIC",
            _fmt_pct_raw(float(roic) * 100 if roic is not None else None),
            delta_dir=delta_dir(roic),
            tooltip="Return on invested capital",
        ),
        kpi_stat(
            "ROE",
            _fmt_pct_raw(float(roe) * 100 if roe is not None else None),
            delta_dir=delta_dir(roe),
            tooltip="Return on equity",
        ),
    ]

    # ── 2. Revenue bar chart ──────────────────────────────────────────────────
    if not rev_labels:
        rev_labels, rev_values = [], []

    rev_fig = (
        bar_with_yoy(rev_labels, rev_values, name="Revenue", color=ORANGE)
        if rev_values
        else None
    )

    # ── 3. EBITDA bar chart ───────────────────────────────────────────────────
    ebitda_labels, ebitda_values = _extract_row(
        income_df, ["ebitda", "ebit", "operating income", "operatingincome"]
    )
    ebitda_fig = (
        bar_with_yoy(ebitda_labels, ebitda_values, name="EBITDA", color=TEAL)
        if ebitda_values
        else None
    )

    # ── 4. FCF bar chart ──────────────────────────────────────────────────────
    fcf_labels, fcf_values = _extract_row(
        cashflow_df,
        ["free cash flow", "freecashflow", "capital expenditures", "total cash from operating"],
    )
    # Prefer specifically "free cash flow" over capex
    _fcf_l2, _fcf_v2 = _extract_row(cashflow_df, ["free cash flow", "freecashflow"])
    if _fcf_v2:
        fcf_labels, fcf_values = _fcf_l2, _fcf_v2

    fcf_fig = (
        bar_with_yoy(fcf_labels, fcf_values, name="Free Cash Flow", color=TEAL)
        if fcf_values
        else None
    )

    # ── 5. Margin trend ───────────────────────────────────────────────────────
    # Attempt to extract margin rows from income statement
    g_labels, g_values = _extract_row(income_df, ["gross profit", "grossprofit"])
    r_labels, _ = rev_labels, rev_values  # already extracted

    def _pct_series(numerator_values, denominator_values):
        if not numerator_values or not denominator_values:
            return []
        out = []
        for n, d in zip(numerator_values, denominator_values):
            try:
                out.append(n / d if (n is not None and d and d != 0) else None)
            except Exception:
                out.append(None)
        return out

    # Try to extract operating income and net income
    op_labels, op_values = _extract_row(
        income_df, ["operating income", "ebit", "operatingincome", "total operating income"]
    )
    ni_labels, ni_values = _extract_row(
        income_df, ["net income", "netincome", "net income common stockholders"]
    )

    # Use revenue as denominator; align by matching label length
    margin_labels = rev_labels
    gross_margin_pct = _pct_series(g_values, rev_values)
    ebit_margin_pct = _pct_series(op_values, rev_values) if op_values else []
    net_margin_pct = _pct_series(ni_values, rev_values) if ni_values else []

    # Fall back to scalar margin values across years if extraction failed
    if not gross_margin_pct and gross_m is not None:
        gross_margin_pct = [float(gross_m)] * len(margin_labels)
    if not ebit_margin_pct and op_m is not None:
        ebit_margin_pct = [float(op_m)] * len(margin_labels)
    if not net_margin_pct and net_m is not None:
        net_margin_pct = [float(net_m)] * len(margin_labels)

    margin_fig = (
        margin_waterfall(margin_labels, gross_margin_pct, ebit_margin_pct, net_margin_pct)
        if margin_labels
        else None
    )

    # ── 6. Income statement table ─────────────────────────────────────────────
    income_tbl = (
        financial_table(income_df, table_id="income-tbl")
        if not _df_is_empty(income_df)
        else empty_state("Income statement data not available.")
    )

    # ── Assemble ──────────────────────────────────────────────────────────────
    return html.Div(
        style={"fontFamily": "Inter, sans-serif"},
        children=[

            # ── KPI grid ──────────────────────────────────────────────────────
            section_header(f"{_safe(fin, 'name') or ticker} — Financials", source="yfinance"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=kpi_grid(kpi_items),
                style={"minHeight": "60px"},
            ),

            # ── Revenue chart ─────────────────────────────────────────────────
            section_header("Revenue", source="Income Statement"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=(
                    dcc.Graph(
                        figure=rev_fig,
                        config={"displayModeBar": False},
                        style={"height": "280px"},
                    )
                    if rev_fig
                    else empty_state("Revenue data not available.")
                ),
                style={"minHeight": "280px"},
            ),

            # ── EBITDA chart ──────────────────────────────────────────────────
            section_header("EBITDA / Operating Income", source="Income Statement"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=(
                    dcc.Graph(
                        figure=ebitda_fig,
                        config={"displayModeBar": False},
                        style={"height": "280px"},
                    )
                    if ebitda_fig
                    else empty_state("EBITDA data not available.")
                ),
                style={"minHeight": "280px"},
            ),

            # ── FCF chart ─────────────────────────────────────────────────────
            section_header("Free Cash Flow", source="Cash Flow Statement"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=(
                    dcc.Graph(
                        figure=fcf_fig,
                        config={"displayModeBar": False},
                        style={"height": "280px"},
                    )
                    if fcf_fig
                    else empty_state("Free cash flow data not available.")
                ),
                style={"minHeight": "280px"},
            ),

            # ── Margin trend ──────────────────────────────────────────────────
            section_header("Margin Trends", source="Income Statement"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=(
                    dcc.Graph(
                        figure=margin_fig,
                        config={"displayModeBar": False},
                        style={"height": "260px"},
                    )
                    if margin_fig
                    else empty_state("Margin data not available.")
                ),
                style={"minHeight": "260px"},
            ),

            # ── Income statement table ─────────────────────────────────────────
            section_header("Income Statement", source="yfinance"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=income_tbl,
                style={"minHeight": "120px"},
            ),

            # ── Forward estimates ─────────────────────────────────────────────
            section_header("Analyst Estimates", source="yfinance"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=html.Div(
                    style={"display": "grid",
                           "gridTemplateColumns": "1fr 1fr",
                           "gap": "16px",
                           "alignItems": "start"},
                    children=[
                        card(
                            title="Forward EPS Estimates",
                            children=_estimate_table(
                                earnings_est_df,
                                table_id="eps-est-tbl",
                                beat_col="avg",
                            ),
                        ),
                        card(
                            title="Forward Revenue Estimates",
                            children=_estimate_table(
                                revenue_est_df,
                                table_id="rev-est-tbl",
                            ),
                        ),
                    ],
                ),
                style={"minHeight": "200px"},
            ),

            # ── EPS revisions ─────────────────────────────────────────────────
            section_header("EPS Revisions", source="yfinance"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=card(
                    title="EPS Revision Scorecard",
                    children=_eps_revision_scorecard(eps_rev_df),
                ),
                style={"minHeight": "80px"},
            ),

            # ── Piotroski F-Score ─────────────────────────────────────────────
            section_header("Piotroski F-Score", source="Calculated"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=card(
                    title="Financial Strength — 9-point Piotroski Test",
                    children=_piotroski_section(piotroski),
                ),
                style={"minHeight": "80px"},
            ),

            # ── Altman Z-Score ────────────────────────────────────────────────
            section_header("Altman Z-Score", source="Calculated"),
            dcc.Loading(
                type="circle", color=ORANGE,
                children=card(
                    title="Bankruptcy Risk — Altman Z-Score",
                    children=_altman_section(altman),
                ),
                style={"minHeight": "80px"},
            ),

        ],
    )

"""
pages/macro.py — Macro & Secular analysis layout.

Public API:
    build_macro_layout(ticker, fin_dict, data) -> dash.html.Div
"""
from __future__ import annotations

import pandas as pd
from dash import html, dcc

from components.cards import (
    section_header, card, kpi_stat, kpi_grid, empty_state, badge, fmt_large,
)
from components.charts import (
    yield_curve_chart, macro_line_chart, commodity_correlation_chart,
)
from components.tables import simple_table
from theme import (
    ORANGE, TEAL, UP, DOWN, YELLOW, TEXT_SEC, TEXT_MUTED,
    BG_SURFACE, BG_BORDER, BG_RAISED,
)
from data.constants import ERP, RF_FALLBACK, COMMODITY_NAMES

# ── Small internal helpers ─────────────────────────────────────────────────────

def _safe_float(val, default=None):
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _fmt_rate(val) -> str:
    """Format a Treasury rate (already in %) to e.g. '4.25%'."""
    v = _safe_float(val)
    if v is None:
        return "N/A"
    return f"{v:.2f}%"


def _delta_dir(val) -> str:
    v = _safe_float(val)
    if v is None:
        return "flat"
    return "up" if v >= 0 else "down"


def _fmt_delta_bp(val) -> str | None:
    """Format a delta as ±xx bps."""
    v = _safe_float(val)
    if v is None:
        return None
    bps = round(v * 100)
    return f"{bps:+d} bps"


def _series_from_bls(bls_entry: dict) -> pd.DataFrame | None:
    """Extract the embedded series DataFrame from a BLS entry."""
    if not bls_entry:
        return None
    s = bls_entry.get("series")
    if s is None:
        return None
    if isinstance(s, pd.DataFrame):
        return s if not s.empty else None
    return None


def _bls_value(bls_entry: dict) -> float | None:
    if not bls_entry:
        return None
    return _safe_float(bls_entry.get("value"))


def _bls_yoy(bls_entry: dict) -> float | None:
    if not bls_entry:
        return None
    return _safe_float(bls_entry.get("yoy_delta"))


# ── Section builders ───────────────────────────────────────────────────────────

def _yield_curve_section(data: dict) -> list:
    """Section 1: U.S. Yield Curve."""
    current = data.get("yield_curve_current") or []
    prior   = data.get("yield_curve_prior")

    # Derive KPIs
    rate_map = {t: r for t, r in current} if current else {}
    r2  = rate_map.get("2Y") or rate_map.get("2 Yr") or rate_map.get("2-Year")
    r10 = rate_map.get("10Y") or rate_map.get("10 Yr") or rate_map.get("10-Year")

    # Fallback: pick by position
    if r2 is None and current:
        r2 = current[1][1] if len(current) > 1 else None
    if r10 is None and current:
        # Find closest to 10Y
        for t, r in current:
            if "10" in str(t):
                r10 = r
                break

    spread = None
    if r10 is not None and r2 is not None:
        spread = r10 - r2

    kpi_items = [
        kpi_stat(
            "2Y Rate",
            _fmt_rate(r2),
            tooltip="2-Year Treasury Yield",
        ),
        kpi_stat(
            "10Y Rate",
            _fmt_rate(r10),
            tooltip="10-Year Treasury Yield",
        ),
        kpi_stat(
            "2Y–10Y Spread",
            _fmt_rate(spread) if spread is not None else "N/A",
            delta=_fmt_delta_bp(spread) if spread is not None else None,
            delta_dir=_delta_dir(spread) if spread is not None else "flat",
            tooltip="10Y minus 2Y spread; negative = inverted curve",
        ),
    ]

    children: list = [
        section_header("U.S. Yield Curve", source="U.S. Treasury"),
    ]

    if current:
        children.append(
            dcc.Graph(
                figure=yield_curve_chart(current, prior),
                config={"displayModeBar": False},
                style={"height": "280px"},
            )
        )
    else:
        children.append(empty_state("Yield curve data unavailable."))

    children.append(kpi_grid(kpi_items))
    return children


def _treasury_hist_section(data: dict) -> list:
    """Section 2: 10Y Treasury historical."""
    df: pd.DataFrame | None = data.get("treasury_10y_hist")
    children = [
        section_header("10Y Treasury Rate (Historical)", source="U.S. Treasury"),
    ]
    if df is not None and not df.empty:
        # Ensure column named 'value' for macro_line_chart
        plot_df = df.copy()
        if "rate" in plot_df.columns and "value" not in plot_df.columns:
            plot_df = plot_df.rename(columns={"rate": "value"})
        children.append(
            dcc.Graph(
                figure=macro_line_chart(plot_df, label="10Y Treasury Rate (%)", color=ORANGE),
                config={"displayModeBar": False},
                style={"height": "220px"},
            )
        )
    else:
        children.append(empty_state("10Y Treasury historical data unavailable."))
    return children


def _bls_section(data: dict) -> list:
    """Section 3: BLS Macro Indicators."""
    bls: dict = data.get("bls_data") or {}

    cpi_all     = bls.get("CPI_ALL") or {}
    cpi_energy  = bls.get("CPI_ENERGY") or {}
    unemployment= bls.get("UNEMPLOYMENT") or {}
    nonfarm     = bls.get("NONFARM") or {}

    # KPI values
    cpi_yoy     = _bls_yoy(cpi_all)
    unemp_val   = _bls_value(unemployment)
    nonfarm_val = _bls_value(nonfarm)
    nonfarm_yoy = _bls_yoy(nonfarm)
    cpi_e_yoy   = _bls_yoy(cpi_energy)

    def _fmt_pct_raw(v) -> str:
        if v is None: return "N/A"
        return f"{v:.1f}%"

    def _fmt_k(v) -> str:
        if v is None: return "N/A"
        try:
            fv = float(v)
            if abs(fv) >= 1000:
                return f"{fv/1000:+.0f}K"
            return f"{fv:+,.0f}K"
        except Exception:
            return "N/A"

    kpis = kpi_grid([
        kpi_stat(
            "CPI YoY",
            _fmt_pct_raw(cpi_yoy),
            delta_dir=_delta_dir(cpi_yoy),
            tooltip="CPI All Items, Year-over-Year Change",
        ),
        kpi_stat(
            "Unemployment Rate",
            _fmt_pct_raw(unemp_val),
            tooltip="U.S. Unemployment Rate (BLS)",
        ),
        kpi_stat(
            "Nonfarm Payrolls MoM",
            _fmt_k(nonfarm_val),
            delta_dir=_delta_dir(nonfarm_yoy),
            tooltip="Nonfarm Payrolls, month-over-month change",
        ),
        kpi_stat(
            "CPI Energy YoY",
            _fmt_pct_raw(cpi_e_yoy),
            delta_dir=_delta_dir(cpi_e_yoy),
            tooltip="CPI Energy Component, Year-over-Year",
        ),
    ])

    # Chart duo: CPI + Unemployment
    chart_children = []
    cpi_series  = _series_from_bls(cpi_all)
    unemp_series = _series_from_bls(unemployment)

    for df_src, label, color in [
        (cpi_series,   cpi_all.get("label", "CPI All Items"),        ORANGE),
        (unemp_series, unemployment.get("label", "Unemployment Rate"), TEAL),
    ]:
        if df_src is not None:
            plot_df = df_src.copy()
            if "value" not in plot_df.columns:
                # Rename the first numeric column to 'value'
                num_cols = plot_df.select_dtypes("number").columns
                if len(num_cols):
                    plot_df = plot_df.rename(columns={num_cols[0]: "value"})
            chart_children.append(
                html.Div(
                    style={"flex": "1 1 0", "minWidth": "0"},
                    children=[
                        dcc.Graph(
                            figure=macro_line_chart(plot_df, label=label, color=color),
                            config={"displayModeBar": False},
                            style={"height": "220px"},
                        )
                    ],
                )
            )
        else:
            chart_children.append(
                html.Div(
                    style={"flex": "1 1 0"},
                    children=[empty_state(f"{label} history unavailable.")],
                )
            )

    chart_row = html.Div(
        style={"display": "flex", "gap": "16px", "marginTop": "16px"},
        children=chart_children,
    )

    return [
        section_header("BLS Macro Indicators", source="Bureau of Labor Statistics"),
        kpis,
        chart_row,
    ]


def _secular_section(fin_dict: dict, data: dict) -> list:
    """Section 4: Industry Secular Context."""
    secular: dict = data.get("secular") or {}
    industry = fin_dict.get("industry") or ""

    narrative  = secular.get("narrative", "")
    market_size = secular.get("market_size")
    cagr        = secular.get("cagr")
    drivers     = secular.get("drivers", "")

    children = [section_header("Industry Secular Context", source="Narwhal Research")]

    if not secular or not narrative:
        children.append(empty_state(
            f"No secular data available for {industry or 'this industry'}."
        ))
        return children

    # Narrative block
    children.append(
        html.P(
            narrative,
            style={"fontSize": "13px", "lineHeight": "1.7",
                   "color": "var(--text-primary)",
                   "fontFamily": "Inter,sans-serif",
                   "margin": "0 0 16px 0"},
        )
    )

    # KPI row
    kpi_items = []
    if market_size:
        kpi_items.append(kpi_stat("Market Size", str(market_size),
                                  tooltip="Total addressable market estimate"))
    if cagr:
        kpi_items.append(kpi_stat("CAGR", str(cagr),
                                  tooltip="Compound annual growth rate projection"))
    if kpi_items:
        children.append(kpi_grid(kpi_items))

    # Drivers
    if drivers:
        driver_list = [d.strip() for d in str(drivers).split(",") if d.strip()]
        children.append(
            html.Div(
                style={"marginTop": "12px"},
                children=[
                    html.Div(
                        "Key Drivers",
                        style={"fontSize": "11px", "fontWeight": "600",
                               "color": TEXT_MUTED, "textTransform": "uppercase",
                               "letterSpacing": "0.08em", "marginBottom": "8px",
                               "fontFamily": "Inter,sans-serif"},
                    ),
                    html.Div(
                        [
                            html.Span(
                                d,
                                style={"display": "inline-block",
                                       "background": BG_RAISED,
                                       "border": f"1px solid {BG_BORDER}",
                                       "borderRadius": "4px",
                                       "padding": "3px 8px",
                                       "fontSize": "12px",
                                       "color": TEXT_SEC,
                                       "fontFamily": "Inter,sans-serif",
                                       "margin": "2px 4px 2px 0"},
                            )
                            for d in driver_list
                        ],
                        style={"lineHeight": "1.8"},
                    ),
                ],
            )
        )

    return children


def _commodity_section(fin_dict: dict, data: dict) -> list:
    """Section 5: Commodity Prices & Correlations."""
    commodity_prices: dict  = data.get("commodity_prices") or {}
    commodity_corr: dict    = data.get("commodity_correlations") or {}
    industry = fin_dict.get("industry") or "this industry"

    children = [
        section_header("Commodity Prices & Correlations", source="Yahoo Finance · Narwhal Research"),
    ]

    if not commodity_prices and not commodity_corr:
        children.append(
            empty_state(f"No direct commodity exposure identified for {industry}.")
        )
        return children

    # Correlation chart
    if commodity_corr:
        children.append(
            dcc.Graph(
                figure=commodity_correlation_chart(commodity_corr),
                config={"displayModeBar": False},
                style={"height": "220px"},
            )
        )

    # Price + correlation table
    if commodity_prices:
        rows = []
        for sym, info in commodity_prices.items():
            if not isinstance(info, dict):
                continue
            name  = info.get("name") or COMMODITY_NAMES.get(sym, sym)
            price = info.get("price")
            corr  = commodity_corr.get(sym)

            price_str = f"${float(price):,.2f}" if price is not None else "N/A"
            corr_str  = f"{float(corr):.3f}" if corr is not None else "N/A"

            rows.append({
                "Symbol":      sym,
                "Name":        name,
                "Price":       price_str,
                "Correlation": corr_str,
            })

        if rows:
            children.append(
                html.Div(
                    style={"marginTop": "16px"},
                    children=[
                        html.Div(
                            "Commodity Summary",
                            style={"fontSize": "11px", "fontWeight": "600",
                                   "color": TEXT_MUTED, "textTransform": "uppercase",
                                   "letterSpacing": "0.08em", "marginBottom": "8px",
                                   "fontFamily": "Inter,sans-serif"},
                        ),
                        simple_table(rows, table_id="commodity-table", height=180),
                    ],
                )
            )
    elif not commodity_corr:
        children.append(
            empty_state(f"No direct commodity exposure identified for {industry}.")
        )

    return children


def _wacc_section(fin_dict: dict, data: dict) -> list:
    """Section 6: WACC Components."""
    # Risk-free rate: pull from 10Y rate data
    current_curve = data.get("yield_curve_current") or []
    rf_rate: float = RF_FALLBACK

    if current_curve:
        rate_map = {t: r for t, r in current_curve}
        for key in ("10Y", "10 Yr", "10-Year"):
            if key in rate_map:
                rf_rate = rate_map[key] / 100  # convert % to decimal
                break

    erp   = ERP          # 5.5%
    beta  = _safe_float(fin_dict.get("beta")) or 1.0

    cost_equity = rf_rate + beta * erp
    # Simple estimate: assume equal debt/equity weighting for demonstration
    # (caller should supply actual capital structure if available)
    wacc = cost_equity  # approximation when capital structure unknown

    def _pct(v: float) -> str:
        return f"{v * 100:.2f}%"

    kpi_items = [
        kpi_stat(
            "Risk-Free Rate",
            _pct(rf_rate),
            tooltip="10-Year Treasury Yield (U.S. Treasury Direct API)",
        ),
        kpi_stat(
            "Beta",
            f"{beta:.2f}",
            tooltip="Market beta (vs. S&P 500)",
        ),
        kpi_stat(
            "Equity Risk Premium",
            _pct(erp),
            tooltip="Damodaran implied ERP (static 5.5%)",
        ),
        kpi_stat(
            "Cost of Equity",
            _pct(cost_equity),
            tooltip="CAPM: Rf + β × ERP",
        ),
        kpi_stat(
            "WACC (est.)",
            _pct(wacc),
            tooltip="Estimated — assumes no leverage adjustment. Provide D/E ratio for precision.",
        ),
    ]

    return [
        section_header("WACC Components", source="Computed"),
        kpi_grid(kpi_items),
        html.P(
            "Risk-free rate sourced from U.S. Treasury Direct API. No FRED key required. "
            "WACC estimate assumes 100% equity financing; update with actual D/E ratio and "
            "after-tax cost of debt for a blended figure.",
            style={"fontSize": "12px", "color": TEXT_MUTED,
                   "fontFamily": "Inter,sans-serif",
                   "marginTop": "8px", "lineHeight": "1.5"},
        ),
    ]


# ── Public builder ─────────────────────────────────────────────────────────────

def build_macro_layout(ticker: str, fin_dict: dict, data: dict) -> html.Div:
    """
    Build the Macro & Secular analysis layout.

    Parameters
    ----------
    ticker   : stock ticker string
    fin_dict : dict with sector, industry, name, (optional) beta
    data     : dict with yield_curve_current, yield_curve_prior,
               treasury_10y_hist, bls_data, commodity_prices,
               commodity_correlations, secular
    """
    company_name = fin_dict.get("name") or ticker
    sector       = fin_dict.get("sector") or ""
    industry     = fin_dict.get("industry") or ""
    sector_line  = " · ".join(filter(None, [sector, industry]))

    intro = html.P(
        [
            html.Strong(company_name, style={"color": ORANGE}),
            f" · {sector_line}" if sector_line else "",
            " — Macro environment, interest rate sensitivity, and secular industry outlook.",
        ],
        style={"fontSize": "13px", "color": TEXT_SEC,
               "fontFamily": "Inter,sans-serif",
               "marginBottom": "24px", "lineHeight": "1.5"},
    )

    # Build all sections
    sections: list = []

    # Yield curve
    sections.extend(_yield_curve_section(data))
    sections.append(html.Div(style={"height": "24px"}))

    # 10Y historical
    sections.extend(_treasury_hist_section(data))
    sections.append(html.Div(style={"height": "24px"}))

    # BLS indicators
    sections.extend(_bls_section(data))
    sections.append(html.Div(style={"height": "24px"}))

    # Secular context
    sections.extend(_secular_section(fin_dict, data))
    sections.append(html.Div(style={"height": "24px"}))

    # Commodities (always include section — empty state handles no data)
    sections.extend(_commodity_section(fin_dict, data))
    sections.append(html.Div(style={"height": "24px"}))

    # WACC
    sections.extend(_wacc_section(fin_dict, data))

    return html.Div(
        className="tab-content",
        children=[intro, *sections],
    )

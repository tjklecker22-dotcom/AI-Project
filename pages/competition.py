"""Competition page — peer analysis, relative performance, market concentration."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from dash import dcc, html

from components.cards import (
    badge,
    badge_row,
    card,
    empty_state,
    kpi_grid,
    kpi_stat,
    section_header,
)
from components.charts import peer_bubble_chart, relative_performance_chart
from components.tables import peer_table, simple_table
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

def _hhi_badge_variant(hhi: int | None) -> str:
    if hhi is None:
        return "muted"
    if hhi > 2500:
        return "red"
    if hhi > 1500:
        return "yellow"
    return "green"


def _segment_bar_chart(xbrl_segments: dict) -> go.Figure:
    """Horizontal bar chart of revenue segments."""
    items = sorted(xbrl_segments.items(), key=lambda x: x[1], reverse=True)
    labels = [k for k, _ in items]
    values = [v for _, v in items]

    fig = go.Figure()
    fig.update_layout(template="narwhal")

    fig.add_trace(
        go.Bar(
            y=labels,
            x=values,
            orientation="h",
            marker_color=ORANGE,
            marker_line_width=0,
            opacity=0.9,
            hovertemplate="%{y}<br>Revenue: $%{x:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        height=max(200, 60 + len(labels) * 36),
        margin=dict(t=16, r=24, b=32, l=8),
        xaxis=dict(tickformat=".2s", tickprefix="$", title_text="Revenue"),
        yaxis=dict(automargin=True),
    )
    return fig


# ── main layout builder ───────────────────────────────────────────────────────

def build_competition_layout(ticker: str, fin_dict, data: dict) -> html.Div:
    """
    Build the competition tab layout.

    Parameters
    ----------
    ticker : str
        Subject company ticker symbol.
    fin_dict : object
        Financial data object; expects fin_dict.description (str).
    data : dict
        Keys: peer_tickers, peer_table_df, relative_perf, hhi, hhi_interp,
              xbrl_segments, institutional_overlap
    """
    peer_tickers: list = data.get("peer_tickers") or []
    peer_table_df: pd.DataFrame = data.get("peer_table_df")
    relative_perf: pd.DataFrame = data.get("relative_perf")
    hhi: int | None = data.get("hhi")
    hhi_interp: str = data.get("hhi_interp") or "N/A"
    xbrl_segments: dict = data.get("xbrl_segments") or {}
    institutional_overlap: dict = data.get("institutional_overlap") or {}

    # ── 1. Peer Set header + badges ──────────────────────────────────────────
    hhi_variant = _hhi_badge_variant(hhi)
    hhi_display = f"HHI {hhi:,}" if hhi is not None else "HHI N/A"

    peer_set_meta = html.Div(
        style={"display": "flex", "alignItems": "center", "gap": "8px",
               "flexWrap": "wrap", "marginTop": "6px", "marginBottom": "12px"},
        children=[
            badge(f"{len(peer_tickers)} peers", "orange"),
            badge(hhi_display, hhi_variant),
            html.Span(
                hhi_interp,
                style={"fontSize": "12px", "color": TEXT_SEC,
                       "fontFamily": "Inter, sans-serif"},
            ),
        ],
    )

    # ── 2. Peer bubble chart ─────────────────────────────────────────────────
    if peer_table_df is not None and not peer_table_df.empty:
        bubble_fig = peer_bubble_chart(peer_table_df, subject_ticker=ticker)
        bubble_content = dcc.Graph(
            figure=bubble_fig,
            config={"displayModeBar": False},
            style={"height": "340px"},
        )
    else:
        bubble_content = empty_state("No peer data available for bubble chart.")

    # ── 3. Peer comparison table ─────────────────────────────────────────────
    if peer_table_df is not None and not peer_table_df.empty:
        peer_grid = peer_table(peer_table_df, table_id=f"peer-table-{ticker}")
    else:
        peer_grid = empty_state("No peer comparison data available.")

    # ── 4. Relative price performance ────────────────────────────────────────
    if relative_perf is not None and not relative_perf.empty:
        rel_perf_fig = relative_performance_chart(relative_perf, subject=ticker)
        rel_perf_content = dcc.Graph(
            figure=rel_perf_fig,
            config={"displayModeBar": False},
            style={"height": "300px"},
        )
    else:
        rel_perf_content = empty_state("Relative performance data not available.")

    # ── 5. Revenue segments ──────────────────────────────────────────────────
    segments_section: list = []
    if xbrl_segments:
        seg_fig = _segment_bar_chart(xbrl_segments)
        segments_section = [
            section_header("Revenue Segments", source="SEC EDGAR XBRL"),
            card(
                title=f"{ticker} — Revenue by Segment",
                children=dcc.Graph(
                    figure=seg_fig,
                    config={"displayModeBar": False},
                    style={"height": f"{max(200, 60 + len(xbrl_segments) * 36)}px"},
                ),
            ),
        ]

    # ── 6. Market concentration ──────────────────────────────────────────────
    hhi_value_str = f"{hhi:,}" if hhi is not None else "N/A"
    concentration_stat = kpi_stat(
        label="Herfindahl-Hirschman Index",
        value=hhi_value_str,
        delta=hhi_interp,
        delta_dir="flat",
        tooltip="HHI measures market concentration. Higher = more concentrated.",
    )

    hhi_description = html.P(
        "HHI measures market concentration. "
        ">2,500 = highly concentrated, "
        "1,500–2,500 = moderate, "
        "<1,500 = competitive / unconcentrated.",
        style={
            "fontSize": "12px",
            "color": TEXT_SEC,
            "fontFamily": "Inter, sans-serif",
            "margin": "0 0 12px 0",
            "lineHeight": "1.6",
        },
    )

    # ── 7. Institutional overlap ─────────────────────────────────────────────
    inst_section: list = []
    if institutional_overlap:
        # Flatten: find institutions that hold the subject ticker
        subject_upper = ticker.upper()
        subject_holders: dict = institutional_overlap.get(subject_upper, {})

        # Also gather all institutions across all tickers for cross-reference
        all_institutions: dict[str, list[str]] = {}
        for t, holders in institutional_overlap.items():
            for holder in holders:
                all_institutions.setdefault(holder, []).append(t)

        # Build table rows: institution, shares in subject, tickers also held
        rows = []
        for holder, shares in sorted(
            subject_holders.items(), key=lambda x: x[1], reverse=True
        )[:20]:
            also_in = [t for t in all_institutions.get(holder, []) if t != subject_upper]
            rows.append({
                "Institution": holder,
                "Shares": f"{shares:,.0f}",
                "Also Holds": ", ".join(sorted(also_in)[:5]) or "—",
            })

        if rows:
            inst_table = simple_table(rows, table_id=f"inst-overlap-{ticker}", height=320)
        else:
            inst_table = empty_state("No institutional overlap data for subject company.")

        inst_section = [
            section_header("Institutional Ownership Overlap"),
            card(
                title="Institutions holding " + ticker.upper(),
                children=inst_table,
            ),
        ]

    # ── Assemble layout ───────────────────────────────────────────────────────
    return html.Div(
        className="page-content",
        children=[
            # ── Peer Set ────────────────────────────────────────────────────
            section_header("Peer Set", source="SEC EDGAR · yfinance"),
            peer_set_meta,
            card(
                title=f"{ticker.upper()} vs Peers — EV/EBITDA · Revenue Growth · Market Cap",
                children=bubble_content,
            ),
            card(
                title="Peer Comparison Table",
                children=peer_grid,
                style={"marginTop": "16px"},
            ),

            # ── Relative performance ─────────────────────────────────────────
            html.Div(style={"marginTop": "24px"}),
            section_header("Relative Price Performance"),
            card(
                title="Price indexed to 100",
                children=rel_perf_content,
            ),

            # ── Revenue segments (conditional) ───────────────────────────────
            *([html.Div(style={"marginTop": "24px"})] + segments_section
              if segments_section else []),

            # ── Market concentration ─────────────────────────────────────────
            html.Div(style={"marginTop": "24px"}),
            section_header("Market Concentration"),
            card(
                title="HHI — Herfindahl-Hirschman Index",
                children=html.Div(children=[
                    hhi_description,
                    kpi_grid([concentration_stat]),
                ]),
            ),

            # ── Institutional overlap (conditional) ──────────────────────────
            *([html.Div(style={"marginTop": "24px"})] + inst_section
              if inst_section else []),
        ],
    )

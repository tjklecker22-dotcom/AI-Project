"""
pages/porter.py — Porter's 5 Forces + HHI Market Concentration layout.

Public API:
    build_porter_layout(ticker, fin_dict, data) -> dash.html.Div
"""
from dash import html, dcc
from components.cards import (
    section_header, card, badge, kpi_stat, empty_state,
)
from components.charts import porter_radar, hhi_gauge
from theme import ORANGE, UP, DOWN, YELLOW, TEXT_SEC, TEXT_MUTED, BG_SURFACE, BG_BORDER, BG_RAISED

# ── Helpers ───────────────────────────────────────────────────────────────────

_FORCE_ORDER = [
    "Competitive Rivalry",
    "Threat of New Entrants",
    "Bargaining Power of Suppliers",
    "Bargaining Power of Buyers",
    "Threat of Substitutes",
]

_RATING_SCORE = {"Low": 2.0, "Medium": 3.5, "High": 5.0}
_RATING_VARIANT = {"Low": "green", "Medium": "yellow", "High": "red"}
_RATING_COLOR   = {"Low": UP,     "Medium": YELLOW,   "High": DOWN}


def _force_score(force_data: dict) -> float:
    """Return numeric score 1-5 from force dict."""
    raw = force_data.get("score")
    try:
        v = float(raw)
        if 1 <= v <= 5:
            return v
    except (TypeError, ValueError):
        pass
    rating = force_data.get("rating", "Medium")
    return _RATING_SCORE.get(rating, 3.5)


def _score_bar(score: float, rating: str) -> html.Div:
    """HTML progress bar for a force score."""
    pct = score / 5 * 100
    color = _RATING_COLOR.get(rating, YELLOW)
    return html.Div(
        style={"position": "relative", "height": "6px", "borderRadius": "3px",
               "background": BG_BORDER, "flex": "1", "margin": "0 10px"},
        children=[
            html.Div(style={
                "position": "absolute", "left": 0, "top": 0, "height": "100%",
                "width": f"{pct:.1f}%", "background": color,
                "borderRadius": "3px", "transition": "width 0.4s ease",
            })
        ]
    )


def _force_summary_row(force_name: str, force_data: dict) -> html.Div:
    """Single row in the force score summary panel."""
    score  = _force_score(force_data)
    rating = force_data.get("rating", "Medium")
    return html.Div(
        className="force-summary-row",
        style={
            "display": "flex", "alignItems": "center",
            "padding": "8px 0", "borderBottom": f"1px solid {BG_BORDER}",
        },
        children=[
            html.Span(
                force_name,
                style={"width": "220px", "flexShrink": "0", "fontSize": "13px",
                       "color": "var(--text-primary)", "fontFamily": "Inter,sans-serif",
                       "fontWeight": "500"},
            ),
            _score_bar(score, rating),
            badge(rating, _RATING_VARIANT.get(rating, "muted")),
            html.Span(
                f"{score:.1f}",
                style={"width": "32px", "textAlign": "right", "fontSize": "12px",
                       "color": TEXT_SEC, "fontFamily": "JetBrains Mono,monospace",
                       "marginLeft": "8px"},
            ),
        ],
    )


def _source_chip(source_text: str) -> html.Span:
    return html.Span(
        source_text,
        style={
            "background": BG_RAISED, "border": f"1px solid {BG_BORDER}",
            "borderRadius": "4px", "padding": "1px 6px",
            "fontSize": "10px", "color": ORANGE,
            "fontFamily": "JetBrains Mono,monospace",
            "marginRight": "6px", "whiteSpace": "nowrap",
        },
    )


def _evidence_block(sources: list) -> html.Div:
    """Render source evidence snippets."""
    if not sources:
        return html.Div()
    items = []
    for src in sources:
        text   = src.get("text", "")
        source = src.get("source", "")
        date   = src.get("date", "")
        if not text:
            continue
        excerpt = text[:220] + ("…" if len(text) > 220 else "")
        items.append(
            html.Div(
                style={"display": "flex", "alignItems": "flex-start",
                       "margin": "6px 0", "gap": "6px"},
                children=[
                    html.Span([
                        _source_chip(source) if source else html.Span(),
                        html.Span(
                            date,
                            style={"fontSize": "10px", "color": TEXT_MUTED,
                                   "fontFamily": "Inter,sans-serif",
                                   "marginRight": "6px"},
                        ),
                    ], style={"display": "flex", "alignItems": "center",
                              "flexShrink": "0", "paddingTop": "1px"}),
                    html.Span(
                        f'"{excerpt}"',
                        style={"fontSize": "12px", "color": TEXT_SEC,
                               "fontFamily": "Inter,sans-serif",
                               "fontStyle": "italic", "lineHeight": "1.5"},
                    ),
                ],
            )
        )
    if not items:
        return html.Div()
    return html.Div([
        html.Div(
            "Evidence",
            style={"fontSize": "11px", "fontWeight": "600", "color": TEXT_MUTED,
                   "textTransform": "uppercase", "letterSpacing": "0.08em",
                   "marginBottom": "6px", "marginTop": "12px",
                   "fontFamily": "Inter,sans-serif"},
        ),
        html.Div(
            items,
            style={"borderLeft": f"2px solid {BG_BORDER}", "paddingLeft": "12px"},
        ),
    ])


def _force_card(force_name: str, force_data: dict) -> html.Div:
    """Full card section for a single Porter force."""
    score   = _force_score(force_data)
    rating  = force_data.get("rating", "Medium")
    variant = _RATING_VARIANT.get(rating, "muted")
    narrative = force_data.get("narrative", "")
    sources   = force_data.get("sources") or []

    title_children = html.Span(
        [force_name, " ", badge(f"{rating}  {score:.1f}", variant)],
        style={"display": "flex", "alignItems": "center", "gap": "6px"},
    )

    body = []
    if narrative:
        body.append(
            html.P(
                narrative,
                style={"fontSize": "13px", "lineHeight": "1.65",
                       "color": "var(--text-primary)",
                       "fontFamily": "Inter,sans-serif",
                       "margin": "0 0 4px 0"},
            )
        )
    body.append(_evidence_block(sources))

    return card(
        title=force_name,
        children=[
            html.Div(
                style={"display": "flex", "alignItems": "center",
                       "gap": "8px", "marginBottom": "10px"},
                children=[
                    html.Span(
                        force_name,
                        style={"fontSize": "14px", "fontWeight": "600",
                               "color": "var(--text-primary)",
                               "fontFamily": "Inter,sans-serif"},
                    ),
                    badge(rating, variant),
                    html.Span(
                        f"{score:.1f} / 5",
                        style={"fontSize": "12px", "color": TEXT_SEC,
                               "fontFamily": "JetBrains Mono,monospace"},
                    ),
                ],
            ),
            *body,
        ],
    )


# ── Public builder ─────────────────────────────────────────────────────────────

def build_porter_layout(ticker: str, fin_dict: dict, data: dict) -> html.Div:
    """
    Build the Porter's 5 Forces + HHI layout.

    Parameters
    ----------
    ticker   : stock ticker string
    fin_dict : dict with name, sector, industry
    data     : dict with porter_forces, hhi, hhi_interp
    """
    porter_forces: dict = data.get("porter_forces") or {}
    hhi: int | None     = data.get("hhi")
    hhi_interp: str     = data.get("hhi_interp") or ""

    company_name = fin_dict.get("name") or ticker
    sector       = fin_dict.get("sector") or ""
    industry     = fin_dict.get("industry") or ""
    sector_line  = " · ".join(filter(None, [sector, industry]))

    # ── Radar scores ──────────────────────────────────────────────────────────
    radar_scores: dict[str, float] = {}
    for force in _FORCE_ORDER:
        fd = porter_forces.get(force) or {}
        radar_scores[force] = _force_score(fd) if fd else 3.5

    # ── Top two-column row ────────────────────────────────────────────────────
    left_col = html.Div(
        className="col",
        style={"flex": "0 0 38%", "maxWidth": "38%"},
        children=[
            dcc.Graph(
                figure=porter_radar(radar_scores),
                config={"displayModeBar": False},
                style={"height": "320px"},
            )
        ],
    )

    summary_rows = []
    for force in _FORCE_ORDER:
        fd = porter_forces.get(force) or {}
        if fd:
            summary_rows.append(_force_summary_row(force, fd))
        else:
            summary_rows.append(_force_summary_row(force, {"rating": "Medium"}))

    right_col = html.Div(
        className="col",
        style={"flex": "0 0 62%", "maxWidth": "62%", "paddingLeft": "20px"},
        children=[
            html.Div(
                "Force Score Summary",
                style={"fontSize": "12px", "fontWeight": "600", "color": TEXT_MUTED,
                       "textTransform": "uppercase", "letterSpacing": "0.08em",
                       "marginBottom": "4px", "fontFamily": "Inter,sans-serif"},
            ),
            *summary_rows,
        ],
    )

    top_row = html.Div(
        style={"display": "flex", "gap": "0", "marginBottom": "24px",
               "alignItems": "flex-start"},
        children=[left_col, right_col],
    )

    # ── Individual force cards ────────────────────────────────────────────────
    force_cards = []
    for force in _FORCE_ORDER:
        fd = porter_forces.get(force) or {}
        if fd:
            force_cards.append(_force_card(force, fd))
        else:
            force_cards.append(
                card(force, empty_state(f"No data available for {force}."))
            )

    # ── HHI section ───────────────────────────────────────────────────────────
    hhi_val = hhi if hhi is not None else 0
    hhi_label = (
        "Highly Concentrated" if hhi_val >= 2500
        else "Moderately Concentrated" if hhi_val >= 1500
        else "Competitive"
    )

    hhi_section = [
        section_header("Market Concentration (HHI)", source="SEC EDGAR · Industry Data"),
        html.Div(
            style={"display": "flex", "alignItems": "flex-start", "gap": "24px",
                   "marginBottom": "16px"},
            children=[
                html.Div(
                    style={"flex": "0 0 280px"},
                    children=[
                        dcc.Graph(
                            figure=hhi_gauge(hhi_val),
                            config={"displayModeBar": False},
                            style={"height": "180px"},
                        )
                    ],
                ),
                html.Div(
                    style={"flex": "1", "paddingTop": "12px"},
                    children=[
                        html.Div(
                            [
                                html.Span(
                                    f"HHI = {hhi_val:,}",
                                    style={"fontSize": "22px", "fontWeight": "700",
                                           "color": ORANGE,
                                           "fontFamily": "JetBrains Mono,monospace"},
                                ),
                                html.Span(
                                    f" — {hhi_label}",
                                    style={"fontSize": "15px", "color": TEXT_SEC,
                                           "fontFamily": "Inter,sans-serif",
                                           "marginLeft": "8px"},
                                ),
                            ],
                            style={"marginBottom": "10px"},
                        ),
                        html.P(
                            hhi_interp,
                            style={"fontSize": "13px", "lineHeight": "1.6",
                                   "color": "var(--text-primary)",
                                   "fontFamily": "Inter,sans-serif",
                                   "margin": "0 0 8px 0"},
                        ) if hhi_interp else html.Div(),
                        html.P(
                            "Scores above 2,500 indicate highly concentrated markets where "
                            "antitrust scrutiny may apply. The HHI ranges from near 0 (perfectly "
                            "competitive) to 10,000 (pure monopoly).",
                            style={"fontSize": "12px", "color": TEXT_SEC,
                                   "fontFamily": "Inter,sans-serif",
                                   "margin": "0",
                                   "borderTop": f"1px solid {BG_BORDER}",
                                   "paddingTop": "8px"},
                        ),
                    ],
                ),
            ],
        ),
    ]

    # ── Assemble layout ───────────────────────────────────────────────────────
    return html.Div(
        className="tab-content",
        children=[
            # Section header + intro
            section_header(
                "Porter's 5 Forces Analysis",
                source="SEC EDGAR · Wikipedia · Google News",
            ),
            html.P(
                [
                    html.Strong(company_name, style={"color": ORANGE}),
                    f" · {sector_line}" if sector_line else "",
                    " — Competitive structure assessment across five dimensions of industry forces.",
                ],
                style={"fontSize": "13px", "color": TEXT_SEC,
                       "fontFamily": "Inter,sans-serif",
                       "marginBottom": "20px", "lineHeight": "1.5"},
            ),

            # Radar + summary row
            top_row,

            # Individual force detail cards
            *force_cards,

            # HHI section
            html.Div(hhi_section, style={"marginTop": "8px"}),
        ],
    )

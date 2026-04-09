"""Narwhal Capital Management — Plotly theme + color constants."""
import plotly.graph_objects as go
import plotly.io as pio

# ── Brand colors ──────────────────────────────────────────────────────────────
ORANGE        = "#C87122"
ORANGE_DIM    = "rgba(200,113,34,0.15)"
BG_BASE       = "#0D1117"
BG_SURFACE    = "#141B24"
BG_RAISED     = "#1C2633"
BG_BORDER     = "#2A3441"
TEXT_PRIMARY  = "#E6EDF3"
TEXT_SEC      = "#8B949E"
TEXT_MUTED    = "#484F58"
UP            = "#2EA043"
UP_DIM        = "rgba(46,160,67,0.15)"
DOWN          = "#F85149"
DOWN_DIM      = "rgba(248,81,73,0.15)"
TEAL          = "#1B6CA8"
SAND          = "#C9A96E"
YELLOW        = "#F0AD4E"

COLORWAY = [ORANGE, TEAL, UP, DOWN, SAND, YELLOW, "#9B59B6", "#1ABC9C"]

# ── Plotly template ───────────────────────────────────────────────────────────
_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor=BG_SURFACE,
        plot_bgcolor=BG_SURFACE,
        font=dict(family="Inter, -apple-system, sans-serif", color=TEXT_PRIMARY, size=12),
        title=dict(font=dict(size=14, color=TEXT_PRIMARY, weight=600), x=0, xanchor="left", pad=dict(l=4, b=4)),
        xaxis=dict(gridcolor=BG_BORDER, linecolor=BG_BORDER, zerolinecolor=BG_BORDER,
                   tickfont=dict(color=TEXT_SEC, size=11), showgrid=True, zeroline=False),
        yaxis=dict(gridcolor=BG_BORDER, linecolor=BG_BORDER, zerolinecolor=BG_BORDER,
                   tickfont=dict(color=TEXT_SEC, size=11), showgrid=True, zeroline=False),
        colorway=COLORWAY,
        hoverlabel=dict(bgcolor=BG_RAISED, bordercolor=BG_BORDER,
                        font=dict(family="Inter, sans-serif", color=TEXT_PRIMARY, size=12)),
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor=BG_BORDER, borderwidth=1,
                    font=dict(color=TEXT_SEC, size=11)),
        margin=dict(t=36, r=16, b=40, l=56),
        hovermode="x unified",
    )
)
pio.templates["narwhal"] = _TEMPLATE
pio.templates.default = "narwhal"

# ── Re-export for convenience ─────────────────────────────────────────────────
__all__ = [
    "ORANGE","ORANGE_DIM","BG_BASE","BG_SURFACE","BG_RAISED","BG_BORDER",
    "TEXT_PRIMARY","TEXT_SEC","TEXT_MUTED","UP","UP_DIM","DOWN","DOWN_DIM",
    "TEAL","SAND","YELLOW","COLORWAY",
]

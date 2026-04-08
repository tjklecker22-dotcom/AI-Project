"""Top-level Dash layout — header + tab container."""
import base64
from dash import html, dcc
from components.header import build_header

# ---------------------------------------------------------------------------
# SVG assets embedded as base64 data URIs.
# Dash 4.x removed dangerouslySetInnerHTML from html.Div, so we embed SVGs
# as <img src="data:image/svg+xml;base64,..."> instead.  This is fully
# equivalent visually and works across all Dash versions.
# ---------------------------------------------------------------------------

_NARWHAL_LOADER_SVG_RAW = (
    '<svg id="narwhal-loader-svg" xmlns="http://www.w3.org/2000/svg"'
    ' viewBox="0 0 90 40" width="90" height="40">'
    '<ellipse cx="54" cy="20" rx="26" ry="13" fill="#C87122"/>'
    '<polygon points="28,20 4,16 28,19" fill="#E8A060"/>'
    '<polygon points="80,20 90,8 90,32" fill="#A85E1A"/>'
    '<polygon points="46,7 40,0 36,7" fill="#A85E1A"/>'
    '<circle cx="34" cy="16" r="2.2" fill="#0D1117"/>'
    '<circle cx="34.6" cy="15.4" r="0.7" fill="#fff"/>'
    '<circle cx="22" cy="16" r="1.5" fill="rgba(200,113,34,0.5)"/>'
    '<circle cx="16" cy="19" r="1" fill="rgba(200,113,34,0.35)"/>'
    '<circle cx="10" cy="14" r="0.7" fill="rgba(200,113,34,0.25)"/>'
    '</svg>'
)

_NARWHAL_WATERMARK_SVG_RAW = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"'
    ' width="400" height="200">'
    '<ellipse cx="230" cy="100" rx="140" ry="70" fill="rgba(200,113,34,0.04)"/>'
    '<polygon points="90,100 10,82 90,96" fill="rgba(200,113,34,0.04)"/>'
    '<polygon points="370,100 400,50 400,150" fill="rgba(200,113,34,0.04)"/>'
    '<polygon points="190,30 160,0 145,30" fill="rgba(200,113,34,0.04)"/>'
    '<circle cx="155" cy="82" r="10" fill="rgba(200,113,34,0.04)"/>'
    '</svg>'
)


def _svg_data_uri(svg_raw: str) -> str:
    """Return a base64-encoded data URI for an inline SVG string."""
    return "data:image/svg+xml;base64," + base64.b64encode(svg_raw.encode()).decode()


_LOADER_SRC    = _svg_data_uri(_NARWHAL_LOADER_SVG_RAW)
_WATERMARK_SRC = _svg_data_uri(_NARWHAL_WATERMARK_SVG_RAW)


def build_layout() -> html.Div:
    return html.Div([
        # Header bar (sticky, z-index 2000 in CSS)
        build_header(),

        # Hidden store for fetched data (JSON-serialised summary)
        dcc.Store(id="ticker-store", storage_type="session"),

        # Watermark — positioned behind everything, pointer-events:none
        html.Div(
            id="narwhal-watermark",
            children=html.Img(
                src=_WATERMARK_SRC,
                style={"width": "400px", "height": "200px", "display": "block"},
                alt="",
            ),
        ),

        # Main content area — no dcc.Loading wrapper to prevent overlay blocking
        html.Div(id="main-content", children=[

            # Custom narwhal loading bar — shown/hidden via callback
            html.Div(id="narwhal-loading-bar", children=[
                html.Div(className="narwhal-swim-track", children=[
                    html.Div(
                        className="narwhal-swimmer",
                        children=html.Img(
                            src=_LOADER_SRC,
                            style={"width": "90px", "height": "40px", "display": "block"},
                            alt="",
                        ),
                    ),
                ]),
                html.Div("Loading Narwhal Insights…", className="narwhal-loading-label"),
            ], style={"display": "none"}),  # hidden by default; shown during fetch

            # Actual page content
            html.Div(id="page-content"),
        ]),

        # Interval for timestamp refresh
        dcc.Interval(id="clock-interval", interval=60_000, n_intervals=0),
    ])

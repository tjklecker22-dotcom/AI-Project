"""Top-level Dash layout — header + tab container."""
from dash import html, dcc
from components.header import build_header

# Narwhal SVG used as the animated swimming loader
_NARWHAL_LOADER_SVG = """
<svg id="narwhal-loader-svg" xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 90 40" width="90" height="40">
  <!-- Body -->
  <ellipse cx="54" cy="20" rx="26" ry="13" fill="#C87122"/>
  <!-- Tusk -->
  <polygon points="28,20 4,16 28,19" fill="#E8A060"/>
  <!-- Tail fluke -->
  <polygon points="80,20 90,8 90,32" fill="#A85E1A"/>
  <!-- Dorsal fin -->
  <polygon points="46,7 40,0 36,7" fill="#A85E1A"/>
  <!-- Eye -->
  <circle cx="34" cy="16" r="2.2" fill="#0D1117"/>
  <circle cx="34.6" cy="15.4" r="0.7" fill="#fff"/>
  <!-- Bubbles -->
  <circle cx="22" cy="16" r="1.5" fill="rgba(200,113,34,0.5)"/>
  <circle cx="16" cy="19" r="1" fill="rgba(200,113,34,0.35)"/>
  <circle cx="10" cy="14" r="0.7" fill="rgba(200,113,34,0.25)"/>
</svg>
"""

# Subtle watermark SVG (large, low-opacity narwhal in background)
_NARWHAL_WATERMARK_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"
     width="400" height="200" style="display:block;">
  <ellipse cx="230" cy="100" rx="140" ry="70" fill="rgba(200,113,34,0.04)"/>
  <polygon points="90,100 10,82 90,96" fill="rgba(200,113,34,0.04)"/>
  <polygon points="370,100 400,50 400,150" fill="rgba(200,113,34,0.04)"/>
  <polygon points="190,30 160,0 145,30" fill="rgba(200,113,34,0.04)"/>
  <circle cx="155" cy="82" r="10" fill="rgba(200,113,34,0.04)"/>
</svg>
"""


def build_layout() -> html.Div:
    return html.Div([
        # Header bar (sticky, z-index 2000 in CSS)
        build_header(),

        # Hidden store for fetched data (JSON-serialised summary)
        dcc.Store(id="ticker-store", storage_type="session"),

        # Watermark — positioned behind everything, pointer-events:none
        html.Div(
            id="narwhal-watermark",
            dangerouslySetInnerHTML={"__html": _NARWHAL_WATERMARK_SVG},
        ),

        # Main content area — no dcc.Loading wrapper to prevent overlay blocking
        html.Div(id="main-content", children=[

            # Custom narwhal loading bar — shown/hidden via callback
            html.Div(id="narwhal-loading-bar", children=[
                html.Div(className="narwhal-swim-track", children=[
                    html.Div(
                        className="narwhal-swimmer",
                        dangerouslySetInnerHTML={"__html": _NARWHAL_LOADER_SVG},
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

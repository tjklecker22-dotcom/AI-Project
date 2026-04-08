"""Top-level Dash layout — header + sidebar + main content."""
import base64
from dash import html, dcc
from components.header import build_header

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


def _svg_data_uri(svg_raw: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg_raw.encode()).decode()


_LOADER_SRC = _svg_data_uri(_NARWHAL_LOADER_SVG_RAW)


def build_layout() -> html.Div:
    return html.Div(id="app-shell", children=[
        # ── Sticky header bar ─────────────────────────────────────────────
        build_header(),

        # ── Body: sidebar + main ──────────────────────────────────────────
        html.Div(id="app-body", children=[

            # ── Sidebar ──────────────────────────────────────────────────
            html.Div(id="sidebar", children=[
                html.Div(className="sidebar-section", children=[
                    html.Label("Ticker Symbol", className="sidebar-label"),
                    dcc.Input(
                        id="ticker-input",
                        type="text",
                        value="",
                        placeholder="e.g. AAPL",
                        maxLength=10,
                        debounce=False,
                        autoFocus=True,
                        className="sidebar-ticker-input",
                        style={"textTransform": "uppercase"},
                    ),
                    html.Button(
                        "Analyze",
                        id="analyze-btn",
                        className="sidebar-analyze-btn",
                        n_clicks=0,
                    ),
                ]),

                # Recent tickers hint
                html.Div(className="sidebar-section sidebar-hint", children=[
                    html.Span("Examples:", className="sidebar-hint-label"),
                    html.Div(className="sidebar-chips", children=[
                        html.Span("AAPL", className="sidebar-chip", id="chip-AAPL"),
                        html.Span("AMZN", className="sidebar-chip", id="chip-AMZN"),
                        html.Span("TSM",  className="sidebar-chip", id="chip-TSM"),
                        html.Span("LIN",  className="sidebar-chip", id="chip-LIN"),
                    ]),
                ]),

                html.Hr(className="sidebar-divider"),

                # Sidebar footer
                html.Div(className="sidebar-footer", children=[
                    html.Span("Powered by yFinance + SEC EDGAR",
                              className="sidebar-footer-text"),
                ]),
            ]),

            # ── Main content ─────────────────────────────────────────────
            html.Div(id="main-content", children=[

                # Swimming narwhal loader
                html.Div(id="narwhal-loading-bar", children=[
                    html.Div(className="narwhal-swim-track", children=[
                        html.Div(
                            className="narwhal-swimmer",
                            children=html.Img(
                                src=_LOADER_SRC,
                                style={"width": "90px", "height": "40px",
                                       "display": "block"},
                                alt="",
                            ),
                        ),
                    ]),
                    html.Div("Loading Narwhal Insights…",
                             className="narwhal-loading-label"),
                ], style={"display": "none"}),

                # Page content
                html.Div(id="page-content",
                         children=html.Div(className="welcome-msg", children=[
                             html.H2("Welcome to Narwhal Equity Research",
                                     className="welcome-title"),
                             html.P("Enter a ticker symbol in the sidebar and click Analyze.",
                                    className="welcome-sub"),
                         ])),
            ]),
        ]),

        # Clock interval
        dcc.Interval(id="clock-interval", interval=60_000, n_intervals=0),
    ])

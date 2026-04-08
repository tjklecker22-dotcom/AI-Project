"""Top header bar with Narwhal logo, ticker input, timestamp."""
from dash import html, dcc
from datetime import datetime


def build_header() -> html.Div:
    return html.Div(id="narwhal-header", children=[
        # ── Left: logo + brand ─────────────────────────────────────────────
        html.Div(className="logo-wrap", children=[
            html.Img(src="/assets/logo-header.png", className="logo",
                     alt="Narwhal Capital Management"),
            html.Span("EQUITY RESEARCH TERMINAL", className="brand-text"),
        ]),

        # ── Center: ticker input (dcc.Input for proper Dash State binding) ─
        html.Div(className="ticker-input-wrap", children=[
            dcc.Input(
                id="ticker-input",
                type="text",
                value="AAPL",
                placeholder="Ticker…",
                maxLength=10,
                debounce=False,
                autoFocus=False,
                style={"textTransform": "uppercase"},
            ),
            html.Button(
                children="Analyze",
                id="analyze-btn",
                className="search-btn",
            ),
        ]),

        # ── Right: timestamp ───────────────────────────────────────────────
        html.Div(className="header-right", children=[
            html.Span(id="header-timestamp",
                      children=datetime.now().strftime("%b %d, %Y  %I:%M %p")),
            html.Span("narwhalcapital.com",
                      style={"color": "rgba(255,255,255,0.5)", "fontSize": "11px"}),
        ]),
    ])

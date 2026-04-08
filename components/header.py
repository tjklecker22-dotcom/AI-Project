"""Top header bar with Narwhal logo, ticker input, timestamp."""
from dash import html, dcc
from datetime import datetime


def build_header() -> html.Div:
    return html.Div(id="narwhal-header", children=[
        # Left: logo + brand
        html.Div(className="logo-wrap", children=[
            html.Img(src="/assets/logo-header.png", className="logo",
                     alt="Narwhal Capital Management"),
            html.Span("EQUITY RESEARCH TERMINAL", className="brand-text"),
        ]),
        # Center: ticker input
        html.Div(className="ticker-input-wrap", children=[
            html.Input(id="ticker-input", type="text", value="AMRZ",
                       placeholder="Ticker…", maxLength=10,
                       style={"textTransform": "uppercase"}),
            html.Button("Analyze", id="analyze-btn", className="search-btn"),
        ]),
        # Right: timestamp + watermark
        html.Div(className="header-right", children=[
            html.Span(id="header-timestamp",
                      children=datetime.now().strftime("%b %d, %Y  %I:%M %p")),
            html.Span("narwhalcapital.com",
                      style={"color":"rgba(255,255,255,0.5)","fontSize":"11px"}),
        ]),
    ])

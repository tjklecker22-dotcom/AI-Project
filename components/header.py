"""Top header bar — brand only. Ticker input lives in the sidebar."""
from dash import html
from datetime import datetime


def build_header() -> html.Div:
    return html.Div(id="narwhal-header", children=[
        html.Div(className="logo-wrap", children=[
            html.Img(src="/assets/logo-header.png", className="logo",
                     alt="Narwhal Capital Management"),
            html.Span("EQUITY RESEARCH TERMINAL", className="brand-text"),
        ]),
        html.Div(className="header-right", children=[
            html.Span(id="header-timestamp",
                      children=datetime.now().strftime("%b %d, %Y  %I:%M %p")),
            html.Span("narwhalcapital.com",
                      style={"color": "rgba(255,255,255,0.5)", "fontSize": "11px"}),
        ]),
    ])

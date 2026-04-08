"""Top header bar with Narwhal logo, ticker input, timestamp."""
from dash import html, dcc
from datetime import datetime

# Inline narwhal SVG silhouette used as icon prefix and button decoration
NARWHAL_SVG_SMALL = html.Span(
    dangerouslySetInnerHTML={"__html": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 32" '
        'width="22" height="11" fill="#fff" style="vertical-align:middle;opacity:0.85;">'
        # Body
        '<ellipse cx="36" cy="16" rx="20" ry="9"/>'
        # Tusk (forward-pointing horn)
        '<polygon points="16,16 4,13 16,14"/>'
        # Tail fluke
        '<polygon points="56,16 64,8 64,24"/>'
        # Fin
        '<polygon points="30,7 26,0 22,7"/>'
        # Eye
        '<circle cx="20" cy="13" r="1.5" fill="#0D1117"/>'
        '</svg>'
    )},
    style={"display": "inline-flex", "alignItems": "center", "lineHeight": "0"},
)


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
            # Narwhal icon prefix inside the input wrapper
            html.Span(className="ticker-prefix-icon", children=[NARWHAL_SVG_SMALL]),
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
                children=[NARWHAL_SVG_SMALL, " Analyze"],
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

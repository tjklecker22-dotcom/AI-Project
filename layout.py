"""
Narwhal Capital Management — Top-level Dash layout.
Header + sticky sidebar + main content area.

Default state: animated narwhal welcome illustration — NO data, NO charts,
NO callbacks fire until a valid ticker is entered + submitted.
"""
import base64
from dash import html, dcc


# ── Narwhal SVG assets ────────────────────────────────────────────────────────

# Full welcoming narwhal for the splash screen (swimming, bubbles, detailed)
_WELCOME_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200" width="320" height="160">
  <defs>
    <radialGradient id="bodyGrad" cx="55%" cy="45%" r="50%">
      <stop offset="0%" stop-color="#E8A060"/>
      <stop offset="100%" stop-color="#A85E1A"/>
    </radialGradient>
    <radialGradient id="bellyGrad" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#F5C88A"/>
      <stop offset="100%" stop-color="#C87122"/>
    </radialGradient>
  </defs>

  <!-- Tusk / horn -->
  <line x1="62" y1="88" x2="10" y2="64" stroke="#FF6200" stroke-width="3.5"
        stroke-linecap="round"/>
  <line x1="62" y1="88" x2="10" y2="64" stroke="rgba(255,98,0,0.3)" stroke-width="7"
        stroke-linecap="round"/>

  <!-- Tail flukes -->
  <path d="M300,98 C320,75 348,68 355,80 C360,88 348,95 335,93 C360,100 365,115 350,118 C338,120 318,112 300,100 Z"
        fill="#A85E1A"/>

  <!-- Body -->
  <ellipse cx="188" cy="95" rx="138" ry="52" fill="url(#bodyGrad)"/>

  <!-- Belly lighter patch -->
  <ellipse cx="180" cy="105" rx="95" ry="28" fill="url(#bellyGrad)" opacity="0.6"/>

  <!-- Dorsal fin -->
  <path d="M185,43 C195,20 215,18 220,40 L195,48 Z" fill="#A85E1A"/>

  <!-- Pectoral fin -->
  <path d="M130,100 C115,118 98,122 95,112 C92,103 108,94 130,95 Z" fill="#A85E1A"/>

  <!-- Eye -->
  <circle cx="82" cy="86" r="7" fill="#0D1117"/>
  <circle cx="80" cy="84" r="2.5" fill="white"/>
  <circle cx="84" cy="88" r="1" fill="white" opacity="0.7"/>

  <!-- Mouth smile -->
  <path d="M70,96 Q80,104 90,96" stroke="#7A3A0A" stroke-width="2"
        fill="none" stroke-linecap="round"/>

  <!-- Blowhole -->
  <ellipse cx="160" cy="44" rx="8" ry="4" fill="#8B4513" opacity="0.7"/>

  <!-- Bubbles (animated) -->
  <circle cx="40" cy="70" r="4" fill="none" stroke="rgba(0,180,216,0.6)" stroke-width="1.5">
    <animate attributeName="cy" values="70;40;20" dur="2.5s" repeatCount="indefinite"/>
    <animate attributeName="opacity" values="0.8;0.4;0" dur="2.5s" repeatCount="indefinite"/>
    <animate attributeName="r" values="4;6;8" dur="2.5s" repeatCount="indefinite"/>
  </circle>
  <circle cx="28" cy="78" r="2.5" fill="none" stroke="rgba(0,180,216,0.5)" stroke-width="1.2">
    <animate attributeName="cy" values="78;55;30" dur="3.2s" repeatCount="indefinite" begin="0.5s"/>
    <animate attributeName="opacity" values="0.7;0.3;0" dur="3.2s" repeatCount="indefinite" begin="0.5s"/>
  </circle>
  <circle cx="52" cy="62" r="3" fill="none" stroke="rgba(0,180,216,0.4)" stroke-width="1">
    <animate attributeName="cy" values="62;38;15" dur="2.8s" repeatCount="indefinite" begin="1s"/>
    <animate attributeName="opacity" values="0.6;0.3;0" dur="2.8s" repeatCount="indefinite" begin="1s"/>
  </circle>
  <circle cx="18" cy="85" r="1.8" fill="none" stroke="rgba(255,98,0,0.4)" stroke-width="1">
    <animate attributeName="cy" values="85;60;35" dur="3.5s" repeatCount="indefinite" begin="0.8s"/>
    <animate attributeName="opacity" values="0.5;0.2;0" dur="3.5s" repeatCount="indefinite" begin="0.8s"/>
  </circle>

  <!-- Water ripple lines -->
  <path d="M0,150 Q50,140 100,150 Q150,160 200,150 Q250,140 300,150 Q350,160 400,150"
        stroke="rgba(0,180,216,0.2)" stroke-width="1.5" fill="none">
    <animate attributeName="d"
      values="M0,150 Q50,140 100,150 Q150,160 200,150 Q250,140 300,150 Q350,160 400,150;
              M0,155 Q50,145 100,155 Q150,165 200,155 Q250,145 300,155 Q350,165 400,155;
              M0,150 Q50,140 100,150 Q150,160 200,150 Q250,140 300,150 Q350,160 400,150"
      dur="3s" repeatCount="indefinite"/>
  </path>
  <path d="M0,162 Q60,152 120,162 Q180,172 240,162 Q300,152 360,162 Q380,166 400,162"
        stroke="rgba(0,180,216,0.12)" stroke-width="1" fill="none">
    <animate attributeName="d"
      values="M0,162 Q60,152 120,162 Q180,172 240,162 Q300,152 360,162 Q380,166 400,162;
              M0,158 Q60,148 120,158 Q180,168 240,158 Q300,148 360,158 Q380,162 400,158;
              M0,162 Q60,152 120,162 Q180,172 240,162 Q300,152 360,162 Q380,166 400,162"
      dur="4s" repeatCount="indefinite" begin="0.5s"/>
  </path>
</svg>
"""

# Small narwhal for header logo
_HEADER_LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 60 30" width="44" height="22">
  <line x1="9" y1="13" x2="1" y2="8" stroke="#FF6200" stroke-width="2.2" stroke-linecap="round"/>
  <path d="M50,15 C56,10 60,9 60,13 C60,17 55,17 50,16 Z" fill="#A85E1A"/>
  <ellipse cx="31" cy="15" rx="22" ry="8" fill="#C87122"/>
  <ellipse cx="29" cy="17" rx="14" ry="4" fill="#E8A060" opacity="0.6"/>
  <path d="M28,7 C31,2 35,2 35,7 L30,9 Z" fill="#A85E1A"/>
  <circle cx="13" cy="13" r="3" fill="#0D1117"/>
  <circle cx="12" cy="12" r="1" fill="white"/>
</svg>
"""

# Small swimmer for the loading animation
_SWIMMER_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 90 40" width="90" height="40">
  <line x1="18" y1="19" x2="2" y2="13" stroke="#FF6200" stroke-width="2.5" stroke-linecap="round"/>
  <path d="M74,20 C82,14 88,13 88,18 C88,23 82,22 74,21 Z" fill="#A85E1A"/>
  <ellipse cx="48" cy="20" rx="30" ry="12" fill="#C87122"/>
  <ellipse cx="45" cy="23" rx="20" ry="6" fill="#E8A060" opacity="0.55"/>
  <path d="M43,8 C47,2 53,2 53,9 L47,11 Z" fill="#A85E1A"/>
  <circle cx="22" cy="18" r="4" fill="#0D1117"/>
  <circle cx="21" cy="17" r="1.4" fill="white"/>
  <path d="M20,23 Q25,27 30,23" stroke="#7A3A0A" stroke-width="1.5" fill="none" stroke-linecap="round"/>
</svg>
"""

# Watermark narwhal (bottom-right, low opacity)
_WATERMARK_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60" width="120" height="60">
  <line x1="18" y1="28" x2="2" y2="18" stroke="#FF6200" stroke-width="3" stroke-linecap="round"/>
  <path d="M98,30 C112,20 120,18 120,26 C120,34 112,33 98,31 Z" fill="#A85E1A"/>
  <ellipse cx="62" cy="30" rx="44" ry="18" fill="#C87122"/>
  <ellipse cx="58" cy="35" rx="30" ry="9" fill="#E8A060" opacity="0.5"/>
  <path d="M55,12 C60,2 70,2 70,13 L61,16 Z" fill="#A85E1A"/>
  <circle cx="26" cy="27" r="6" fill="#0D1117"/>
  <circle cx="24" cy="25" r="2" fill="white"/>
</svg>
"""


def _b64(svg: str) -> str:
    """Encode SVG string as a base64 data URI (safe for Dash 4.x html.Img src)."""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.strip().encode()).decode()


_WELCOME_SRC   = _b64(_WELCOME_SVG)
_HEADER_SRC    = _b64(_HEADER_LOGO_SVG)
_SWIMMER_SRC   = _b64(_SWIMMER_SVG)
_WATERMARK_SRC = _b64(_WATERMARK_SVG)


# ── Header ────────────────────────────────────────────────────────────────────

def _build_header() -> html.Div:
    from datetime import datetime
    return html.Div(
        id="narwhal-header",
        children=[
            html.Div(className="logo-wrap", children=[
                html.Img(src=_HEADER_SRC, className="logo-svg", alt="Narwhal"),
                html.Div(className="brand-stack", children=[
                    html.Span("NARWHAL CAPITAL", className="brand-name"),
                    html.Span("EQUITY RESEARCH TERMINAL", className="brand-sub"),
                ]),
            ]),
            html.Div(className="header-right", children=[
                html.Span(id="header-timestamp",
                          children=datetime.now().strftime("%b %d, %Y  %I:%M %p")),
                html.Span("narwhalcapital.com",
                          className="header-domain"),
            ]),
        ],
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────

def _build_sidebar() -> html.Div:
    return html.Div(
        id="sidebar",
        children=[
            # Ticker input section
            html.Div(className="sidebar-section", children=[
                html.Label("TICKER SYMBOL", className="sidebar-label"),
                html.Div(className="ticker-input-wrap", id="ticker-input-wrap",
                         style={"position": "relative", "zIndex": 2100},
                         children=[
                    dcc.Input(
                        id="ticker-input",
                        type="text",
                        value="",
                        placeholder="e.g. AAPL",
                        maxLength=10,
                        debounce=False,
                        autoFocus=True,
                        n_submit=0,
                        className="sidebar-ticker-input",
                        style={
                            "textTransform": "uppercase",
                            "zIndex": 2100,
                            "position": "relative",
                            "pointerEvents": "auto",
                        },
                    ),
                    html.Div(id="ticker-validation-icon", className="ticker-validation-icon"),
                ]),
                # Validation message
                html.Div(id="ticker-error-msg", className="ticker-error-msg",
                         style={"display": "none"}),
                html.Button(
                    children=[
                        html.Span("🐋", style={"fontSize": "14px", "marginRight": "6px"}),
                        html.Span("Dive In"),
                    ],
                    id="analyze-btn",
                    className="sidebar-analyze-btn",
                    n_clicks=0,
                ),
            ]),

            # Example ticker chips
            html.Div(className="sidebar-section sidebar-hint", children=[
                html.Span("Examples:", className="sidebar-hint-label"),
                html.Div(className="sidebar-chips", children=[
                    html.Span("AAPL", className="sidebar-chip", id="chip-AAPL",
                              **{"data-ticker": "AAPL"}),
                    html.Span("AMZN", className="sidebar-chip", id="chip-AMZN",
                              **{"data-ticker": "AMZN"}),
                    html.Span("TSM",  className="sidebar-chip", id="chip-TSM",
                              **{"data-ticker": "TSM"}),
                    html.Span("LIN",  className="sidebar-chip", id="chip-LIN",
                              **{"data-ticker": "LIN"}),
                ]),
            ]),

            html.Hr(className="sidebar-divider"),

            # Data source info
            html.Div(className="sidebar-section", children=[
                html.Span("Data Sources", className="sidebar-label"),
                html.Div(className="source-badges", children=[
                    html.Span("yFinance",   className="source-badge"),
                    html.Span("SEC EDGAR",  className="source-badge"),
                    html.Span("FRED / BLS", className="source-badge"),
                    html.Span("Treasury",   className="source-badge"),
                ]),
            ]),

            html.Hr(className="sidebar-divider"),

            # Sidebar footer
            html.Div(className="sidebar-footer", children=[
                html.Span("Narwhal Capital Management",
                          className="sidebar-footer-brand"),
                html.Span("For informational purposes only. Not financial advice.",
                          className="sidebar-footer-text"),
            ]),
        ],
    )


# ── Welcome splash ────────────────────────────────────────────────────────────

def _build_welcome() -> html.Div:
    return html.Div(
        className="welcome-screen",
        children=[
            # Watermark (bottom-right, behind content)
            html.Img(
                src=_WATERMARK_SRC,
                className="watermark-narwhal",
                alt="",
            ),

            # Centered narwhal illustration
            html.Div(className="welcome-illustration", children=[
                html.Img(
                    src=_WELCOME_SRC,
                    className="welcome-narwhal-img",
                    alt="Narwhal",
                ),
            ]),

            # Welcome text
            html.H1("Welcome to Narwhal Insights", className="welcome-title"),
            html.P(
                "Enter a ticker symbol in the sidebar and press Enter or click Dive In.",
                className="welcome-sub",
            ),

            # Feature pills
            html.Div(className="welcome-features", children=[
                html.Span("Overview & KPIs",    className="feature-pill"),
                html.Span("Financial Statements", className="feature-pill"),
                html.Span("Analyst Coverage",    className="feature-pill"),
                html.Span("Porter's 5 Forces",   className="feature-pill"),
                html.Span("Macro & FRED Data",   className="feature-pill"),
                html.Span("SEC EDGAR",           className="feature-pill"),
            ]),
        ],
    )


# ── Loading state ─────────────────────────────────────────────────────────────

def _build_loading_state() -> html.Div:
    return html.Div(
        id="narwhal-loading-bar",
        children=[
            html.Div(className="narwhal-swim-track", children=[
                html.Div(
                    className="narwhal-swimmer",
                    children=html.Img(
                        src=_SWIMMER_SRC,
                        style={"width": "90px", "height": "40px", "display": "block"},
                        alt="",
                    ),
                ),
            ]),
            html.Div("Gathering Narwhal Insights…", className="narwhal-loading-label"),
        ],
        style={"display": "none"},
    )


# ── Root layout ───────────────────────────────────────────────────────────────

def build_layout() -> html.Div:
    return html.Div(
        id="app-shell",
        children=[
            # ── Sticky header ──────────────────────────────────────────────────
            _build_header(),

            # ── Body: sidebar + main ───────────────────────────────────────────
            html.Div(id="app-body", children=[

                # ── Sidebar ───────────────────────────────────────────────────
                _build_sidebar(),

                # ── Main content ──────────────────────────────────────────────
                html.Div(id="main-content", children=[

                    # Swimming narwhal loader (hidden until analysis triggered)
                    _build_loading_state(),

                    # Page content — default is the welcome screen
                    html.Div(
                        id="page-content",
                        children=_build_welcome(),
                    ),
                ]),
            ]),

            # ── Hidden stores and intervals ────────────────────────────────────
            dcc.Interval(id="clock-interval", interval=60_000, n_intervals=0),

            # JS: chip click → populate input + submit; Enter key on input → click btn
            html.Script("""
(function() {
  function ready(fn) {
    if (document.readyState !== 'loading') fn();
    else document.addEventListener('DOMContentLoaded', fn);
  }
  ready(function() {
    // Chip click → set input value + trigger Analyze
    document.querySelectorAll('.sidebar-chip').forEach(function(chip) {
      chip.addEventListener('click', function() {
        var ticker = chip.getAttribute('data-ticker') || chip.textContent.trim();
        var inp = document.getElementById('ticker-input');
        if (inp) {
          var nativeInputValueSetter = Object.getOwnPropertyDescriptor(
            window.HTMLInputElement.prototype, 'value').set;
          nativeInputValueSetter.call(inp, ticker);
          inp.dispatchEvent(new Event('input', { bubbles: true }));
          setTimeout(function() {
            var btn = document.getElementById('analyze-btn');
            if (btn) btn.click();
          }, 80);
        }
      });
    });
  });
})();
"""),
        ],
    )

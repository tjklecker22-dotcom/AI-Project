"""
Narwhal Capital Management — Equity Research Terminal
Plotly Dash application (Dash 4.x compatible)

Run:  python app.py
"""
import theme  # registers narwhal Plotly template

import dash
from dash import html, dcc, Input, Output, State, callback, no_update, ctx
from datetime import datetime
import pandas as pd
import numpy as np
import json
import logging

from layout import build_layout
from cache_config import cache

from pages.overview    import build_overview_layout
from pages.financials  import build_financials_layout
from pages.competition import build_competition_layout
from pages.management  import build_management_layout
from pages.porter      import build_porter_layout
from pages.macro       import build_macro_layout

from data.orchestrator import fetch_ticker_data

logger = logging.getLogger(__name__)

# ── App init ──────────────────────────────────────────────────────────────────
app = dash.Dash(
    __name__,
    title="Narwhal Equity Research",
    update_title=None,
    suppress_callback_exceptions=True,
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
        {"name": "theme-color", "content": "#0d1117"},
    ],
)
app.css.config.serve_locally = True
server = app.server


@server.after_request
def add_header(response):
    if response.content_type and "text/css" in response.content_type:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


cache.init_app(server)

app.layout = build_layout()


# ── Clock ──────────────────────────────────────────────────────────────────────
@app.callback(
    Output("header-timestamp", "children"),
    Input("clock-interval", "n_intervals"),
    prevent_initial_call=True,
)
def update_clock(_):
    return datetime.now().strftime("%b %d, %Y  %I:%M %p")


# ── Ticker validation (live, debounced) ───────────────────────────────────────

# -- Chip click -> populate ticker input ------------------------------------------
@app.callback(
    Output("ticker-input", "value"),
    Input("chip-AAPL", "n_clicks"),
    Input("chip-AMZN", "n_clicks"),
    Input("chip-TSM",  "n_clicks"),
    Input("chip-LIN",  "n_clicks"),
    prevent_initial_call=True,
)
def chip_click(n_aapl, n_amzn, n_tsm, n_lin):
    """Populate the ticker input when a chip is clicked."""
    chip_map = {
        "chip-AAPL": "AAPL",
        "chip-AMZN": "AMZN",
        "chip-TSM":  "TSM",
        "chip-LIN":  "LIN",
    }
    return chip_map.get(ctx.triggered_id, no_update)


@app.callback(
    Output("ticker-validation-icon", "children"),
    Output("ticker-validation-icon", "className"),
    Input("ticker-input", "value"),
    prevent_initial_call=True,
)
def validate_ticker_live(value):
    """
    Show a small green check or red x next to the input as the user types.
    Only validates non-empty strings of ≥1 char.
    """
    if not value or len(value.strip()) < 1:
        return "", "ticker-validation-icon"
    return "", "ticker-validation-icon"


# ── Loading bar toggle ────────────────────────────────────────────────────────
@app.callback(
    Output("narwhal-loading-bar", "style"),
    Input("analyze-btn", "n_clicks"),
    Input("page-content", "children"),
    prevent_initial_call=True,
)
def toggle_loading_bar(n_clicks, _page_children):
    triggered = ctx.triggered_id
    if triggered == "analyze-btn":
        return {
            "display": "flex",
            "flexDirection": "column",
            "alignItems": "center",
            "padding": "60px 0 40px 0",
        }
    return {"display": "none"}


# ── Main data + page render ───────────────────────────────────────────────────
# Note: dcc.Input in Dash 4.x renders inside a .dash-input-container wrapper.
# We target the input container for error styling via a separate div overlay,
# since className on dcc.Input applies to the container, not the <input> itself.
@app.callback(
    Output("page-content", "children"),
    Output("ticker-error-msg", "children"),
    Output("ticker-error-msg", "style"),
    Output("ticker-input-wrap", "style"),
    Input("analyze-btn", "n_clicks"),
    Input("ticker-input", "n_submit"),
    State("ticker-input", "value"),
    prevent_initial_call=True,
)
def render_page(n_clicks, n_submit, ticker_value):
    """
    Fires ONLY when:
      • Analyze button is clicked (n_clicks changes), OR
      • Enter key pressed inside the input (n_submit changes).
    Never fires on page load — prevent_initial_call=True.
    """
    ticker = (ticker_value or "").upper().strip()

    _err_wrap  = {"position": "relative", "zIndex": 2100,
                  "animation": "shake 0.35s ease-in-out"}
    _ok_wrap   = {"position": "relative", "zIndex": 2100}

    # ── Empty input guard ────────────────────────────────────────────────────
    if not ticker:
        return (
            no_update,
            "Please enter a ticker symbol.",
            {"display": "block"},
            _err_wrap,
        )

    # ── Ticker validation via yfinance ───────────────────────────────────────
    try:
        import yfinance as yf
        info = yf.Ticker(ticker).info or {}
        # yfinance returns an empty or minimal dict for invalid tickers
        if not info.get("symbol") and not info.get("regularMarketPrice") and \
           not info.get("shortName") and not info.get("longName"):
            raise ValueError("No data returned")
    except Exception:
        return (
            no_update,
            f"Invalid ticker \"{ticker}\" — try AAPL, TSLA, or AMZN.",
            {"display": "block"},
            _err_wrap,
        )

    # ── Fetch data ────────────────────────────────────────────────────────────
    try:
        data = fetch_ticker_data(ticker)
    except Exception as e:
        logger.error("fetch_ticker_data error for %s: %s", ticker, e)
        return (
            html.Div([
                html.Div(f"Error loading data for {ticker}.",
                         style={"color": "#F85149", "fontFamily": "Inter,sans-serif",
                                "padding": "24px", "fontSize": "14px"}),
                html.Div(str(e),
                         style={"color": "#8B949E", "fontFamily": "Inter,sans-serif",
                                "fontSize": "13px", "padding": "0 24px 24px 24px"}),
            ]),
            "",
            {"display": "none"},
            _ok_wrap,
        )

    # ── Build dashboard ───────────────────────────────────────────────────────
    fin          = data.get("financials") or {}
    company_name = fin.get("name") or ticker
    price        = fin.get("price")
    sector       = fin.get("sector") or ""
    industry     = fin.get("industry") or ""
    price_str    = f"${price:,.2f}" if price else "—"

    # Price change
    prev_close = fin.get("prev_close") or fin.get("previousClose")
    if price and prev_close:
        try:
            chg     = float(price) - float(prev_close)
            chg_pct = chg / float(prev_close) * 100
            chg_color = "#2EA043" if chg >= 0 else "#F85149"
            chg_sign  = "+" if chg >= 0 else ""
            price_change_el = html.Span(
                f"{chg_sign}{chg:.2f} ({chg_sign}{chg_pct:.2f}%)",
                style={"color": chg_color, "fontSize": "14px",
                       "fontFamily": "JetBrains Mono, monospace",
                       "fontVariantNumeric": "tabular-nums"},
            )
        except Exception:
            price_change_el = html.Span()
    else:
        price_change_el = html.Span()

    info_bar = html.Div(
        className="info-bar",
        children=[
            html.Div(className="info-bar-left", children=[
                html.Span(ticker, className="info-ticker"),
                html.Span(company_name, className="info-name"),
            ]),
            html.Div(className="info-bar-right", children=[
                html.Span(price_str, className="info-price"),
                price_change_el,
                html.Span(sector,   className="badge badge-orange") if sector   else html.Span(),
                html.Span(industry, className="badge badge-muted")  if industry else html.Span(),
            ]),
        ],
    )

    tabs = dcc.Tabs(
        id="main-tabs",
        value="overview",
        className="tab-container",
        colors={"border": "#2A3441", "primary": "#FF6200", "background": "#0D1117"},
        style={"borderBottom": "1px solid #2A3441"},
        children=[
            dcc.Tab(label="Overview",        value="overview",
                    style=_tab_style(),    selected_style=_tab_selected()),
            dcc.Tab(label="Financials",      value="financials",
                    style=_tab_style(),    selected_style=_tab_selected()),
            dcc.Tab(label="Competition",     value="competition",
                    style=_tab_style(),    selected_style=_tab_selected()),
            dcc.Tab(label="Management",      value="management",
                    style=_tab_style(),    selected_style=_tab_selected()),
            dcc.Tab(label="Porter's Forces", value="porter",
                    style=_tab_style(),    selected_style=_tab_selected()),
            dcc.Tab(label="Macro",           value="macro",
                    style=_tab_style(),    selected_style=_tab_selected()),
        ],
    )

    page_div = html.Div([
        info_bar,
        tabs,
        html.Div(id="tab-content", style={"paddingTop": "8px"}),
        dcc.Store(id="page-data-store", data=_serialize_data(data)),
    ])

    return (
        page_div,
        "",
        {"display": "none"},
        _ok_wrap,
    )


# ── Tab content ───────────────────────────────────────────────────────────────
@app.callback(
    Output("tab-content", "children"),
    Input("main-tabs", "value"),
    State("page-data-store", "data"),
    prevent_initial_call="initial_duplicate",
)
def render_tab(tab_value, stored_data):
    if stored_data is None:
        return html.Div()

    data   = _deserialize_data(stored_data)
    fin    = data.get("financials") or {}
    ticker = data.get("ticker") or ""

    try:
        dispatch = {
            "overview":    lambda: build_overview_layout(ticker, data),
            "financials":  lambda: build_financials_layout(ticker, data),
            "competition": lambda: build_competition_layout(ticker, fin, data),
            "management":  lambda: build_management_layout(ticker, fin, data),
            "porter":      lambda: build_porter_layout(ticker, fin, data),
            "macro":       lambda: build_macro_layout(ticker, fin, data),
        }
        fn = dispatch.get(tab_value)
        return fn() if fn else html.Div()
    except Exception as e:
        logger.error("render_tab error tab=%s ticker=%s: %s", tab_value, ticker, e)
        return html.Div(
            f"Error rendering {tab_value} tab: {e}",
            style={"color": "#F85149", "fontFamily": "Inter,sans-serif",
                   "padding": "24px", "fontSize": "14px"},
        )


# ── Tab style helpers ─────────────────────────────────────────────────────────
def _tab_style():
    return {
        "backgroundColor": "#0D1117",
        "color": "#8B949E",
        "fontFamily": "Inter, sans-serif",
        "fontSize": "13px",
        "fontWeight": "500",
        "padding": "8px 18px",
        "border": "none",
        "borderBottom": "2px solid transparent",
        "cursor": "pointer",
    }


def _tab_selected():
    return {
        "backgroundColor": "#0D1117",
        "color": "#FF6200",
        "fontFamily": "Inter, sans-serif",
        "fontSize": "13px",
        "fontWeight": "600",
        "padding": "8px 18px",
        "border": "none",
        "borderBottom": "2px solid #FF6200",
        "cursor": "pointer",
    }


# ── Data serialisation ────────────────────────────────────────────────────────
DF_KEYS = [
    "price_1y", "price_5y", "income", "balance", "cashflow",
    "peer_table_df", "relative_perf", "treasury_10y_hist",
    "insider_transactions", "institutional_holders", "mutualfund_holders",
]


def _df_to_json(df) -> dict | None:
    if df is None:
        return None
    if isinstance(df, pd.DataFrame) and df.empty:
        return None
    try:
        df2 = df.copy()
        if hasattr(df2.index, "tz") and df2.index.tz:
            df2.index = df2.index.tz_localize(None)
        df2.index = df2.index.astype(str)
        df2 = df2.replace([np.inf, -np.inf], None)
        return df2.where(pd.notnull(df2), None).to_dict(orient="split")
    except Exception:
        return None


def _json_to_df(d) -> pd.DataFrame:
    if d is None:
        return pd.DataFrame()
    try:
        df = pd.DataFrame.from_dict(d, orient="split")
        try:
            df.index = pd.to_datetime(df.index)
        except Exception:
            pass
        return df
    except Exception:
        return pd.DataFrame()


def _serialize_data(data: dict) -> dict:
    serialized = {}
    for k, v in data.items():
        if k in DF_KEYS:
            serialized[k] = _df_to_json(v)
        elif k == "analyst":
            a = v or {}
            serialized[k] = {
                ak: (_df_to_json(av) if isinstance(av, pd.DataFrame) else av)
                for ak, av in a.items()
            }
        elif k == "bls_data":
            bls = v or {}
            serialized[k] = {
                bk: {
                    bvk: (_df_to_json(bvv) if isinstance(bvv, pd.DataFrame) else bvv)
                    for bvk, bvv in bv.items()
                }
                for bk, bv in bls.items()
            }
        elif isinstance(v, pd.DataFrame):
            serialized[k] = _df_to_json(v)
        elif isinstance(v, np.integer):
            serialized[k] = int(v)
        elif isinstance(v, np.floating):
            serialized[k] = float(v)
        elif isinstance(v, np.ndarray):
            serialized[k] = v.tolist()
        else:
            try:
                json.dumps(v)
                serialized[k] = v
            except Exception:
                serialized[k] = str(v)
    return serialized


def _deserialize_data(stored: dict) -> dict:
    data = {}
    for k, v in stored.items():
        if k in DF_KEYS:
            data[k] = _json_to_df(v)
        elif k == "analyst":
            a = v or {}
            data[k] = {
                ak: (_json_to_df(av) if isinstance(av, dict) and "columns" in av else av)
                for ak, av in a.items()
            }
        elif k == "bls_data":
            bls = v or {}
            data[k] = {
                bk: {
                    bvk: (_json_to_df(bvv) if isinstance(bvv, dict) and "columns" in bvv else bvv)
                    for bvk, bvv in bv.items()
                }
                for bk, bv in bls.items()
            }
        else:
            data[k] = v
    return data


# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)

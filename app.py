"""
Narwhal Capital Management — Equity Research Terminal
Plotly Dash application

Run:  python app.py
"""
import theme  # registers narwhal Plotly template

import dash
from dash import html, dcc, Input, Output, State, callback, no_update
from datetime import datetime
import pandas as pd
import numpy as np
import json

from layout import build_layout
from cache_config import cache

from pages.overview    import build_overview_layout
from pages.financials  import build_financials_layout
from pages.competition import build_competition_layout
from pages.management  import build_management_layout
from pages.porter      import build_porter_layout
from pages.macro       import build_macro_layout

from data.orchestrator import fetch_ticker_data

# ── App init ─────────────────────────────────────────────────────────────────
app = dash.Dash(
    __name__,
    title="Narwhal Equity Research",
    update_title=None,
    suppress_callback_exceptions=True,
    meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}],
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


# ── Clock ─────────────────────────────────────────────────────────────────────
@app.callback(
    Output("header-timestamp", "children"),
    Input("clock-interval", "n_intervals"),
)
def update_clock(_):
    return datetime.now().strftime("%b %d, %Y  %I:%M %p")


# ── Loading bar ───────────────────────────────────────────────────────────────
@app.callback(
    Output("narwhal-loading-bar", "style"),
    Input("analyze-btn", "n_clicks"),
    Input("page-content", "children"),
    prevent_initial_call=True,
)
def toggle_loading_bar(n_clicks, _page_children):
    from dash import ctx
    if ctx.triggered_id == "analyze-btn":
        return {"display": "flex", "flexDirection": "column", "alignItems": "center",
                "padding": "40px 0"}
    return {"display": "none"}


# ── Main data + page render ───────────────────────────────────────────────────
# NOTE: @cache.memoize must NOT wrap a Dash callback — it causes DataFrame
# truth-value errors. Use cache inside fetch_ticker_data instead.
@app.callback(
    Output("page-content", "children"),
    Input("analyze-btn", "n_clicks"),
    State("ticker-input", "value"),
    prevent_initial_call=True,
)
def render_page(n_clicks, ticker_value):
    ticker = (ticker_value or "").upper().strip()
    if not ticker:
        return html.Div("Please enter a ticker symbol.",
                        style={"color": "#8B949E", "fontFamily": "Inter,sans-serif",
                               "padding": "24px", "fontSize": "14px"})

    try:
        data = fetch_ticker_data(ticker)
    except Exception as e:
        return html.Div([
            html.Div(f"Error loading data for {ticker}: {str(e)}",
                     style={"color": "#F85149", "fontFamily": "Inter,sans-serif",
                            "padding": "24px", "fontSize": "14px"}),
            html.Div("Check that the ticker is valid and try again.",
                     style={"color": "#8B949E", "fontFamily": "Inter,sans-serif",
                            "fontSize": "13px", "padding": "0 24px"}),
        ])

    fin = data.get("financials") or {}
    company_name = fin.get("name") or ticker
    price     = fin.get("price")
    sector    = fin.get("sector") or ""
    industry  = fin.get("industry") or ""
    price_str = f"${price:,.2f}" if price else "—"

    info_bar = html.Div(
        style={
            "display": "flex", "alignItems": "center", "gap": "16px",
            "padding": "10px 0 14px 0", "borderBottom": "1px solid #2A3441",
            "marginBottom": "4px", "flexWrap": "wrap",
        },
        children=[
            html.Span(ticker, style={
                "fontFamily": "JetBrains Mono, monospace", "fontWeight": "700",
                "fontSize": "22px", "color": "#C87122",
            }),
            html.Span(company_name, style={
                "fontFamily": "Inter, sans-serif", "fontSize": "16px",
                "fontWeight": "500", "color": "#E6EDF3",
            }),
            html.Span(price_str, style={
                "fontFamily": "JetBrains Mono, monospace", "fontSize": "18px",
                "color": "#E6EDF3", "fontVariantNumeric": "tabular-nums",
            }),
            html.Span(sector, style={
                "background": "rgba(200,113,34,0.15)", "color": "#C87122",
                "padding": "3px 10px", "borderRadius": "12px",
                "fontSize": "11px", "fontWeight": "600", "fontFamily": "Inter,sans-serif",
            }) if sector else html.Span(),
            html.Span(industry, style={
                "background": "#1C2633", "color": "#8B949E",
                "padding": "3px 10px", "borderRadius": "12px",
                "fontSize": "11px", "fontFamily": "Inter,sans-serif",
            }) if industry else html.Span(),
        ],
    )

    tabs = dcc.Tabs(
        id="main-tabs",
        value="overview",
        className="tab-container",
        colors={"border": "#2A3441", "primary": "#C87122", "background": "#0D1117"},
        style={"borderBottom": "1px solid #2A3441"},
        children=[
            dcc.Tab(label="Overview",        value="overview",
                    style=_tab_style(), selected_style=_tab_selected_style()),
            dcc.Tab(label="Financials",      value="financials",
                    style=_tab_style(), selected_style=_tab_selected_style()),
            dcc.Tab(label="Competition",     value="competition",
                    style=_tab_style(), selected_style=_tab_selected_style()),
            dcc.Tab(label="Management",      value="management",
                    style=_tab_style(), selected_style=_tab_selected_style()),
            dcc.Tab(label="Porter's Forces", value="porter",
                    style=_tab_style(), selected_style=_tab_selected_style()),
            dcc.Tab(label="Macro",           value="macro",
                    style=_tab_style(), selected_style=_tab_selected_style()),
        ],
    )

    return html.Div([
        info_bar,
        tabs,
        html.Div(id="tab-content", style={"paddingTop": "8px"}),
        dcc.Store(id="page-data-store", data=_serialize_data(data)),
    ])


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


# ── Tab style helpers ─────────────────────────────────────────────────────────
def _tab_style():
    return {
        "backgroundColor": "#0D1117", "color": "#8B949E",
        "fontFamily": "Inter, sans-serif", "fontSize": "13px", "fontWeight": "500",
        "padding": "8px 18px", "border": "none", "borderBottom": "2px solid transparent",
    }


def _tab_selected_style():
    return {
        "backgroundColor": "#0D1117", "color": "#C87122",
        "fontFamily": "Inter, sans-serif", "fontSize": "13px", "fontWeight": "600",
        "padding": "8px 18px", "border": "none", "borderBottom": "2px solid #C87122",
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

"""Top-level Dash layout — header + tab container."""
from dash import html, dcc
from components.header import build_header


def build_layout() -> html.Div:
    return html.Div([
        # Header bar
        build_header(),

        # Hidden store for fetched data (JSON-serialised summary)
        dcc.Store(id="ticker-store", storage_type="session"),

        # Main content area
        html.Div(id="main-content", children=[
            # Loading overlay while data is being fetched
            dcc.Loading(
                id="page-loading",
                type="circle",
                color="#C87122",
                # Ensure the loading overlay never overlaps the sticky header
                overlay_style={"zIndex": 500},
                style={"zIndex": 500},
                children=html.Div(id="page-content"),
            ),
        ]),

        # Interval for timestamp refresh
        dcc.Interval(id="clock-interval", interval=60_000, n_intervals=0),
    ])

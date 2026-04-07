"""dash-ag-grid wrappers with Narwhal theme."""
import pandas as pd
import dash_ag_grid as dag
from theme import ORANGE, UP, DOWN, BG_SURFACE, BG_RAISED, BG_BORDER, TEXT_SEC, TEXT_MUTED

_GRID_STYLE = {
    "height": "100%",
    "minHeight": "120px",
    "fontFamily": "JetBrains Mono, monospace",
    "fontSize": "12px",
}

_DEFAULT_COL = {
    "sortable": True,
    "resizable": True,
    "filter": True,
    "minWidth": 80,
    "cellStyle": {"color": "#E6EDF3", "fontFamily": "JetBrains Mono, monospace", "fontSize": "12px"},
}

# Cell style rules for up/down colouring
def _num_rules(positive_orange=False):
    pos_color = ORANGE if positive_orange else UP
    return [
        {"condition": "params.value > 0", "style": {"color": pos_color}},
        {"condition": "params.value < 0", "style": {"color": DOWN}},
    ]


def peer_table(df: pd.DataFrame, table_id: str = "peer-table") -> dag.AgGrid:
    if df is None or df.empty:
        return dag.AgGrid(id=table_id, rowData=[], columnDefs=[], style=_GRID_STYLE)

    pct_cols = {"Rev Growth %", "Gross Margin %", "Op Margin %", "ROE %", "Div Yield %"}
    skip_cols = {"Mkt Cap Raw", "EV/EBITDA Raw", "Rev Growth Raw", "Sector"}

    col_defs = []
    for col in df.columns:
        if col in skip_cols:
            continue
        cdef = {**_DEFAULT_COL, "field": col, "headerName": col}
        if col == "Ticker":
            cdef["pinned"] = "left"
            cdef["minWidth"] = 70
            cdef["cellStyle"] = {"color": ORANGE, "fontWeight": "600",
                                  "fontFamily": "JetBrains Mono, monospace", "fontSize": "12px"}
        elif col == "Company":
            cdef["minWidth"] = 160
            cdef["cellStyle"] = {"color": "#E6EDF3", "fontFamily": "Inter, sans-serif", "fontSize": "12px"}
        elif col in pct_cols:
            cdef["valueFormatter"] = {"function": "params.value != null ? params.value.toFixed(1) + '%' : 'N/A'"}
            cdef["cellStyle"] = {"function": (
                "params.value > 0 ? {color: '#2EA043', fontFamily: 'JetBrains Mono, monospace', fontSize: '12px'} : "
                "params.value < 0 ? {color: '#F85149', fontFamily: 'JetBrains Mono, monospace', fontSize: '12px'} : "
                "{color: '#8B949E', fontFamily: 'JetBrains Mono, monospace', fontSize: '12px'}"
            )}
        col_defs.append(cdef)

    return dag.AgGrid(
        id=table_id,
        rowData=df[df.columns.difference(list(skip_cols))].to_dict("records"),
        columnDefs=col_defs,
        defaultColDef=_DEFAULT_COL,
        className="ag-theme-alpine-dark",
        style={**_GRID_STYLE, "height": f"{min(600, 48 + len(df) * 42)}px"},
        dashGridOptions={"pagination": True, "paginationPageSize": 15,
                          "rowSelection": "single", "animateRows": True},
    )


def financial_table(df: pd.DataFrame, table_id: str = "fin-table") -> dag.AgGrid:
    """Generic financial statement table."""
    if df is None or df.empty:
        return dag.AgGrid(id=table_id, rowData=[], columnDefs=[], style=_GRID_STYLE)

    rows = df.reset_index().to_dict("records")
    col_defs = [{**_DEFAULT_COL, "field": str(c), "headerName": str(c)} for c in df.reset_index().columns]
    if col_defs:
        col_defs[0]["pinned"] = "left"
        col_defs[0]["minWidth"] = 220

    return dag.AgGrid(
        id=table_id,
        rowData=rows,
        columnDefs=col_defs,
        className="ag-theme-alpine-dark",
        style={**_GRID_STYLE, "height": f"{min(500, 48 + len(df) * 42)}px"},
        defaultColDef=_DEFAULT_COL,
    )


def simple_table(data: list[dict], table_id: str = "tbl", height: int = 300) -> dag.AgGrid:
    """Dict list → table, minimal config."""
    if not data:
        return dag.AgGrid(id=table_id, rowData=[], columnDefs=[], style=_GRID_STYLE)
    cols = list(data[0].keys())
    col_defs = [{**_DEFAULT_COL, "field": c, "headerName": c} for c in cols]
    return dag.AgGrid(
        id=table_id,
        rowData=data,
        columnDefs=col_defs,
        className="ag-theme-alpine-dark",
        style={**_GRID_STYLE, "height": f"{height}px"},
        defaultColDef=_DEFAULT_COL,
    )

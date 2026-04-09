"""Reusable Dash layout components — cards, KPI stats, badges, section headers."""
from dash import html
from datetime import datetime
from theme import ORANGE, TEXT_SEC, TEXT_MUTED, BG_SURFACE, BG_BORDER, BG_RAISED, UP, DOWN, YELLOW


def section_header(title: str, source: str = "", ts: str = None) -> html.Div:
    if ts is None:
        ts = datetime.now().strftime("%H:%M")
    meta_parts = []
    if source:
        meta_parts.append(source)
    if ts:
        meta_parts.append(ts)
    return html.Div(className="section-hdr", children=[
        html.Span(title, className="hdr-title"),
        html.Span(" · ".join(meta_parts), className="hdr-meta") if meta_parts else html.Span(),
    ])


def card(title: str, children, source: str = "", ts: str = None, style: dict = None) -> html.Div:
    if ts is None:
        ts = datetime.now().strftime("%H:%M")
    meta = []
    if source: meta.append(source)
    if ts:     meta.append(ts)
    return html.Div(className="card", style=style or {}, children=[
        html.Div(className="card-header", children=[
            html.Span(title, className="card-title"),
            html.Span(" · ".join(meta), style={"fontSize":"11px","color":TEXT_MUTED,"fontFamily":"Inter,sans-serif"}),
        ]),
        html.Div(className="card-body", children=children),
    ])


def kpi_stat(label: str, value: str, delta: str = None, delta_dir: str = "flat",
             tooltip: str = None) -> html.Div:
    delta_el = []
    if delta:
        delta_class = f"kpi-delta {delta_dir}"
        arrow = "▲ " if delta_dir == "up" else ("▼ " if delta_dir == "down" else "")
        delta_el = [html.Div(f"{arrow}{delta}", className=delta_class)]
    return html.Div(className="kpi-stat", title=tooltip or "", children=[
        html.Div(label, className="kpi-label"),
        html.Div(value, className="kpi-value"),
        *delta_el,
    ])


def kpi_grid(stats: list) -> html.Div:
    """stats = list of kpi_stat() elements."""
    return html.Div(className="kpi-grid", children=stats)


def badge(text: str, variant: str = "muted") -> html.Span:
    """variant: orange | green | red | teal | muted | yellow"""
    return html.Span(text, className=f"badge badge-{variant}")


def badge_row(items: list[tuple[str, str]]) -> html.Div:
    """items = [(text, variant), ...]"""
    return html.Div([badge(t, v) for t, v in items],
                    style={"marginBottom":"8px", "lineHeight":"1.8"})


def news_item(title: str, link: str = "", source: str = "", date: str = "") -> html.Div:
    title_el = (html.A(title, href=link, target="_blank") if link
                else html.Span(title, style={"fontSize":"13px","color":"var(--text-primary)","fontFamily":"Inter,sans-serif","fontWeight":"500"}))
    return html.Div(className="news-item", children=[
        html.Div(className="news-dot"),
        html.Div([
            html.Div(title_el, className="news-title"),
            html.Div(f"{source}  {date}".strip(), className="news-meta"),
        ]),
    ])


def score_row(label: str, passed: bool | None, description: str = "") -> html.Div:
    if passed is None:
        icon, cls = "—", ""
    elif passed:
        icon, cls = "✓", "score-pass"
    else:
        icon, cls = "✗", "score-fail"
    return html.Div(className="score-row", children=[
        html.Span(label, style={"color":"var(--text-primary)","fontFamily":"Inter,sans-serif"}),
        html.Div([
            html.Span(description, style={"color":"var(--text-secondary)","marginRight":"8px","fontSize":"11px"}),
            html.Span(icon, className=cls),
        ], style={"display":"flex","alignItems":"center"}),
    ])


def empty_state(message: str) -> html.Div:
    return html.Div(message, style={
        "color": TEXT_MUTED, "fontFamily":"Inter,sans-serif",
        "fontSize":"13px", "padding":"24px", "textAlign":"center",
    })


def loading_wrap(children, id_prefix: str = "load") -> "dash.dcc.Loading":
    from dash import dcc
    return dcc.Loading(
        type="circle",
        color=ORANGE,
        children=children,
        style={"minHeight":"60px"},
    )


def fmt_large(val) -> str:
    if val is None: return "N/A"
    try:
        v = float(val)
        if abs(v) >= 1e12: return f"${v/1e12:.2f}T"
        if abs(v) >= 1e9:  return f"${v/1e9:.2f}B"
        if abs(v) >= 1e6:  return f"${v/1e6:.2f}M"
        return f"${v:,.0f}"
    except Exception: return "N/A"


def fmt_pct(val, decimals=1) -> str:
    if val is None: return "N/A"
    try:
        return f"{float(val)*100:+.{decimals}f}%"
    except Exception: return "N/A"


def fmt_pct_raw(val, decimals=1) -> str:
    """For values already in percent (not decimals)."""
    if val is None: return "N/A"
    try:
        return f"{float(val):.{decimals}f}%"
    except Exception: return "N/A"


def delta_dir(val) -> str:
    if val is None: return "flat"
    try: return "up" if float(val) >= 0 else "down"
    except: return "flat"

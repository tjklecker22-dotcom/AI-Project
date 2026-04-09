"""Chart builder functions — all return go.Figure with Narwhal theme applied."""
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import theme  # registers narwhal template
from theme import ORANGE, TEAL, UP, DOWN, TEXT_SEC, TEXT_MUTED, BG_SURFACE, BG_RAISED, BG_BORDER, SAND, YELLOW


def _base_fig(**kwargs) -> go.Figure:
    fig = go.Figure(**kwargs)
    fig.update_layout(template="narwhal")
    return fig


# ── Price ─────────────────────────────────────────────────────────────────────

def candlestick_chart(df: pd.DataFrame, ticker: str = "", earnings_dates: pd.DataFrame = None) -> go.Figure:
    if df is None or df.empty:
        return _base_fig()
    df = df.copy()
    if df.index.tzinfo:
        df.index = df.index.tz_localize(None)

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        row_heights=[0.75, 0.25], vertical_spacing=0.04)

    # Candlestick
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
        name=ticker,
        increasing=dict(fillcolor=UP, line=dict(color=UP)),
        decreasing=dict(fillcolor=DOWN, line=dict(color=DOWN)),
        showlegend=False,
    ), row=1, col=1)

    # Moving averages
    if len(df) >= 50:
        ma50 = df["Close"].rolling(50).mean()
        fig.add_trace(go.Scatter(x=df.index, y=ma50, name="50 MA",
                                  line=dict(color=ORANGE, width=1.2), opacity=0.9), row=1, col=1)
    if len(df) >= 200:
        ma200 = df["Close"].rolling(200).mean()
        fig.add_trace(go.Scatter(x=df.index, y=ma200, name="200 MA",
                                  line=dict(color=TEAL, width=1.2), opacity=0.9), row=1, col=1)

    # Earnings markers
    if earnings_dates is not None and not earnings_dates.empty:
        try:
            ed = earnings_dates.copy()
            if hasattr(ed.index, 'tz') and ed.index.tz:
                ed.index = ed.index.tz_localize(None)
            past = ed[ed.index <= df.index[-1]]
            for dt in past.index[:8]:
                close_val = df["Close"].asof(dt) if hasattr(df["Close"], "asof") else None
                if close_val is not None and not np.isnan(close_val):
                    fig.add_annotation(
                        x=dt, y=close_val, text="E", showarrow=True,
                        arrowhead=2, arrowcolor=SAND, font=dict(color=SAND, size=9),
                        bgcolor=BG_RAISED, bordercolor=SAND, borderwidth=1,
                        row=1, col=1,
                    )
        except Exception:
            pass

    # Volume bars
    colors = [UP if (c >= o) else DOWN
              for c, o in zip(df["Close"].values, df["Open"].values)]
    fig.add_trace(go.Bar(x=df.index, y=df["Volume"], marker_color=colors,
                          name="Volume", showlegend=False, opacity=0.7), row=2, col=1)

    fig.update_layout(
        title=dict(text=f"{ticker} — Price & Volume", font=dict(size=13)),
        xaxis_rangeslider_visible=False,
        height=420, margin=dict(t=36, r=16, b=24, l=56),
    )
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1, tickformat=".2s")
    return fig


def price_target_gauge(targets: dict) -> go.Figure:
    """Analyst price target bullet chart."""
    if not targets:
        return _base_fig()
    try:
        current = float(targets.get("current", 0))
        low     = float(targets.get("low", current * 0.8))
        mean    = float(targets.get("mean", current))
        high    = float(targets.get("high", current * 1.2))

        fig = go.Figure(go.Indicator(
            mode="number+gauge+delta",
            value=current,
            number=dict(prefix="$", font=dict(size=24, color="#E6EDF3")),
            delta=dict(reference=mean, valueformat=".2f",
                       increasing=dict(color=UP), decreasing=dict(color=DOWN)),
            gauge=dict(
                axis=dict(range=[low * 0.92, high * 1.08], tickprefix="$",
                          tickfont=dict(color=TEXT_SEC, size=10)),
                bar=dict(color=ORANGE, thickness=0.25),
                bgcolor=BG_RAISED,
                borderwidth=0,
                steps=[
                    dict(range=[low, mean], color=BG_RAISED),
                    dict(range=[mean, high], color="rgba(200,113,34,0.08)"),
                ],
                threshold=dict(value=mean, line=dict(color=UP, width=2), thickness=0.75),
            ),
        ))
        fig.update_layout(
            height=180, margin=dict(t=10, r=20, b=10, l=20),
            annotations=[
                dict(text=f"Low ${low:.2f}", x=0.05, y=-0.15, showarrow=False, font=dict(size=10, color=TEXT_MUTED), xref="paper", yref="paper"),
                dict(text=f"Consensus ${mean:.2f}", x=0.5, y=-0.15, showarrow=False, font=dict(size=10, color=TEXT_SEC), xref="paper", yref="paper"),
                dict(text=f"High ${high:.2f}", x=0.95, y=-0.15, showarrow=False, font=dict(size=10, color=TEXT_MUTED), xref="paper", yref="paper"),
            ],
        )
    except Exception:
        return _base_fig()
    return fig


# ── Financials ────────────────────────────────────────────────────────────────

def bar_with_yoy(labels: list, values: list, name: str = "", prefix: str = "$",
                 color: str = ORANGE) -> go.Figure:
    """Bar chart with Y/Y % change annotations."""
    fig = _base_fig()
    if not values or all(v is None for v in values):
        return fig

    pcts = [None] + [
        ((values[i] / values[i-1]) - 1) * 100
        if (values[i] is not None and values[i-1] is not None and values[i-1] != 0) else None
        for i in range(1, len(values))
    ]

    fig.add_trace(go.Bar(x=labels, y=values, name=name,
                          marker_color=color, opacity=0.9))

    for i, (lbl, val, pct) in enumerate(zip(labels, values, pcts)):
        if val is not None and pct is not None:
            clr = UP if pct >= 0 else DOWN
            fig.add_annotation(
                x=lbl, y=val, text=f"{pct:+.1f}%",
                showarrow=False, font=dict(color=clr, size=10),
                yshift=10, xanchor="center",
            )

    fig.update_layout(height=280, margin=dict(t=24, r=8, b=40, l=56))
    fig.update_yaxes(tickprefix=prefix, tickformat=".2s")
    return fig


def margin_waterfall(labels: list, gross: list, ebit: list, net: list) -> go.Figure:
    fig = _base_fig()
    if not gross: return fig
    clean_g = [v*100 if v else None for v in gross]
    clean_e = [v*100 if v else None for v in ebit]
    clean_n = [v*100 if v else None for v in net]
    fig.add_trace(go.Scatter(x=labels, y=clean_g, name="Gross Margin",
                              line=dict(color=ORANGE, width=2), mode="lines+markers"))
    fig.add_trace(go.Scatter(x=labels, y=clean_e, name="EBIT Margin",
                              line=dict(color=TEAL, width=2), mode="lines+markers"))
    fig.add_trace(go.Scatter(x=labels, y=clean_n, name="Net Margin",
                              line=dict(color=SAND, width=2), mode="lines+markers"))
    fig.update_layout(height=260, margin=dict(t=24, r=8, b=40, l=48))
    fig.update_yaxes(ticksuffix="%")
    return fig


def earnings_surprise_chart(earnings_df: pd.DataFrame) -> go.Figure:
    fig = _base_fig()
    if earnings_df is None or earnings_df.empty:
        return fig
    try:
        df = earnings_df.copy()
        if hasattr(df.index, 'tz') and df.index.tz:
            df.index = df.index.tz_localize(None)
        # Filter to past earnings with surprise data
        for col in df.columns:
            if "surprise" in col.lower() or "Surprise" in col:
                surp_col = col; break
        else:
            return fig
        df = df.dropna(subset=[surp_col]).tail(8)
        colors = [UP if v >= 0 else DOWN for v in df[surp_col].values]
        fig.add_trace(go.Bar(x=df.index, y=df[surp_col], marker_color=colors,
                              name="EPS Surprise %", showlegend=False))
        fig.update_layout(height=200, margin=dict(t=24, r=8, b=40, l=48))
        fig.update_yaxes(ticksuffix="%", title_text="Surprise %")
    except Exception:
        pass
    return fig


# ── Competition ───────────────────────────────────────────────────────────────

def peer_bubble_chart(peer_df: "pd.DataFrame", subject_ticker: str = "") -> go.Figure:
    fig = _base_fig()
    if peer_df is None or peer_df.empty:
        return fig
    try:
        df = peer_df.dropna(subset=["EV/EBITDA Raw","Rev Growth Raw","Mkt Cap ($B)"]).copy()
        if df.empty: return fig
        mc_max = df["Mkt Cap ($B)"].max()
        marker_sizes = [max(10, min(60, (mc / mc_max) * 55)) for mc in df["Mkt Cap ($B)"]]
        colors = [ORANGE if t == subject_ticker.upper() else TEAL for t in df["Ticker"]]
        opacity = [1.0 if t == subject_ticker.upper() else 0.75 for t in df["Ticker"]]

        fig.add_trace(go.Scatter(
            x=df["EV/EBITDA Raw"],
            y=[v*100 if v else None for v in df["Rev Growth Raw"]],
            mode="markers+text",
            marker=dict(size=marker_sizes, color=colors, opacity=opacity,
                        line=dict(color=BG_BORDER, width=1)),
            text=df["Ticker"],
            textposition="top center",
            textfont=dict(size=10, color="#E6EDF3"),
            customdata=df[["Company","Mkt Cap ($B)"]].values,
            hovertemplate=(
                "<b>%{text}</b><br>%{customdata[0]}<br>"
                "EV/EBITDA: %{x:.1f}x<br>"
                "Rev Growth: %{y:.1f}%<br>"
                "Mkt Cap: $%{customdata[1]:.1f}B<extra></extra>"
            ),
            showlegend=False,
        ))
        fig.update_layout(height=340, margin=dict(t=24, r=16, b=48, l=56))
        fig.update_xaxes(title_text="EV/EBITDA (x)")
        fig.update_yaxes(title_text="Revenue Growth (%)", ticksuffix="%")
    except Exception:
        pass
    return fig


def relative_performance_chart(perf_df: pd.DataFrame, subject: str = "") -> go.Figure:
    fig = _base_fig()
    if perf_df is None or perf_df.empty:
        return fig
    for col in perf_df.columns:
        color = ORANGE if col.upper() == subject.upper() else None
        width = 2.5 if col.upper() == subject.upper() else 1.5
        fig.add_trace(go.Scatter(
            x=perf_df.index, y=perf_df[col], name=col,
            line=dict(color=color, width=width) if color else dict(width=width),
            mode="lines",
        ))
    fig.add_hline(y=100, line_dash="dot", line_color=TEXT_MUTED, line_width=1)
    fig.update_layout(height=300, margin=dict(t=24, r=16, b=40, l=56))
    fig.update_yaxes(title_text="Indexed to 100")
    return fig


# ── Porter's 5 Forces ─────────────────────────────────────────────────────────

def porter_radar(scores: dict) -> go.Figure:
    forces = list(scores.keys())
    vals   = [scores[f] for f in forces] + [scores[forces[0]]]
    cats   = forces + [forces[0]]
    fig = go.Figure()
    # Background reference (5)
    fig.add_trace(go.Scatterpolar(
        r=[5]*len(cats), theta=cats, fill="toself",
        fillcolor="rgba(200,113,34,0.04)", line=dict(color=BG_BORDER, width=1),
        showlegend=False, name="Max",
    ))
    fig.add_trace(go.Scatterpolar(
        r=vals, theta=cats, fill="toself",
        fillcolor="rgba(200,113,34,0.18)",
        line=dict(color=ORANGE, width=2),
        name="Score",
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(range=[0, 5], tickvals=[1,2,3,4,5],
                            ticktext=["Low","","Mid","","High"],
                            tickfont=dict(size=9, color=TEXT_MUTED),
                            gridcolor=BG_BORDER, linecolor=BG_BORDER),
            angularaxis=dict(tickfont=dict(size=11, color="#E6EDF3"), gridcolor=BG_BORDER),
            bgcolor=BG_SURFACE,
        ),
        showlegend=False,
        height=320, margin=dict(t=24, r=40, b=24, l=40),
    )
    return fig


def hhi_gauge(hhi: int | None) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=hhi or 0,
        number=dict(font=dict(size=22, color="#E6EDF3")),
        gauge=dict(
            axis=dict(range=[0, 10000], tickvals=[0,1500,2500,10000],
                      ticktext=["0","1500","2500","10K"],
                      tickfont=dict(color=TEXT_SEC, size=10)),
            bar=dict(color=ORANGE, thickness=0.3),
            steps=[
                dict(range=[0, 1500],     color="rgba(46,160,67,0.15)"),
                dict(range=[1500, 2500],  color="rgba(240,173,78,0.15)"),
                dict(range=[2500, 10000], color="rgba(248,81,73,0.15)"),
            ],
            bgcolor=BG_SURFACE, borderwidth=0,
        ),
    ))
    fig.update_layout(height=180, margin=dict(t=10, r=20, b=20, l=20))
    return fig


# ── Macro ─────────────────────────────────────────────────────────────────────

def yield_curve_chart(current: list, prior: list = None) -> go.Figure:
    """current / prior = [(tenor, rate), ...]"""
    fig = _base_fig()
    if not current: return fig
    tenors = [t for t, _ in current]
    rates  = [r for _, r in current]
    fig.add_trace(go.Scatter(x=tenors, y=rates, name="Current",
                              line=dict(color=ORANGE, width=2.5), mode="lines+markers",
                              marker=dict(size=7, color=ORANGE)))
    if prior:
        p_rates = [r for _, r in prior]
        fig.add_trace(go.Scatter(x=tenors, y=p_rates, name="1Y Ago",
                                  line=dict(color=TEAL, width=1.5, dash="dash"),
                                  mode="lines+markers", marker=dict(size=5, color=TEAL)))
    fig.update_layout(height=280, margin=dict(t=24, r=16, b=40, l=48))
    fig.update_yaxes(ticksuffix="%", title_text="Rate (%)")
    fig.update_xaxes(title_text="Tenor")
    return fig


def macro_line_chart(df: pd.DataFrame, label: str = "", color: str = ORANGE) -> go.Figure:
    fig = _base_fig()
    if df is None or df.empty: return fig
    fig.add_trace(go.Scatter(x=df.index, y=df["value"], name=label,
                              line=dict(color=color, width=2), mode="lines"))
    fig.update_layout(height=220, margin=dict(t=24, r=8, b=32, l=48),
                      showlegend=False, title_text=label)
    return fig


def commodity_correlation_chart(correlations: dict) -> go.Figure:
    fig = _base_fig()
    if not correlations: return fig
    from data.constants import COMMODITY_NAMES
    names = [COMMODITY_NAMES.get(k, k) for k in correlations]
    vals  = list(correlations.values())
    colors = [UP if v >= 0 else DOWN for v in vals]
    fig.add_trace(go.Bar(x=names, y=vals, marker_color=colors, showlegend=False))
    fig.add_hline(y=0, line_color=TEXT_MUTED, line_width=1)
    fig.update_layout(height=220, margin=dict(t=24, r=8, b=40, l=48))
    fig.update_yaxes(title_text="Correlation", range=[-1, 1])
    return fig


# ── Management ────────────────────────────────────────────────────────────────

def insider_timeline_chart(transactions_df: "pd.DataFrame", price_df: pd.DataFrame = None) -> go.Figure:
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    if price_df is not None and not price_df.empty:
        if price_df.index.tzinfo:
            price_df = price_df.copy()
            price_df.index = price_df.index.tz_localize(None)
        fig.add_trace(go.Scatter(
            x=price_df.index, y=price_df["Close"], name="Price",
            line=dict(color=TEXT_SEC, width=1.5), opacity=0.7,
        ), secondary_y=False)

    if transactions_df is not None and not transactions_df.empty:
        try:
            df = transactions_df.copy()
            # Normalize date column
            date_col = next((c for c in df.columns if "date" in c.lower()), None)
            shares_col = next((c for c in df.columns if "shares" in c.lower()), None)
            tx_col = next((c for c in df.columns if "transaction" in c.lower() or "type" in c.lower() or "Transaction" in c), None)

            if date_col and shares_col:
                df[date_col] = pd.to_datetime(df[date_col]).dt.tz_localize(None)
                if tx_col:
                    buys  = df[df[tx_col].str.contains("Buy|Purchase|A", na=False, case=False)]
                    sells = df[df[tx_col].str.contains("Sell|Sale|D", na=False, case=False)]
                else:
                    buys, sells = df, pd.DataFrame()

                if not buys.empty:
                    fig.add_trace(go.Scatter(
                        x=buys[date_col], y=buys[shares_col],
                        mode="markers", name="Buy",
                        marker=dict(symbol="triangle-up", size=10, color=UP),
                    ), secondary_y=True)
                if not sells.empty:
                    fig.add_trace(go.Scatter(
                        x=sells[date_col], y=sells[shares_col].abs(),
                        mode="markers", name="Sell",
                        marker=dict(symbol="triangle-down", size=10, color=DOWN),
                    ), secondary_y=True)
        except Exception:
            pass

    fig.update_layout(height=280, margin=dict(t=24, r=16, b=40, l=56))
    fig.update_yaxes(title_text="Stock Price", secondary_y=False)
    fig.update_yaxes(title_text="Shares", secondary_y=True, showgrid=False)
    return fig


def tenure_return_chart(data: list[dict]) -> go.Figure:
    """data = [{name, return_pct, spy_return_pct}, ...]"""
    fig = _base_fig()
    if not data: return fig
    names = [d["name"].split()[-1] for d in data]
    rets  = [d.get("return_pct", 0) for d in data]
    spy   = [d.get("spy_return_pct", 0) for d in data]
    colors = [UP if r >= s else DOWN for r, s in zip(rets, spy)]
    fig.add_trace(go.Bar(x=names, y=rets, name="Stock Return",
                          marker_color=colors, opacity=0.9))
    fig.add_trace(go.Scatter(x=names, y=spy, name="SPY Return",
                              mode="lines+markers",
                              line=dict(color=TEAL, width=2, dash="dot"),
                              marker=dict(size=6, color=TEAL)))
    fig.update_layout(height=280, margin=dict(t=24, r=8, b=60, l=56),
                      xaxis_tickangle=-30)
    fig.update_yaxes(ticksuffix="%", title_text="Return Since Hire")
    return fig

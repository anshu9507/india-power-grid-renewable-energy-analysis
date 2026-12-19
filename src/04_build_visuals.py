"""Build interactive chart specifications from published tables only."""

import pandas as pd
import plotly.graph_objects as go

from common import CHARTS, CONFIG, TABLES

INK = "#132f45"
TEAL = "#008473"
GOLD = "#ecaa34"
BLUE = "#377ccc"
COLORS = {
    "Coal": "#394d64",
    "Gas": "#a2b6cb",
    "Oil": "#986852",
    "Nuclear": "#9672bd",
    "Hydro": BLUE,
    "Bioenergy": "#82bc6a",
    "Wind": TEAL,
    "Solar": GOLD,
}


def publish(fig: go.Figure, name: str, title: str, unit: str) -> None:
    """Apply the same visual hierarchy to standalone and embedded views."""
    fig.update_layout(
        template="none",
        autosize=True,
        height=455,
        font={"family": "Arial, sans-serif", "size": 12, "color": INK},
        margin={"t": 92, "l": 54, "r": 18, "b": 64},
        title={
            "text": f'<b>{title}</b><br><span style="font-size:12px;color:#537087">{unit} · OWID Energy</span>',
            "x": 0,
            "xanchor": "left",
            "font_size": 17,
        },
        legend={
            "orientation": "h",
            "y": -0.16,
            "x": 0,
            "yanchor": "top",
            "font_size": 11,
        },
        hoverlabel={"bgcolor": "white"},
        separators=".,",
    )
    fig.update_yaxes(
        gridcolor="#e3ebee",
        zerolinecolor="#9eb4be",
        separatethousands=True,
        automargin=True,
    )
    fig.update_xaxes(
        showgrid=False, automargin=True, ticks="outside", tickcolor="white"
    )
    fig.write_json(CHARTS / (name + ".json"))
    fig.write_html(
        CHARTS / (name + ".html"), include_plotlyjs=True, config=CONFIG, div_id=name
    )


def main() -> None:
    CHARTS.mkdir(exist_ok=True, parents=True)
    mix = pd.read_csv(TABLES / "fuel_mix_trends.csv")
    gen = mix.pivot(index="year", columns="fuel", values="generation_twh")
    share = mix.pivot(index="year", columns="fuel", values="share_pct")
    end = int(gen.index.max())
    if gen.isna().any().any() or (share.sum(axis=1) - 100).abs().max() > 0.05:
        raise ValueError("Incomplete stack. Review the fuel breakdown.")
    fig = go.Figure()
    for fuel, color in COLORS.items():
        fig.add_scatter(
            x=gen.index.tolist(),
            y=gen[fuel].tolist(),
            customdata=share[fuel].tolist(),
            name=fuel,
            mode="lines",
            stackgroup="mix",
            line={"width": 0.6, "color": "white"},
            fillcolor=color,
            hovertemplate=f"{fuel} · %{{x}}<br>%{{y:,.2f}} TWh · %{{customdata:.2f}}%<extra></extra>",
        )
    fig.add_vline(
        x=2016,
        line_dash="dot",
        line_width=1,
        line_color=INK,
        annotation_text="2016",
        annotation_position="top left",
    )
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(dtick=2)
    publish(fig, "mix", "India’s generation mix", "TWh · shares on hover")
    rec = (
        pd.read_csv(TABLES / "coal_dependency_and_recovery.csv")
        .groupby("start_year")
        .tail(1)
    )
    periods = [f"{a}–{b}" for a, b in zip(rec.start_year, rec.end_year)]
    fig = go.Figure()
    for key, label, color in [
        ("demand", "Demand", "#afc6d4"),
        ("renewables", "Renewables", TEAL),
        ("fossil", "Fossil fuels", INK),
    ]:
        fig.add_bar(
            name=label,
            x=periods,
            y=rec[key + "_change_twh"].tolist(),
            marker_color=color,
            texttemplate="%{y:.1f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate=label + " · %{x}<br>%{y:+.2f} TWh<extra></extra>",
        )
    fig.update_layout(barmode="group", bargap=0.3)
    publish(fig, "recovery", "Growth in demand and supply", "Net change in TWh")
    bench = pd.read_csv(TABLES / "regional_benchmarking.csv")
    fig = go.Figure()
    for country, label, color in [
        ("United States", "US", BLUE),
        ("European Union (27)", "EU-27", TEAL),
        ("China", "China", "#9461b0"),
        ("World", "World", "#75899c"),
        ("India", "India", "#cc5a16"),
    ]:
        series = bench[bench.country == country]
        fig.add_scatter(
            name=label,
            x=series.year.tolist(),
            y=series.intensity_gco2e_per_kwh.tolist(),
            mode="lines+markers",
            marker_size=5,
            line={
                "width": 3.5 if label == "India" else 2,
                "color": color,
                "dash": "dot" if label == "World" else "solid",
            },
            hovertemplate=label + " · %{x}<br>%{y:.2f} gCO₂e/kWh<extra></extra>",
        )
    fig.update_xaxes(dtick=2)
    publish(fig, "intensity", "Power sector carbon intensity", "Lifecycle gCO₂e/kWh")
    delta = (gen.loc[end] - gen.loc[2019]).sort_values(ascending=False)
    fig = go.Figure(
        go.Waterfall(
            x=[*delta.index, "Net"],
            y=[*delta, 0],
            measure=["relative"] * len(delta) + ["total"],
            increasing_marker_color=TEAL,
            decreasing_marker_color="#d46a37",
            totals_marker_color=INK,
            connector_line_color="#abc1ce",
            hovertemplate="%{x}<br>%{y:+.2f} TWh<extra></extra>",
            text=[f"{v:+.1f}" for v in [*delta, delta.sum()]],
            textposition="outside",
            cliponaxis=False,
        )
    )
    fig.update_xaxes(tickangle=-45)
    publish(fig, "waterfall", "Generation change by fuel", f"India · 2019–{end} · TWh")


if __name__ == "__main__":
    main()

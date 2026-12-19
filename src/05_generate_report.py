"""Render the executive brief with inline data and one versioned Plotly loader."""

import json
import re
from html import escape
from pathlib import Path

import pandas as pd
import plotly.io as pio
from plotly.offline import get_plotlyjs

from common import CHARTS, CONFIG, EMBER, MANIFEST, PLOTS, REPORT, TABLES


def read(name: str) -> pd.DataFrame:
    return pd.read_csv(TABLES / (name + ".csv"))


def main() -> None:
    """Calculate commentary from the same CSVs used to build the figures."""
    bench = read("regional_benchmarking")
    india = bench[bench.country == "India"].set_index("year")
    velocity = read("renewable_transition_velocity").set_index("year")
    mix = read("fuel_mix_trends")
    gen = mix.pivot(index="year", columns="fuel", values="generation_twh")
    coal = mix[mix.fuel == "Coal"].set_index("year").share_pct
    end = int(gen.index.max())
    last = india.loc[end]
    change = gen.loc[end] - gen.loc[2019]
    rec = read("coal_dependency_and_recovery").groupby("start_year").tail(1)
    pre, post = rec.iloc[0], rec.iloc[1]
    intensity = india.intensity_gco2e_per_kwh
    events = read("anomalies_and_inflections")
    sw = velocity.solar_wind_twh
    frames = bench[bench.year == end].sort_values(
        "renewable_share_pct", ascending=False
    )
    rows = "".join(
        f'<tr class="{"india" if r.country == "India" else ""}"><th>{r.country}</th><td>{r.renewable_share_pct:.2f}%</td><td>{r.demand_kwh_per_person:,.0f}</td><td>{r.intensity_gco2e_per_kwh:.2f}</td></tr>'
        for r in frames.itertuples()
    )
    cards = [
        ("Renewable share", f"{last.renewable_share_pct:.2f}%", f"of {end} generation"),
        (
            "Solar + wind CAGR",
            f"{velocity.at[end, 'cagr_pct']:.2f}%",
            "per year since 2020",
        ),
        (
            "Coal share change",
            f"{coal[end] - coal[2020]:+.2f} pp",
            f"{coal[2020]:.2f}% → {coal[end]:.2f}%",
        ),
        (
            "Carbon intensity",
            f"{100 * (intensity[end] / intensity[2020] - 1):+.2f}%",
            f"since 2020 · {intensity[end]:.1f} gCO₂e/kWh",
        ),
    ]
    metrics = "".join(
        f"<div><small>{title}</small><b>{value}</b><span>{detail}</span></div>"
        for title, value, detail in cards
    )
    chapters = [
        (
            "Supply mix",
            "Solar and wind approach 300 TWh"
            if 295 < sw[end] < 300
            else "Solar and wind at scale",
            f"Combined output rose from {sw[2016]:.2f} TWh in 2016 to <strong>{sw[end]:.2f} TWh</strong> in {end}, a {velocity.at[end, 'yoy_pct']:.2f}% increase over {end - 1}.",
            f"Annual growth changed from {velocity.at[2019, 'cagr_pct']:.2f}% in 2015–19 to {velocity.at[end, 'cagr_pct']:.2f}% in 2020–{end}. The larger starting base meant annual additions averaged {(sw[end] - sw[2020]) / (end - 2020):.2f} TWh in the second period versus {(sw[2019] - sw[2015]) / 4:.2f} TWh in the first.",
        ),
        (
            "Demand recovery",
            "Where the extra electricity came from",
            f"Demand rose <strong>{post.demand_change_twh:,.2f} TWh</strong> from 2020 to {end}. Renewable generation added {post.renewables_change_twh:.2f} TWh, equivalent to {post.renewables_contribution_pct:.2f}% of that increase, compared with {pre.renewables_contribution_pct:.2f}% in 2015–19.",
            f"Coal added {post.coal_change_twh:.2f} TWh ({post.coal_contribution_pct:.2f}%). Other fossil sources changed by {post.fossil_change_twh - post.coal_change_twh:+.2f} TWh, bringing the fossil total to {post.fossil_change_twh:.2f} TWh. Nuclear and net imports supplied the remaining {post.nuclear_change_twh + post.net_imports_change_twh:.2f} TWh.",
        ),
        (
            "International comparison",
            "The gap with the world average",
            f"India generated electricity at <strong>{intensity[end]:.2f} gCO₂e/kWh</strong> in {end}, {intensity[end] - frames.loc[frames.country == 'World', 'intensity_gco2e_per_kwh'].iloc[0]:+.2f} gCO₂e/kWh relative to the global average.",
            f"Demand per person was {last.demand_kwh_per_person:,.0f} kWh. India’s renewable share was {frames.renewable_share_pct.max() - last.renewable_share_pct:.2f} percentage points below {frames.iloc[0].country}, the group leader.",
        ),
        (
            "Fuel contributions",
            "What changed since 2019",
            f"Generation changed by <strong>{change.sum():+.2f} TWh</strong> between 2019 and {end}. Coal contributed {change.Coal:+.2f} TWh and solar contributed {change.Solar:+.2f} TWh.",
            f"The latest year shows why the choice of baseline matters. Coal output changed by {gen.Coal[end] - gen.Coal[end - 1]:+.2f} TWh while solar and wind together added {sw[end] - sw[end - 1]:.2f} TWh.",
        ),
    ]
    sections = ""
    for i, (key, (label, heading, p, q)) in enumerate(zip(PLOTS, chapters)):
        chart = pio.read_json(CHARTS / (key + ".json")).to_html(
            full_html=False,
            include_plotlyjs="cdn" if i == 0 else False,
            config=CONFIG,
            div_id=key,
        )
        sections += f"<section><article><small>0{i + 1} &nbsp; / &nbsp; {label}</small><h2>{heading}</h2><p>{p}</p><p>{q}</p></article><figure>{chart}</figure></section>"
        if i == 2:
            sections += f'<div class="scroll"><table><caption>{end} annual benchmarks</caption><thead><tr><th>Market</th><th>Renewables</th><th>kWh / person</th><th>gCO₂e / kWh</th></tr></thead><tbody>{rows}</tbody></table></div>'
    spikes = events[events.spike]
    labels = {
        "solar_wind_twh": "Solar + wind",
        "generation_twh": "Generation",
        "coal_twh": "Coal",
        "emissions_mtco2e": "Lifecycle emissions",
    }
    outliers = "".join(
        f"<tr><th>{r.year} · {labels[r.metric]}</th><td>{r.yoy_delta:+.2f} {'MtCO₂e' if r.metric == 'emissions_mtco2e' else 'TWh'}</td><td>{r.z_score:+.2f}</td></tr>"
        for r in spikes.sort_values("year").itertuples()
    )
    manifest = json.loads(MANIFEST.read_text())
    urls = [r[k] for r in manifest.values() for k in ("url", "data_url") if k in r]
    links = "".join(
        f'<li><a href="{escape(url)}">{escape(url)}</a></li>' for url in urls
    )
    audit = read("data_quality_audit")
    diff = audit.loc[
        (audit.country == "India") & (audit.year == end), "ember_minus_owid_twh"
    ].iloc[0]
    note = (
        "No matching Ember observation was available."
        if pd.isna(diff) or manifest[EMBER].get("error")
        else f"Ember’s {end} India total differs from OWID by {diff:+.3f} TWh. Releases can reflect different revisions. All figures here use OWID."
    )
    title = "India Power Grid & Renewable Energy Transition Report (2010–2026)"
    css = Path(__file__).with_name("report.css").read_text()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{title}</title><style>{css}</style></head>
 <body><header><div class="wrap"><small>INDIA &nbsp; / &nbsp; ELECTRICITY &nbsp; + &nbsp; CLIMATE</small><h1>{title}</h1>
 <div class="tag">2026 edition &nbsp; · &nbsp; Observations through {end} &nbsp; · &nbsp; No forecasts</div>
 <h3>Executive summary</h3><p>Renewables supplied {last.renewable_share_pct:.2f}% of India’s electricity in {end}. Solar and wind added {sw[end] - sw[end - 1]:.2f} TWh in one year, exceeding the {gen.loc[end].sum() - gen.loc[end - 1].sum():.2f} TWh increase in total generation. Coal output {"fell" if gen.Coal[end] < gen.Coal[end - 1] else "rose"} by {abs(gen.Coal[end] - gen.Coal[end - 1]):.2f} TWh, yet coal still supplied {coal[end]:.2f}% of generation.</p></div></header>
 <main class="wrap"><div class="cards">{metrics}</div>
 {sections}
 <aside><small>05 &nbsp; / &nbsp; Inflection points</small><h2>Unusual annual changes</h2>
 <p>These changes were at least two standard deviations from each series’ average annual change. A negative score indicates a change below that average.</p>
 <div class="scroll"><table><thead><tr><th>Year and measure</th><th>Annual change</th><th>Z-score</th></tr></thead><tbody>{outliers}</tbody></table></div></aside>
 <details open><summary>Methodology, definitions and limitations</summary>
 <p><b>Coverage.</b> Annual national and regional aggregates cover 2010–{end}. They cannot establish hourly reliability, regional constraints or causal displacement. {note}</p>
 <p><b>Mix.</b> Share = 100 × source TWh / total generation TWh. Renewables include hydro, bioenergy, solar, wind and other renewables. Nuclear is separate. Coal share change is the difference from 2020 in percentage points (pp). The waterfall subtracts 2019 output from {end} output by fuel.</p>
 <p><b>Growth.</b> YoY = 100 × (current / prior year − 1). CAGR = 100 × [(last / first)^(1 / elapsed years) − 1]. Other fossil output can fall, allowing coal and renewable contributions together to exceed 100%. The two demand windows span four and {end - 2020} years. Bars show cumulative endpoint changes. The pandemic depressed the 2020 baseline.</p>
 <p><b>Demand.</b> Contribution = 100 × change in generation by source / change in reported demand. Coal is part of fossil generation. Contributions may exceed 100% when other sources contract. Net imports are demand less generation and can include rounding. Demand per person uses OWID’s consumption proxy in kWh including losses.</p>
 <p><b>Units.</b> 1 TWh = 10⁹ kWh. Installed GW measures capacity only. Lifecycle intensity uses OWID’s gCO₂e/kWh, checked against 1,000 × emissions in MtCO₂e / generation in TWh. The intensity card shows relative change since 2020.</p>
 <p><b>Quality.</b> Missing values stay null, measured zeros stay zero and undefined ratios are omitted. Z = (annual difference − mean difference) / population standard deviation across available consecutive years per series. These short series support descriptive flags only.</p>
 <h3>Sources</h3><p>Our World in Data Energy Dataset and Ember Yearly Electricity Data. OWID draws on Ember, so the release comparison is not independent. The web edition loads Plotly from a CDN with a local fallback when available.</p><ul>{links}</ul></details>
 </main></body></html>""",
        encoding="utf-8",
    )

    # Load synchronously before Plotly's inline chart initialization scripts.
    html = REPORT.read_text(encoding="utf-8")
    loader = re.search(r'<script[^>]+src="https://cdn\.plot\.ly/[^>]+></script>', html)
    if loader is None:
        raise ValueError("Plotly CDN loader missing")
    fallback = r"""<script>if (!window.Plotly) document.write('<script src="plotly.min.js"><\/script>')</script>"""
    bundle = get_plotlyjs()
    REPORT.with_name("plotly.min.js").write_text(bundle, encoding="utf-8")
    REPORT.with_name("offline.html").write_text(
        html.replace(loader[0], "<script>" + bundle + "</script>").replace(
            "The web edition loads Plotly from a CDN with a local fallback when available.",
            "This offline edition embeds Plotly.",
        ),
        encoding="utf-8",
    )
    REPORT.write_text(html.replace(loader[0], loader[0] + fallback), encoding="utf-8")


if __name__ == "__main__":
    main()

# India Power Grid & Renewable Energy Transition Report (2010–2026)

**[Open the live interactive report](https://anshu9507.github.io/india-power-grid-renewable-energy-analysis/)** · [Offline HTML](https://anshu9507.github.io/india-power-grid-renewable-energy-analysis/offline.html)

![Python](https://img.shields.io/badge/Python-3.12-3776AB) ![DuckDB](https://img.shields.io/badge/DuckDB-SQL-17364d) ![Plotly](https://img.shields.io/badge/Plotly-interactive-008473) ![License](https://img.shields.io/badge/code-MIT-515967)

## About

How much of India’s rising electricity demand did renewables meet, and how much came from coal? This interactive report tracks generation by fuel from 2010 through 2025 and compares India’s renewable share, electricity demand per person and carbon intensity with China, the United States, the EU-27 and the world.

The 2026 edition uses Python and DuckDB SQL to process Our World in Data records, check generation totals against Ember and build four interactive Plotly charts. Annual figures cannot establish which plants met peak demand or how reliably the grid served individual regions.

**In 2025, solar and wind output grew by 75.36 TWh, more than the 45.08 TWh increase in total generation.** Coal output fell by 43.75 TWh that year, yet it still supplied 70.82% of electricity.

![Executive summary and generation mix, 2010–2025](docs/overview.png)

[Download offline report from the latest successful build](https://github.com/anshu9507/india-power-grid-renewable-energy-analysis/actions/workflows/pages.yml) · [Report HTML](report/index.html) · [DuckDB SQL](sql/) · [Data manifest](data/raw/data_manifest.json) · [Quality audit](outputs/tables/data_quality_audit.csv)

## Findings from the verified snapshot

- Renewables supplied 500.98 of 2,081.60 TWh in 2025 (24.07%). Coal's share fell 2.34 percentage points from 2020 to 70.82%.
- Solar and wind reached 299.97 TWh. CAGR slowed from 26.12% in 2015–19 to 21.49% in 2020–25. Average additions accelerated from 15.23 to 37.33 TWh per year.
- Demand grew 519.50 TWh from 2020. Renewables added 203.82 TWh (39.23%) and coal added 330.37 TWh (63.59%). Other fossil output fell 25.24 TWh, so total fossil growth was 305.13 TWh. Nuclear and net imports added 10.55 TWh.
- In 2025 solar and wind gained 75.36 TWh and coal lost 43.75 TWh. Lifecycle intensity fell 5.49% from 2020 to 670.13 gCO₂e/kWh, above the world average of 458.29. One year's coal decline does not establish a sustained reversal.

![Demand and supply growth compared across two periods](docs/demand.png)

## Run locally

Use Python 3.12 and a network connection for the first run. From the project root run

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

On Windows use `.venv\Scripts\Activate.ps1` in PowerShell. Open `report/index.html` locally or serve it with GitHub Pages. It contains all data, narrative and CSS, with a single versioned Plotly CDN dependency. For disconnected use, open the generated `report/offline.html` or the individual standalone charts under `outputs/charts/`. The main report also loads the generated local Plotly bundle if the CDN fails. The JSON specifications are tracked. Large chart HTML, raw CSVs, database, Parquet and virtual environment stay local.

## Pipeline

```text
01  requests → data/raw/*.csv + data_manifest.json
02  DuckDB → data/processed/energy_analytics.duckdb + Parquet + quality audit
03  SQL and pandas → outputs/tables/*.csv
04  Plotly → outputs/charts/{mix,recovery,intensity,waterfall}.{json,html}
05  CSVs + chart JSON + src/report.css → report/index.html
```

The orchestrator logs JSON events and stops at a failed required stage. Run one writer at a time. A successful final report event marks completion. The warehouse has one row per market in dim_countries, one per market-year in fact_global_benchmarks and an India subset in fact_india_generation. EU-27 and World are overlapping aggregates. Never add the markets together.

## Data provenance and refresh

[OWID Energy Dataset](https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv) supplies all KPI series. See the [codebook](https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-codebook.csv) for definitions and original providers. The [Ember legacy endpoint](https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/yearly_full_release_long_format.csv) now serves a migration notice. The fetcher recognizes its [official replacement](https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_yearly_global.csv) and records both URLs. Ember is optional. A failed download leaves its comparison columns blank. OWID itself uses Ember, so comparisons measure release differences. Ember's India generation was 11.286 TWh higher in 2025.

Nonempty cached inputs are parsed and checked against recorded SHA-256 digests. To refresh, move the raw CSVs to an archive with a copy of the manifest, then rerun. Both URLs can change over time. An exact replay requires the original CSVs and matching manifest. Review manifest and output diffs before accepting updated releases. The README findings describe this snapshot. Report numbers are regenerated.

## Analytical contracts

- **fuel_mix_trends** divides each source by annual generation and multiplies by 100. Oil is included to close the balance. The chart rejects incomplete stacks. Renewables use OWID's aggregate including hydro and bioenergy.
- **renewable_transition_velocity** uses solar plus wind. YoY is 100 × (current / prior − 1). CAGR is 100 × ((end / start)^(1 / elapsed years) − 1), repeated for each year in its window. The base years retain their actual YoY change.
- **coal_dependency_and_recovery** compares each endpoint to the window start. Contribution is 100 × source change / demand change. Coal is a subset of fossil fuels. Implied net imports equal demand less generation. Shares describe accounting changes, not physical dispatch. The 2020 baseline reflects the pandemic.
- **regional_benchmarking** uses OWID demand per person in kWh as the consumption proxy. Lifecycle intensity includes other greenhouse gases. Generation in TWh, capacity in GW and per-person demand stay separate. The audit checks generation against fossil + renewables + nuclear within 0.1 TWh and intensity against 1,000 × MtCO₂e / TWh within 1 gCO₂e/kWh for rounding.
- **anomalies_and_inflections** standardizes consecutive annual changes within each measure using population standard deviation. Absolute Z ≥ 2 flags spikes. Largest absolute shifts have a separate flag. Missing values and undefined ratios remain blank. Zero is a measurement. Short series limit statistical inference.

## Validation and publication

The [validation workflow](.github/workflows/validate.yml) downloads data, runs the test suite and compares checksums across a cached rerun. Tests check that Ember’s EU aggregate matches its 27 member countries, source shares agree within rounding, duplicate keys fail and unknown generation stays distinct from zero. The warehouse maps Ember’s EU label to OWID’s European Union (27).

To download the interactive report, open the latest successful **Publish report** run while signed in, select **india-power-offline** under **Artifacts**, unzip and open `offline.html`.

To enable web hosting, select **GitHub Actions** under **Settings → Pages** and run **Publish report** again. The [publication workflow](.github/workflows/pages.yml) rebuilds the reviewed report from the committed CSVs and checks for differences before deployment. It publishes only the report folder. The separate validation job tests live sources so later revisions cannot silently change the published figures.

## License and credit

The [MIT license](LICENSE) applies to original project code. Data and derived figures retain their source terms. Credit [Our World in Data and the underlying providers](https://github.com/owid/energy-data#license) and [Ember Yearly Electricity Data](https://ember-energy.org/data/yearly-electricity-data/) when reusing the analysis. See [Ember’s CC BY 4.0 terms](https://ember-energy.org/creative-commons/) and the source codebook for series-specific attribution. Plotly.js retains its [MIT license](https://github.com/plotly/plotly.js/blob/main/LICENSE).

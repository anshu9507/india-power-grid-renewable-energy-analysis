"""Compute annual and endpoint indicators without imputing missing values."""

import duckdb
import pandas as pd

from common import DB, ROOT, TABLES, log


def save(frame: pd.DataFrame, name: str) -> None:
    frame.to_csv(TABLES / (name + ".csv"), index=False, float_format="%.10f")


def main() -> None:
    """Use explicit calendar joins for year-on-year changes."""
    with duckdb.connect(str(DB), read_only=True) as db:
        sql = ROOT / "sql"
        bench = db.sql((sql / "benchmarks.sql").read_text()).df()
        save(bench, "regional_benchmarking")
        d = db.sql((sql / "india.sql").read_text()).df().set_index("year")
        mix = db.sql((sql / "fuel_mix.sql").read_text()).df()
    save(mix, "fuel_mix_trends")
    end = int(d.generation_twh.last_valid_index())
    d = d.reindex(range(2010, end + 1))
    if end <= 2020 or d.loc[[2015, 2019, 2020, end]].isna().any().any():
        raise ValueError("Missing required India endpoint values")
    periods = [(2015, 2019), (2020, end)]
    sw = d.solar_wind_twh
    velocity = pd.DataFrame(
        {
            "solar_wind_twh": sw,
            "yoy_pct": sw.pct_change(fill_method=None).replace(
                float("inf"), float("nan")
            )
            * 100,
        }
    )
    for start, stop in periods:
        velocity.loc[start:stop, "period"] = f"{start}–{stop}"
        velocity.loc[start:stop, "cagr_pct"] = (
            100 * ((sw[stop] / sw[start]) ** (1 / (stop - start)) - 1)
            if sw[start] > 0
            else None
        )
    save(velocity.reset_index(), "renewable_transition_velocity")
    recovery = []
    for start, stop in periods:
        for year in range(start + 1, stop + 1):
            diff = d.loc[year] - d.loc[start]
            row = {
                "start_year": start,
                "end_year": year,
                "demand_start_twh": d.at[start, "demand_twh"],
                "demand_end_twh": d.at[year, "demand_twh"],
                "demand_change_twh": diff.demand_twh,
            }
            for fuel in ("renewables", "coal", "fossil", "nuclear", "net_imports"):
                delta = diff[fuel + "_twh"]
                row[fuel + "_change_twh"] = delta
                row[fuel + "_contribution_pct"] = (
                    100 * delta / diff.demand_twh if diff.demand_twh else None
                )
            recovery.append(row)
    save(pd.DataFrame(recovery), "coal_dependency_and_recovery")
    changes = d[
        ["generation_twh", "emissions_mtco2e", "solar_wind_twh", "coal_twh"]
    ].diff()
    z = (changes - changes.mean()) / changes.std(ddof=0).replace(0, float("nan"))
    anomalies = pd.concat(
        [
            pd.DataFrame(
                {
                    "metric": k,
                    "yoy_delta": changes[k],
                    "z_score": z[k],
                    "spike": z[k].abs() >= 2,
                    "largest_absolute_change": changes[k].abs()
                    == changes[k].abs().max(),
                }
            )
            for k in changes
        ]
    ).reset_index()
    save(anomalies[anomalies.year > 2010], "anomalies_and_inflections")
    log(
        "metrics",
        latest=end,
        solar_wind_cagr=velocity.at[end, "cagr_pct"],
        **recovery[-1],
    )


if __name__ == "__main__":
    main()

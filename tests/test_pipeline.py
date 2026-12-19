"""Run after main.py. Check accounting, source validation and deliverable integrity."""

import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import duckdb
import numpy as np
import pandas as pd
import plotly.io as pio

from src.common import CHARTS, DB, PLOTS, REPORT, ROOT, TABLES


class PipelineTests(unittest.TestCase):
    def test_warehouse(self) -> None:
        with duckdb.connect(str(DB), read_only=True) as db:
            for table in [
                "dim_countries",
                "fact_global_benchmarks",
                "fact_india_generation",
            ]:
                count = db.table(table).count("*").fetchone()[0]
                self.assertEqual(
                    count, len(pd.read_parquet(DB.parent / (table + ".parquet")))
                )
            data = db.table("fact_global_benchmarks").df()
            self.assertEqual(data.country.nunique(), 5)
            self.assertFalse(data.duplicated(["country", "year"]).any())
            india = data[data.country == "India"].set_index("year").sort_index()
            mix = (
                pd.read_csv(TABLES / "fuel_mix_trends.csv")
                .groupby("year")
                .sum(numeric_only=True)
            )
            np.testing.assert_allclose(mix.share_pct, 100, atol=0.05)
            np.testing.assert_allclose(
                mix.generation_twh, india.generation_twh, atol=0.1
            )
            v = pd.read_csv(TABLES / "renewable_transition_velocity.csv").set_index(
                "year"
            )
            sw = india.solar_twh + india.wind_twh
            for a, b in [(2015, 2019), (2020, int(v.index.max()))]:
                self.assertAlmostEqual(
                    sw.loc[a] * (1 + v.loc[b, "cagr_pct"] / 100) ** (b - a), sw.loc[b]
                )

    def test_balance(self) -> None:
        d = pd.read_csv(TABLES / "coal_dependency_and_recovery.csv")
        np.testing.assert_allclose(
            d.demand_change_twh,
            d.renewables_change_twh
            + d.fossil_change_twh
            + d.nuclear_change_twh
            + d.net_imports_change_twh,
            atol=0.1,
        )

    def test_figures(self) -> None:
        html = REPORT.read_text()
        self.assertEqual(html.count('src="https://cdn.plot.ly/'), 1)
        self.assertEqual(html.count("Plotly.newPlot("), 4)
        for key in PLOTS:
            self.assertTrue(pio.read_json(CHARTS / (key + ".json")).data)
            self.assertIn(f'id="{key}"', html)
            self.assertGreater((CHARTS / (key + ".html")).stat().st_size, 1000000)

    def test_optional_outage(self) -> None:
        with patch.object(sys, "path", [str(ROOT / "src"), *sys.path]):
            stage = importlib.import_module("01_fetch_data")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            with (
                patch.object(stage, "MANIFEST", path),
                patch.object(stage, "RAW", Path(tmp)),
                patch.object(stage, "log"),
                patch.object(
                    stage, "fetch", side_effect=[None, stage.requests.Timeout("test")]
                ),
            ):
                stage.main()
                self.assertIn(
                    "error",
                    json.loads(path.read_text())["ember_yearly_electricity.csv"],
                )
            bad = Path(tmp) / "bad.csv"
            bad.write_text("country,year\nIndia,2022\n")
            with self.assertRaises(ValueError):
                stage.inspect_csv(bad, True)

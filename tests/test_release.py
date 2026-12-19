"""Regression checks on raw data, warehouse contracts and published indicators."""

import json
import unittest

import duckdb
import numpy as np
import pandas as pd

from src.common import DB, EMBER, MANIFEST, OWID, RAW, REPORT, ROOT, TABLES


class ReleaseTests(unittest.TestCase):
    def test_eu_reconciliation(self) -> None:
        """Validate the area alias and the aggregate against actual member totals."""
        if json.loads(MANIFEST.read_text())[EMBER].get("error"):
            self.skipTest("Optional Ember feed unavailable")
        raw = pd.read_csv(RAW / EMBER)
        total = raw[
            (raw.Year >= 2010) & (raw["Electricity source"] == "Total generation")
        ]
        eu = total[total.Area == "EU"].set_index("Year")["Generation (TWh)"]
        members = total[total["EU member"].eq(True)].groupby("Year")["Generation (TWh)"]
        audit = pd.read_csv(TABLES / "data_quality_audit.csv")
        observed = (
            audit[audit.country == "European Union (27)"]
            .set_index("year")
            .ember_generation_twh
        )
        common = observed.index.intersection(eu.index)
        self.assertGreater(len(common), 0)
        self.assertTrue(members.count().loc[common].eq(27).all())
        np.testing.assert_allclose(observed.loc[common], eu.loc[common])
        np.testing.assert_allclose(
            observed.loc[common], members.sum().loc[common], atol=0.02
        )

    def test_duplicate_key_rejected(self) -> None:
        with duckdb.connect(str(DB)) as db:
            db.begin()
            try:
                with self.assertRaises(duckdb.ConstraintException):
                    db.execute(
                        "INSERT INTO fact_global_benchmarks SELECT * FROM fact_global_benchmarks LIMIT 1"
                    )
            finally:
                db.rollback()

    def test_zero_distinct_from_null(self) -> None:
        with duckdb.connect() as db:
            db.execute("""CREATE TABLE fact_india_generation AS SELECT 2020 AS year,
                10 AS generation_twh, 0 AS coal_twh, NULL::INTEGER AS solar_twh,
                1 AS wind_twh, 2 AS hydro_twh, 1 AS nuclear_twh,
                2 AS biofuel_twh, 3 AS gas_twh, 1 AS oil_twh""")
            mix = db.sql((ROOT / "sql/fuel_mix.sql").read_text()).df().set_index("fuel")
            self.assertEqual(mix.loc["Coal", "share_pct"], 0)
            self.assertTrue(pd.isna(mix.loc["Solar", "share_pct"]))

    def test_shares_against_source(self) -> None:
        df = pd.read_csv(
            RAW / OWID,
            usecols=["country", "year", "renewables_share_elec", "coal_share_elec"],
        )
        source = df[(df.country == "India") & (df.year >= 2010)].set_index("year")
        bench = (
            pd.read_csv(TABLES / "regional_benchmarking.csv")
            .query("country=='India'")
            .set_index("year")
        )
        coal = (
            pd.read_csv(TABLES / "fuel_mix_trends.csv")
            .query("fuel=='Coal'")
            .set_index("year")
        )
        np.testing.assert_allclose(
            bench.renewable_share_pct,
            source.loc[bench.index, "renewables_share_elec"],
            atol=0.001,
        )
        np.testing.assert_allclose(
            coal.share_pct, source.loc[coal.index, "coal_share_elec"], atol=0.001
        )

    def test_offline_report(self) -> None:
        html = REPORT.with_name("offline.html").read_text()
        self.assertNotIn('src="https://cdn.plot.ly/', html)
        self.assertIn(REPORT.with_name("plotly.min.js").read_text(), html)

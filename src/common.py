"""Shared paths and data contracts."""

import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
DB = ROOT / "data/processed/energy_analytics.duckdb"
TABLES = ROOT / "outputs/tables"
CHARTS = ROOT / "outputs/charts"
REPORT = ROOT / "report/index.html"
MANIFEST = RAW / "data_manifest.json"
OWID = "owid_energy_data.csv"
EMBER = "ember_yearly_electricity.csv"
SOURCES = {
    OWID: "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
    EMBER: "https://storage.googleapis.com/emb-prod-bkt-publicdata/public-downloads/yearly_full_release_long_format.csv",
}
FUELS = {
    "coal": "Coal",
    "solar": "Solar",
    "wind": "Wind",
    "hydro": "Hydro",
    "nuclear": "Nuclear",
    "biofuel": "Bioenergy",
    "gas": "Gas",
    "oil": "Oil",
}
FIELDS = {
    **{k + "_electricity": k + "_twh" for k in (*FUELS, "renewables", "fossil")},
    "electricity_generation": "generation_twh",
    "electricity_demand": "demand_twh",
    "electricity_demand_per_capita": "demand_kwh_per_person",
    "carbon_intensity_elec": "intensity_gco2e_per_kwh",
    "greenhouse_gas_emissions": "emissions_mtco2e",
}


def now() -> str:
    return datetime.now(UTC).isoformat()


def log(event: str, **fields: object) -> None:
    print(json.dumps(dict(time=now(), event=event, **fields)), flush=True)


PLOTS = ("mix", "recovery", "intensity", "waterfall")
CONFIG = {"responsive": True, "displaylogo": False, "displayModeBar": False}

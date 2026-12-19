"""Build an annual warehouse using only OWID fields of known units."""

import json

import duckdb

from common import DB, EMBER, FIELDS, MANIFEST, OWID, RAW, TABLES


def main() -> None:
    """Check grain, physical units and aggregate consistency before export."""
    DB.parent.mkdir(exist_ok=True, parents=True)
    TABLES.mkdir(exist_ok=True, parents=True)
    with duckdb.connect(str(DB)) as db:
        db.begin()
        db.execute("""create or replace table dim_countries(country varchar primary key, code varchar unique);
  insert into dim_countries values ('India','IND'),('China','CHN'),('United States','USA'),('European Union (27)','EU27'),('World','WORLD')""")
        projection = ", ".join(f'"{k}"::double as {v}' for k, v in FIELDS.items())
        db.execute(
            f"""create or replace table fact_global_benchmarks as
   select country,year::integer as year,{projection}
   from read_csv(?,all_varchar=true) join dim_countries using(country)
   where year::integer>=2010 order by country, year""",
            [str(RAW / OWID)],
        )
        db.execute("""alter table fact_global_benchmarks add primary key(country,year);
   create or replace table fact_india_generation as select * from fact_global_benchmarks where country='India' order by year""")
        invalid = " or ".join(f"({v}<0 or not isfinite({v}))" for v in FIELDS.values())
        db.execute(f"""create temp table checks as select country,year,
   generation_twh-renewables_twh-fossil_twh-nuclear_twh as balance_error_twh,
   intensity_gco2e_per_kwh-1000*emissions_mtco2e/nullif(generation_twh,0) as intensity_error_gco2e_per_kwh,
   ({invalid} or generation_twh=0 or abs(balance_error_twh)>0.1 or abs(intensity_error_gco2e_per_kwh)>1) as unit_error,
   concat_ws(',',{",".join(f"if({v} is null,'{v}',null)" for v in FIELDS.values())}) as missing_fields
   from fact_global_benchmarks""")
        db.execute(
            "create temp table reference(country varchar,year integer,ember_generation_twh double,ember_capacity_gw double)"
        )
        if not json.loads(MANIFEST.read_text())[EMBER].get("error"):
            db.execute(
                """insert into reference select case when Area='EU' then 'European Union (27)' else Area end, Year,"Generation (TWh)","Capacity (GW)"
    from read_csv(?) where "Electricity source"='Total generation' and Year>=2010""",
                [str(RAW / EMBER)],
            )
        audit = db.sql("""select c.*, r.ember_generation_twh,r.ember_capacity_gw,
    r.ember_generation_twh-b.generation_twh as ember_minus_owid_twh
    from checks c join fact_global_benchmarks b using(country,year)
    left join reference r using(country,year) order by country,year""").df()
        audit.to_csv(
            TABLES / "data_quality_audit.csv", index=False, float_format="%.6f"
        )
        if (
            audit.unit_error.any()
            or audit.country.nunique() != 5
            or audit.duplicated(["country", "year"]).any()
        ):
            raise ValueError("Warehouse validation failed. See audit.")
        db.commit()
        for table in (
            "fact_global_benchmarks",
            "fact_india_generation",
            "dim_countries",
        ):
            db.table(table).to_parquet(str(DB.parent / (table + ".parquet")))


if __name__ == "__main__":
    main()

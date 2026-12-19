-- Retain unknown measurements as NULL rather than dropping source-year rows.
SELECT year, fuel, output_twh AS generation_twh,
       100 * output_twh / NULLIF(generation_twh, 0) AS share_pct
FROM fact_india_generation
UNPIVOT INCLUDE NULLS (
    output_twh FOR fuel IN (
        coal_twh AS Coal, solar_twh AS Solar, wind_twh AS Wind,
        hydro_twh AS Hydro, nuclear_twh AS Nuclear, biofuel_twh AS Bioenergy,
        gas_twh AS Gas, oil_twh AS Oil
    )
)
ORDER BY year, fuel;

-- Positive net imports increase supply available to domestic consumers.
SELECT * EXCLUDE (country),
       solar_twh + wind_twh AS solar_wind_twh,
       demand_twh - generation_twh AS net_imports_twh
FROM fact_india_generation
ORDER BY year;

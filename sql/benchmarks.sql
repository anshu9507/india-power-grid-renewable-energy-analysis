-- Generation share uses output, not consumption or capacity.
SELECT country, year,
       100 * renewables_twh / NULLIF(generation_twh, 0) AS renewable_share_pct,
       demand_kwh_per_person, intensity_gco2e_per_kwh
FROM fact_global_benchmarks
ORDER BY country, year;

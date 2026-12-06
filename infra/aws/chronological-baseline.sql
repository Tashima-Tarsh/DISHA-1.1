-- Observed runs and wickets only. Conditional on historical roster listing; not calibrated fantasy projections.
-- Same-date records excluded. No future data, no imputed role or XI.
CREATE TABLE player_baseline_180d WITH (format='PARQUET') AS WITH daily AS (
 SELECT player_id,match_type,gender,CAST(match_date AS date) AS day,
 count(*) AS n,sum(runs) AS sum_runs,sum(wickets) AS sum_wickets,
 sum(CAST(runs AS double)*runs) AS sq_runs,sum(CAST(wickets AS double)*wickets) AS sq_wickets
 FROM player_match_observed GROUP BY 1,2,3,4
), history AS (
 SELECT *,sum(n) OVER w AS prior_n,sum(sum_runs) OVER w AS prior_runs,
 sum(sum_wickets) OVER w AS prior_wickets,sum(sq_runs) OVER w AS prior_sq_runs,
 sum(sq_wickets) OVER w AS prior_sq_wickets
 FROM daily WINDOW w AS (PARTITION BY player_id,match_type,gender ORDER BY day RANGE BETWEEN INTERVAL '180' DAY PRECEDING AND INTERVAL '1' DAY PRECEDING)
)
SELECT p.match_id,p.player_id,p.match_type,p.gender,p.match_date,p.runs AS observed_runs,p.wickets AS observed_wickets,h.prior_n,
 CAST(h.prior_runs AS double)/NULLIF(h.prior_n,0) AS forecast_runs,
 CAST(h.prior_wickets AS double)/NULLIF(h.prior_n,0) AS forecast_wickets,
 greatest(0.0,h.prior_sq_runs/NULLIF(h.prior_n,0)-pow(CAST(h.prior_runs AS double)/NULLIF(h.prior_n,0),2)) AS empirical_runs_variance,
 greatest(0.0,h.prior_sq_wickets/NULLIF(h.prior_n,0)-pow(CAST(h.prior_wickets AS double)/NULLIF(h.prior_n,0),2)) AS empirical_wickets_variance,
 'LISTED_PLAYER_180_DAY_BASELINE_NOT_FANTASY_POINTS' AS evidence
FROM player_match_observed p JOIN history h ON p.player_id=h.player_id AND p.match_type=h.match_type AND p.gender=h.gender AND CAST(p.match_date AS date)=h.day;

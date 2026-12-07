-- Select independently by MAE on 2023-24; report held-out 2025+ only.
WITH validation AS (
 SELECT match_type,hl,k,count(*) AS n,avg(abs(predicted_runs-observed_runs)) AS run_mae,avg(abs(predicted_wickets-observed_wickets)) AS wicket_mae
 FROM player_recency_shrinkage_candidates WHERE match_date BETWEEN '2023-01-01' AND '2024-12-31' GROUP BY 1,2,3
), choices AS (
 SELECT *,row_number() OVER(PARTITION BY match_type ORDER BY run_mae,hl,k) AS run_rank,row_number() OVER(PARTITION BY match_type ORDER BY wicket_mae,hl,k) AS wicket_rank FROM validation
), runs AS (
 SELECT p.match_type,count(*) AS n,avg(abs(p.predicted_runs-p.observed_runs)) AS mae,c.hl,c.k,c.run_mae
 FROM player_recency_shrinkage_candidates p JOIN choices c ON p.match_type=c.match_type AND p.hl=c.hl AND p.k=c.k AND c.run_rank=1
 WHERE p.match_date >= '2025-01-01' GROUP BY 1,4,5,6
), wickets AS (
 SELECT p.match_type,count(*) AS n,avg(abs(p.predicted_wickets-p.observed_wickets)) AS mae,c.hl,c.k,c.wicket_mae
 FROM player_recency_shrinkage_candidates p JOIN choices c ON p.match_type=c.match_type AND p.hl=c.hl AND p.k=c.k AND c.wicket_rank=1
 WHERE p.match_date >= '2025-01-01' GROUP BY 1,4,5,6
)
SELECT r.match_type,r.n,r.hl AS runs_half_life,r.k AS runs_k,r.mae AS runs_test_mae,w.hl AS wickets_half_life,w.k AS wickets_k,w.mae AS wickets_test_mae FROM runs r JOIN wickets w ON r.match_type=w.match_type ORDER BY 1;

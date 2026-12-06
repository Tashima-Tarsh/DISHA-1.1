-- Restricted empirical research: nine simple events only; omit deliveries directly after wides/no-balls and unrepresentable events. Warehouse does not expose DLS status. No individual skill inferred for unseen players. Phase priors are not promoted into prediction runtime.
CREATE TABLE delivery_cold_start_observed WITH (format='PARQUET') AS
WITH wk AS (
 SELECT match_id,innings_number,over_number,delivery_sequence,count(*) AS n,
 max(kind) AS kind,max(player_out_id) AS player_out_id
 FROM wickets GROUP BY 1,2,3,4
), observed AS (
 SELECT d.match_id,m.match_date,m.gender,d.batter_id,d.bowler_id,
 CASE WHEN d.over_number<6 THEN 'FIRST_6' WHEN d.over_number<15 THEN 'OVERS_7_15' ELSE 'OVERS_16_PLUS' END AS phase,
 coalesce(lag(CASE WHEN d.wides>0 OR d.noballs>0 THEN 1 ELSE 0 END) OVER (PARTITION BY d.match_id,d.innings_number ORDER BY d.over_number,d.delivery_sequence),0) AS after_extra,
 CASE
 WHEN w.n=1 AND w.kind IN ('bowled','caught','caught and bowled','lbw','stumped','hit wicket') AND w.player_out_id=d.batter_id AND d.total_runs=0 AND d.extras_runs=0 THEN 'WICKET'
 WHEN w.n IS NULL AND d.batter_runs=0 AND d.extras_runs=1 AND d.wides=1 THEN 'WIDE'
 WHEN w.n IS NULL AND d.batter_runs=0 AND d.extras_runs=1 AND d.noballs=1 THEN 'NO_BALL'
 WHEN w.n IS NULL AND d.extras_runs=0 AND d.batter_runs IN (0,1,2,3,4,6) AND d.non_boundary IS DISTINCT FROM true THEN CAST(d.batter_runs AS varchar)
 END AS outcome
 FROM deliveries d JOIN matches m ON d.match_id=m.match_id
 LEFT JOIN wk w ON d.match_id=w.match_id AND d.innings_number=w.innings_number AND d.over_number=w.over_number AND d.delivery_sequence=w.delivery_sequence
 WHERE m.match_type IN ('T20','IT20') AND m.overs_limit=20 AND m.balls_per_over=6 AND NOT d.super_over AND d.batter_id IS NOT NULL AND d.bowler_id IS NOT NULL
)
SELECT match_id,match_date,gender,batter_id,bowler_id,phase,outcome FROM observed WHERE outcome IS NOT NULL AND after_extra=0;

WITH train AS (SELECT * FROM delivery_cold_start_observed WHERE match_date<'2025-01-01'),
 seen_bat AS (SELECT DISTINCT gender,batter_id FROM train),seen_bowl AS (SELECT DISTINCT gender,bowler_id FROM train),
 counts AS (SELECT gender,phase,outcome,count(*) AS n FROM train GROUP BY 1,2,3),
 prob AS (SELECT *,CAST(n AS double)/sum(n) OVER(PARTITION BY gender,phase) AS p FROM counts),
 test AS (SELECT t.*,b.batter_id IS NULL AS unseen_batter,o.bowler_id IS NULL AS unseen_bowler FROM delivery_cold_start_observed t
 LEFT JOIN seen_bat b ON t.gender=b.gender AND t.batter_id=b.batter_id LEFT JOIN seen_bowl o ON t.gender=o.gender AND t.bowler_id=o.bowler_id
 WHERE t.match_date>='2025-01-01')
 SELECT t.gender,CASE WHEN t.unseen_batter AND t.unseen_bowler THEN 'both_unseen' WHEN t.unseen_batter THEN 'batter_unseen' WHEN t.unseen_bowler THEN 'bowler_unseen' ELSE 'both_seen' END AS coverage,
 count(*) AS deliveries,count_if(p.p IS NULL) AS outcomes_without_training_support,
 avg(-ln(p.p)) AS phase_prior_log_loss
 FROM test t LEFT JOIN prob p ON t.gender=p.gender AND t.phase=p.phase AND t.outcome=p.outcome GROUP BY 1,2 ORDER BY 1,2;

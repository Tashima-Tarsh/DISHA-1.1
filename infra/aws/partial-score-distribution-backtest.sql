-- Retrospective counterfactual current-profile partial components: runs, boundaries, credited wickets, batting milestones and wicket hauls only.
-- No inferred XI, fielding, dismissal type, dot/maiden, strike-rate, economy or multiplier; ODM treated as ODI-like research convention, IT20 as T20-like. Not an official historical score or contest payout.
-- Listed-player conditional cohort; 7-day embargo and minimum 10 prior records in 365 days. Approximate empirical quantiles, not guaranteed coverage.
CREATE TABLE observed_partial_score_distribution_v1 WITH (format='PARQUET') AS
WITH observed AS (
 SELECT match_id,player_id,team,match_date,match_type,gender,
 runs+4*fours+6*sixes+30*wickets+
 CASE WHEN match_type IN ('T20','IT20') THEN CASE WHEN runs>=100 THEN 16 WHEN runs>=75 THEN 12 WHEN runs>=50 THEN 8 WHEN runs>=25 THEN 4 ELSE 0 END
 ELSE CASE WHEN runs>=150 THEN 24 WHEN runs>=125 THEN 20 WHEN runs>=100 THEN 16 WHEN runs>=75 THEN 12 WHEN runs>=50 THEN 8 WHEN runs>=25 THEN 4 ELSE 0 END END+
 CASE WHEN match_type IN ('T20','IT20') THEN CASE WHEN wickets>=5 THEN 12 WHEN wickets>=4 THEN 8 WHEN wickets>=3 THEN 4 ELSE 0 END
 ELSE CASE WHEN wickets>=6 THEN 12 WHEN wickets>=5 THEN 8 WHEN wickets>=4 THEN 4 ELSE 0 END END AS partial_score
 FROM player_match_observed WHERE match_type IN ('T20','IT20','ODI','ODM')
), hist AS (
 SELECT *,count(*) OVER win AS history_n,avg(partial_score) OVER win AS expected_partial,
 approx_percentile(partial_score,0.1) OVER win AS q10,
 approx_percentile(partial_score,0.5) OVER win AS q50,
 approx_percentile(partial_score,0.9) OVER win AS q90
 FROM observed WINDOW win AS (PARTITION BY player_id,match_type,gender ORDER BY CAST(match_date AS date) RANGE BETWEEN INTERVAL '365' DAY PRECEDING AND INTERVAL '7' DAY PRECEDING)
)
SELECT *, 'CURRENT_PROFILE_PARTIAL_SCORE_ONLY_NOT_ACTUAL_CONTEST_POINTS' AS evidence
FROM hist WHERE match_date >= '2025-01-01' AND history_n>=10;

SELECT match_type,gender,count(*) AS player_match_rows,
 avg(abs(partial_score-expected_partial)) AS mean_mae,
 avg(abs(partial_score-q50)) AS median_mae,
 avg(CASE WHEN partial_score BETWEEN q10 AND q90 THEN 1.0 ELSE 0.0 END) AS nominal_80_interval_coverage,
 avg(q90-q10) AS mean_interval_width,
 avg(greatest(0.1*(partial_score-q10),-0.9*(partial_score-q10))) AS q10_pinball,
 avg(greatest(0.9*(partial_score-q90),-0.1*(partial_score-q90))) AS q90_pinball
FROM observed_partial_score_distribution_v1 GROUP BY 1,2 ORDER BY 1,2;

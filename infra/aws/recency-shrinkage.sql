-- Retrospective research conditional on listed appearance, not a verified pre-match lineup.
-- Format/gender priors (not role priors); 7-day embargo mitigates multi-day leakage.
-- Tune on 2023-24 only; report 2025+ separately. Variance is descriptive, not calibrated.
CREATE TABLE player_recency_shrinkage_candidates WITH (format='PARQUET') AS
WITH daily AS (
 SELECT player_id,match_type,gender,CAST(match_date AS date) AS day,count(*) AS n,
 sum(runs) AS r,sum(wickets) AS w,sum(CAST(runs AS double)*runs) AS rr,sum(CAST(wickets AS double)*wickets) AS ww
 FROM player_match_observed WHERE match_type IN ('T20','IT20','ODI','ODM') GROUP BY 1,2,3,4
), weighted AS (
 SELECT d.*,hl,exp(ln(2.0)*date_diff('day',DATE '2026-12-04',day)/hl) AS weight
 FROM daily d CROSS JOIN (VALUES (30.0),(60.0),(90.0)) AS h(hl)
), hist AS (
 SELECT *,sum(n) OVER win AS prior_n,sum(n*weight) OVER win AS sw,sum(n*weight*weight) OVER win AS sw2,
 sum(r*weight) OVER win AS sr,sum(w*weight) OVER win AS sx,sum(rr*weight) OVER win AS srr,sum(ww*weight) OVER win AS sxx
 FROM weighted WINDOW win AS (PARTITION BY player_id,match_type,gender,hl ORDER BY day RANGE BETWEEN INTERVAL '180' DAY PRECEDING AND INTERVAL '7' DAY PRECEDING)
), group_day AS (
 SELECT match_type,gender,day,sum(n) AS n,sum(r) AS r,sum(w) AS w FROM daily GROUP BY 1,2,3
), group_hist AS (
 SELECT *,sum(n) OVER win AS gn,sum(r) OVER win AS gr,sum(w) OVER win AS gw
 FROM group_day WINDOW win AS (PARTITION BY match_type,gender ORDER BY day RANGE BETWEEN INTERVAL '180' DAY PRECEDING AND INTERVAL '7' DAY PRECEDING)
), features AS (
 SELECT p.match_id,p.player_id,p.match_date,p.match_type,p.gender,p.runs AS observed_runs,p.wickets AS observed_wickets,h.hl,h.prior_n,
 pow(h.sw,2)/NULLIF(h.sw2,0) AS neff,h.sr/NULLIF(h.sw,0) AS pr,h.sx/NULLIF(h.sw,0) AS pw,
 greatest(0.0,h.srr/NULLIF(h.sw,0)-pow(h.sr/NULLIF(h.sw,0),2)) AS runs_variance,
 greatest(0.0,h.sxx/NULLIF(h.sw,0)-pow(h.sx/NULLIF(h.sw,0),2)) AS wickets_variance,
 CAST(g.gr AS double)/NULLIF(g.gn,0) AS gr,CAST(g.gw AS double)/NULLIF(g.gn,0) AS gw
 FROM player_match_observed p JOIN hist h ON p.player_id=h.player_id AND p.match_type=h.match_type AND p.gender=h.gender AND CAST(p.match_date AS date)=h.day
 JOIN group_hist g ON p.match_type=g.match_type AND p.gender=g.gender AND CAST(p.match_date AS date)=g.day
 WHERE p.match_date >= '2023-01-01' AND h.prior_n>=5 AND g.gn>=100
)
SELECT f.match_id,f.player_id,f.match_date,f.match_type,f.gender,f.observed_runs,f.observed_wickets,hl,prior_n,neff,k,
 (neff*pr+k*gr)/(neff+k) AS predicted_runs,(neff*pw+k*gw)/(neff+k) AS predicted_wickets,
 runs_variance,wickets_variance
FROM features f CROSS JOIN (VALUES (0.0),(5.0),(20.0)) AS s(k);

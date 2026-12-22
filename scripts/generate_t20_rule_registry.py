#!/usr/bin/env python3
"""Generate config/intelligence/t20_rules.yaml + .audit/* from range mapping.

Status semantics: VERIFIED_COMPLETE only where a test run in this session
exercises the behaviour; IMPLEMENTED_NOT_VERIFIED where code exists but was
not exercised here; PARTIAL where heuristic/single-venue/unvalidated; 
NOT_IMPLEMENTED / BLOCKED where absent or data/authorization is missing.
Missing evidence is never recorded as zero effect.
Usage: python scripts/generate_t20_rule_registry.py [--evidence-json PATH]
"""
import json, subprocess, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
RULES = [l.strip() for l in """\
R001 First innings score distribution|R002 Second innings score distribution|R003 Bat-first versus chase advantage|R004 Powerplay wickets|R005 Middle-over wickets|R006 Death-over wickets|R007 Pace versus spin effectiveness|R008 Straight boundary dimensions|R009 Square boundary dimensions|R010 Bowling-end advantage|R011 Altitude and carry|R012 Outfield speed|R013 Day versus night|R014 Recent versus long-term venue behaviour|R015 Player venue history|R016 Soil characteristics|R017 Fresh versus used pitch|R018 Grass coverage|R019 Surface hardness|R020 Bounce consistency|R021 Seam movement|R022 Swing|R023 Spin and turn|R024 Pitch deterioration|R025 Dew probability|R026 Humidity|R027 Temperature|R028 Wind direction and speed|R029 Rain interruption|R030 Reduced overs and revised targets|R031 Batting position probability|R032 Opening partnership strength|R033 Left-right opening pair|R034 Left-left opening pair|R035 Right-right opening pair|R036 New-ball vulnerability|R037 First five-ball dismissal|R038 First ten-ball dismissal|R039 First twenty-ball scoring|R040 Settled batter acceleration|R041 Dot-ball pressure|R042 Boundary capability|R043 Strike rotation|R044 Pace performance|R045 Spin performance|R046 Short-ball vulnerability|R047 Full-length vulnerability|R048 Yorker vulnerability|R049 Slower-ball performance|R050 Required-run-rate pressure|R051 New-ball selection|R052 First-over selection|R053 Second-over selection|R054 Expected overs|R055 Full quota probability|R056 Powerplay allocation|R057 Middle-over allocation|R058 Death-over allocation|R059 Left-arm pace|R060 Right-arm pace|R061 Off-spin|R062 Leg-spin|R063 Left-arm orthodox|R064 Left-arm wrist-spin|R065 Speed distribution|R066 Variation effectiveness|R067 Wicket probability|R068 Economy distribution|R069 Dot-ball generation|R070 Workload and fatigue|R071 Right-hand batter versus left-arm pace|R072 Right-hand batter versus right-arm pace|R073 Left-hand batter versus right-arm pace|R074 Left-hand batter versus left-arm pace|R075 Right-hand batter versus off-spin|R076 Left-hand batter versus off-spin|R077 Right-hand batter versus leg-spin|R078 Left-hand batter versus leg-spin|R079 Right-hand batter versus left-arm orthodox|R080 Left-hand batter versus left-arm orthodox|R081 Right-hand batter versus left-arm wrist-spin|R082 Left-hand batter versus left-arm wrist-spin|R083 Individual head-to-head|R084 Matchup strike rate|R085 Matchup dismissal probability|R086 Expected confrontation deliveries|R087 Dismissal timing|R088 Runs before dismissal|R089 Venue and phase adjusted matchup|R090 Sparse evidence uncertainty|R091 Opening bowler preference|R092 Bowling change patterns|R093 Left-arm deployment against right-hand batter|R094 Right-arm deployment against left-hand batter|R095 Spin against vulnerable batter|R096 Change after wicket|R097 Change after expensive over|R098 Change against settled partnership|R099 Response to left-right strike changes|R100 Attacking field for new batter|R101 Defensive field for settled batter|R102 Hold back strike bowler|R103 Save death specialists|R104 Early death specialist deployment|R105 Part-time bowler introduction|R106 All-rounder bowling opportunity|R107 Batting promotion|R108 Batting demotion|R109 Power Surge decisions|R110 Chase pressure decisions|R111 Opening survival|R112 Opening domination|R113 Opening collapse|R114 Left-right strike rotation|R115 Partnership boundaries|R116 Recovery after wickets|R117 Acceleration|R118 Top-order success reduces middle-order opportunity|R119 Top-order failure increases middle-order opportunity|R120 Middle-order failure exposes finishers|R121 Finisher balls faced|R122 Not-out probability|R123 Lower-order opportunity|R124 Tail vulnerability|R125 Individual batting opportunity distribution|R126 First six legal balls|R127 First twelve legal balls|R128 First eighteen legal balls|R129 First thirty-six legal balls|R130 First sixty legal balls|R131 Powerplay domination|R132 Powerplay collapse|R133 Middle-over consolidation|R134 Middle-over acceleration|R135 Middle-over collapse|R136 Death acceleration|R137 Death collapse|R138 Consecutive wickets|R139 Wicketless partnership|R140 Required run rate|R141 Wickets remaining|R142 Balls remaining|R143 Early chase termination|R144 Failed chase and all out|R145 Close finish tie and Super Over|R146 Keeper catches|R147 Keeper stumpings|R148 Bowler-specific caught behind|R149 Spinner-keeper joint opportunity|R150 Boundary catches|R151 Inner-circle catches|R152 Run outs|R153 Direct and assisted run outs|R154 Dropped catch subsequent outcomes|R155 Substitute and designated fielder eligibility|R156 Last five matches|R157 Last ten matches|R158 Career performance|R159 Season performance|R160 Opposition performance|R161 Recent venue performance|R162 Equivalent conditions|R163 Role changes|R164 Batting position changes|R165 Bowling allocation changes|R166 Injury and fitness|R167 Return after absence|R168 Rest and travel|R169 Verified team news|R170 Competition strength adjustment|R171 Opposition batter-bowler negative correlation|R172 Dismissal timing adjusted correlation|R173 Opener pair positive correlation|R174 Opener-middle order conflict|R175 Top order-finisher conflict|R176 Middle-order recovery|R177 Bowler-keeper positive correlation|R178 Bowler-fielder positive correlation|R179 New-ball bowling pair|R180 Death bowling pair|R181 New-ball and death pair|R182 Same-team workload conflict|R183 Same-team wicket competition|R184 Opposition collapse bowling combination|R185 All-rounder specialist conflict|R186 All-rounder joint contribution|R187 Strong positive correlation|R188 Strong negative correlation|R189 Weak positive correlation|R190 Weak negative correlation|R191 Nonlinear dependency|R192 Scenario-specific correlation|R193 Joint upper-tail performance|R194 Three-player interaction|R195 Full XI joint distribution|R196 Base players|R197 Differentials|R198 Trump players|R199 False differentials|R200 High ownership downside|R201 Low ownership high ceiling|R202 Reject low ownership low ceiling|R203 Strong pair|R204 Weak pair|R205 Trump pair|R206 Trump triple|R207 Negative combination exclusion analysis|R208 Conditional combination|R209 Team stack|R210 Opposition collapse stack|R211 Batting domination stack|R212 Balanced scenario|R213 High ceiling lineup|R214 Downside risk|R215 Joint P90|R216 Joint P95|R217 Joint P99|R218 Scenario weighted lineup|R219 Contest relative strength|R220 Best feasible XI|R221 Captain ceiling|R222 Vice captain ceiling|R223 Positive C/VC correlation|R224 Negative C/VC correlation|R225 Captain ownership|R226 Vice captain ownership|R227 Joint C/VC ownership|R228 Differential captain|R229 Differential vice captain|R230 Trump C/VC pair|R231 All-rounder captain|R232 Bowler captain|R233 Opener captain|R234 Scenario-specific C/VC|R235 Contest-relative C/VC|R236 Spot size|R237 Maximum entries per participant|R238 Legal opponent lineups|R239 Marginal player ownership|R240 Joint ownership|R241 Captain ownership distribution|R242 Vice captain ownership distribution|R243 Opponent lineup correlation|R244 Duplicate lineup probability|R245 Identical C/VC duplication|R246 Contest score distribution|R247 Rank one probability|R248 Top five probability|R249 Top ten probability|R250 Ties and prize sharing|R251 Confirmed XI|R252 Platform eligible pool|R253 Eleven fantasy players|R254 Credit limit|R255 Role constraints|R256 Team limits|R257 Distinct captain and vice captain|R258 Legal delivery counting|R259 Wides|R260 No balls and free hits|R261 Byes and leg byes|R262 Legal dismissals|R263 Strike and replacement|R264 Bowling quota|R265 Consecutive over restrictions|R266 Field restrictions|R267 BBL Power Surge|R268 IPL Impact Player|R269 Designated batter fielder and replacements|R270 Season scoring and termination|R271 Conditional delivery outcomes|R272 Dynamic batter survival|R273 Bowler wicket hazard|R274 Competing dismissal risks|R275 Role uncertainty|R276 Batting order uncertainty|R277 Bowling workload uncertainty|R278 Pitch uncertainty|R279 Weather uncertainty|R280 Joint innings|R281 Conditional chase simulation|R282 Rare events|R283 Extreme fantasy outcomes|R284 Hierarchical player venue modelling|R285 Calibration|R286 Leakage prevention|R287 Chronological backtesting|R288 Training serving consistency|R289 Drift|R290 Prediction uncertainty|R291 Pre-toss prediction|R292 Post-toss prediction|R293 Confirmed player recalculation|R294 Reproducible seeds|R295 Convergence|R296 Scenario regression tests|R297 Dataset model versions|R298 AWS execution|R299 GitHub AWS consistency|R300 Persistent evidence tracker""".split("|")]

# (lo, hi, status, type, code, test, blocker/next)
MAP = [
 (1,3,"PARTIAL","venue","gl_engine/intelligence/venue_intelligence.py","intelligence_tests/test_bbl_simulation.py","single-venue ILT20 loader only; no multi-venue learned model"),
 (4,6,"PARTIAL","venue-phase","gl_engine/intelligence/venue_intelligence.py","intelligence_tests/test_bbl_simulation.py","phase wickets computed descriptively, not fed to delivery model"),
 (7,7,"PARTIAL","venue","gl_engine/intelligence/venue_intelligence.py","","pace/spin descriptive only"),
 (8,10,"NOT_IMPLEMENTED","","","","no boundary-dimension/bowling-end data source in repo"),
 (11,14,"NOT_IMPLEMENTED","","","","no altitude/outfield/day-night features in delivery model"),
 (15,15,"PARTIAL","venue","gl_engine/intelligence/venue_intelligence.py; delivery.py venue features","intelligence_tests/test_delivery_features.py","venue key feature exists; player-venue partial pooling not fitted"),
 (16,24,"NOT_IMPLEMENTED","","gl_engine/ball_simulator.py pitch_class heuristic","intelligence_tests/test_bbl_simulation.py","pitch_class is a label, not learned from soil/grass data; no data source"),
 (25,28,"PARTIAL","weather","gl_engine/intelligence/bbl_matchday.py (input validation only)","intelligence_tests/test_bbl_matchday.py","weather validated as input, never enters delivery probabilities; unknown = uncertainty required"),
 (29,30,"NOT_IMPLEMENTED","","","","no rain/DLS revised-target simulation"),
 (31,31,"IMPLEMENTED_NOT_VERIFIED","opportunity","gl_engine/intelligence/evidence.py; player_evidence.py","intelligence_tests/test_historical_evidence.py","run in full suite for verification"),
 (32,35,"PARTIAL","partnership","","","no opener-pair handedness model"),
 (36,43,"PARTIAL","batting","gl_engine/intelligence/delivery.py; conditional_model.py","","aggregate batter rates only; balls-faced buckets (5/10/20) not modelled"),
 (44,45,"PARTIAL","batting","gl_engine/intelligence/delivery.py","","pace/spin split of batter performance not separated"),
 (46,49,"NOT_IMPLEMENTED","","","","no length/variation ball data in Cricsheet"),
 (50,50,"PARTIAL","state","gl_engine/ball_simulator.py","","RRR pressure not a delivery feature"),
 (51,58,"PARTIAL","bowling","gl_engine/intelligence/bowling_spells.py; spell_intelligence.py","intelligence_tests/test_hierarchical_delivery.py","historical workload estimates; captain choice model P(bowler|state) not fitted"),
 (59,64,"PARTIAL","bowling","","","bowling style taxonomy not a model feature"),
 (65,66,"NOT_IMPLEMENTED","","","","no speed/variation data"),
 (67,69,"PARTIAL","bowling","gl_engine/intelligence/delivery.py (wicket/dot classes)","","hazard by phase only via features"),
 (70,70,"PARTIAL","bowling","gl_engine/intelligence/bowling_spells.py","","fatigue not modelled"),
 (71,82,"PARTIAL","matchup","gl_engine/intelligence/conditional_model.py match_probabilities; matchup_engine.py","","opt-in handedness/style plumbing added to simulator (only when lineup dicts carry hints); Cricsheet has no handedness labels so no trained effect; sparse cells shrink to batter prior"),
 (83,86,"PARTIAL","matchup","gl_engine/intelligence/conditional_model.py; gl_engine/matchup_engine.py","intelligence_tests/test_conditional_model.py","H2H counts exist; expected confrontation deliveries under strategies not modelled"),
 (87,88,"PARTIAL","matchup","gl_engine/ball_simulator.py","intelligence_tests/test_dismissal_simulator.py","dismissal timing from sim trajectories, not matchup-fitted"),
 (89,90,"IMPLEMENTED_NOT_VERIFIED","matchup","gl_engine/intelligence/conditional_model.py (strength shrinkage)","intelligence_tests/test_conditional_model.py","shrinkage exists; venue/phase adjustment of matchup is partial"),
 (91,110,"NOT_IMPLEMENTED","captain-tactics","","","no fitted captain bowling-change/batting-order policy model; heuristics in simulator spell_policy only"),
 (111,125,"PARTIAL","partnership","gl_engine/ball_simulator.py; cascading_opportunities.py","intelligence_tests/test_corrected_simulator_integration.py","opportunity cascade exists; opener survival/domination/collapse not separately calibrated"),
 (126,130,"PARTIAL","state","gl_engine/ball_simulator.py simulate_innings","intelligence_tests/test_corrected_simulator_integration.py","first-60-ball trajectories produced by sim; not scored as named scenarios"),
 (131,139,"NOT_IMPLEMENTED","scenario","","","scenario classifier (domination/collapse/acceleration) not implemented"),
 (140,142,"PARTIAL","state","gl_engine/ball_simulator.py","","state tracked; RRR not a model feature"),
 (143,145,"PARTIAL","state","gl_engine/ball_simulator.py","","chase termination emerges; Super Over/tie handling absent"),
 (146,149,"PARTIAL","fielding","gl_engine/intelligence/fielding.py; event_model.py","intelligence_tests/test_fielding.py","attribution rules validated; joint bowler-keeper probabilities NOT_CALIBRATED per event_model"),
 (150,154,"PARTIAL","fielding","gl_engine/intelligence/fielding.py; event_model.py","intelligence_tests/test_fielding.py; test_complete_events.py","catch/run-out attribution; dropped-catch outcomes absent"),
 (155,155,"PARTIAL","fielding","gl_engine/intelligence/fielding.py","intelligence_tests/test_fielding.py","XI membership enforced; substitute eligibility partial"),
 (156,162,"PARTIAL","form","gl_engine/intelligence/player_evidence.py; evidence.py","intelligence_tests/test_historical_evidence.py","career aggregates; recency windows (L5/L10) not explicit features"),
 (163,165,"PARTIAL","form","gl_engine/intelligence/player_evidence.py","","role/position change not modelled as features"),
 (166,169,"BLOCKED","form","","","no authorized injury/news data feed in repo; must not invent"),
 (170,170,"PARTIAL","form","gl_engine/intelligence/competition_context.py; competition_evidence.py","intelligence_tests/test_competition_context.py","context present; strength adjustment uncalibrated"),
 (171,171,"VERIFIED_COMPLETE","correlation","gl_engine/intelligence/joint_statistics.py joint_pair_report; gl_engine/correlation_engine.py (empirical, hardcoded removed)","intelligence_tests/test_t20_joint_statistics.py; tests/test_correlation_engine_empirical.py","opposition pairs measured from aligned draws incl. negative; dismissal-timing adjustment (R172) absent"),
 (172,186,"PARTIAL","correlation","gl_engine/intelligence/joint_statistics.py; correlation_engine.py","","empirical aligned-draw stats in joint_statistics.py + correlation_engine.py (hardcoded coefficients REMOVED 2026-12-22, fail-closed without samples); named conflicts (179-186) not labelled models"),
 (187,190,"VERIFIED_COMPLETE","correlation","gl_engine/intelligence/joint_statistics.py","intelligence_tests/test_t20_joint_statistics.py","Pearson+Spearman magnitudes from aligned draws; constant column -> None tested"),
 (191,191,"PARTIAL","correlation","gl_engine/intelligence/joint_statistics.py tail_lift","intelligence_tests/test_t20_joint_statistics.py","tail lift captures nonlinear dependence descriptively; no copula fit"),
 (192,193,"VERIFIED_COMPLETE","correlation","gl_engine/intelligence/joint_statistics.py conditional_pair_report + tail_lift","intelligence_tests/test_t20_joint_statistics.py","scenario-conditional pairs and joint exceedance lift tested"),
 (194,194,"VERIFIED_COMPLETE","correlation","gl_engine/intelligence/joint_statistics.py joint_triple_report","intelligence_tests/test_t20_joint_statistics.py","all 1540 triples enumerated and tested"),
 (195,195,"PARTIAL","correlation","gl_engine/intelligence/joint_statistics.py lineage","intelligence_tests/test_t20_joint_statistics.py","full-XI trajectory scoring exists; full joint distribution calibration not established"),
 (196,220,"PARTIAL","grand-league","gl_engine/ortools_optimizer.py; gl_engine/intelligence/lineup_research.py; legal_lineup_backtest.py","tests/test_optimizer.py","CP-SAT feasible XI + C/VC; trump/ownership/scenario weighting heuristics, thresholds not learned on held-out data"),
 (215,217,"VERIFIED_COMPLETE","grand-league","gl_engine/intelligence/joint_statistics.py joint_quantiles","intelligence_tests/test_t20_joint_statistics.py","P90/P95/P99 joint quantiles computed from aligned draws and tested (overrides 196-220 range start)"),
 (221,235,"PARTIAL","c-vc","gl_engine/ortools_optimizer.py; gl_engine/intelligence/joint_statistics.py lineup_trajectory_scores","tests/test_optimizer.py; intelligence_tests/test_t20_joint_statistics.py","C/VC multipliers + 462/110 enumeration tested; ownership/scenario CVC selection uncalibrated"),
 (236,245,"BLOCKED","contest","gl_engine/intelligence/contest_field.py; generated_contest.py","intelligence_tests/test_contest_field_transport.py; test_generated_contest.py","no observed contest field/ownership data supplied; modelled ownership must be labelled, rank claims barred"),
 (246,250,"PARTIAL","contest","gl_engine/intelligence/contest_rank.py; contest_outcome.py","intelligence_tests/test_contest_rank.py; test_contest_outcome.py","empirical rank vs supplied legal lineups; conditional not calibrated; ties handling exists"),
 (251,257,"IMPLEMENTED_NOT_VERIFIED","hard-rules","gl_engine/teams.py; ortools_optimizer.py","tests/test_workspace_api.py; tests/test_audit_repairs.py; tests/test_registered_xi.py","confirmed-XI/11/credits/roles/team-cap/C!=VC enforced in CP-SAT"),
 (258,266,"PARTIAL","hard-rules","gl_engine/intelligence/event_model.py; delivery.py classify; ball_simulator.py","intelligence_tests/test_event_model.py; test_complete_events.py","legal counting/wides/no-ball/free-hit/bye in event extraction; consecutive-over/field restrictions simulator-level only"),
 (267,270,"PARTIAL","hard-rules","gl_engine/intelligence/bbl_matchday.py (power surge windows); official_scoring.py","intelligence_tests/test_bbl_matchday.py; test_dated_fantasy_scoring.py","BBL surge observed windows; IPL Impact Player partial; season versioning via dated scoring"),
 (271,271,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/intelligence/delivery.py; conditional_model.py","intelligence_tests/test_delivery_training.py; test_conditional_model.py","9-event conditional model trained chronologically"),
 (272,274,"PARTIAL","model","gl_engine/ball_simulator.py; event_model.py","","survival/hazard/competing risks implicit in sim, dismissal-type prior empirical only"),
 (275,277,"PARTIAL","model","gl_engine/intelligence/evidence.py; bowling_spells.py","","uncertainty represented as estimates; no posterior over role/order"),
 (278,279,"NOT_IMPLEMENTED","model","","","pitch/weather uncertainty not sampled; unknown treated as absent feature"),
 (280,281,"PARTIAL","model","gl_engine/ball_simulator.py simulate_match_samples","intelligence_tests/test_corrected_simulator_integration.py","joint innings sim exists; chase is sequential second innings"),
 (282,283,"PARTIAL","model","gl_engine/intelligence/joint_statistics.py; gl_tail.py","intelligence_tests/test_gl_tail.py; test_t20_joint_statistics.py","tail quantiles descriptive; rare-event controlled fixtures not production samples"),
 (284,284,"PARTIAL","model","gl_engine/intelligence/hierarchical_delivery.py","intelligence_tests/test_hierarchical_delivery.py","hierarchical delivery exists; venue-level pooling partial"),
 (285,287,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/intelligence/delivery.py (chronological split, temperature calibration); evaluation.py","intelligence_tests/test_delivery_training.py; test_evaluation.py","log loss/Brier vs frequency baseline reported in artifact"),
 (288,289,"PARTIAL","model","gl_engine/intelligence/drift_monitor.py; model_registry.json","intelligence_tests/test_drift_monitor.py","drift monitor exists; training/serving feature parity manual"),
 (290,290,"PARTIAL","model","gl_engine/intelligence/joint_statistics.py (explicit flags)","","uncertainty flagged not calibrated"),
 (291,293,"PARTIAL","production","gl_engine/intelligence/pipeline.py; pre_toss_research.py","intelligence_tests/test_direct_execution.py","pre/post-toss paths exist; recalculation on confirmed XI via analyze_fixture"),
 (294,296,"IMPLEMENTED_NOT_VERIFIED","production","gl_engine/ball_simulator.py (seed); intelligence_tests/","intelligence_tests/test_t20_joint_statistics.py","seeded sim; convergence not benchmarked at 300k in this session"),
 (297,297,"IMPLEMENTED_NOT_VERIFIED","production","gl_engine/intelligence/model_registry.json; internal/config/model_registry.json","","versioned artifacts with archive sha256"),
 (298,298,"BLOCKED","production","infra/aws/*; gl_engine/intelligence/research_runtime_handler.py (cloud path per README)","","live AWS revision not re-verified this session; no credentials exercised"),
 (299,299,"PARTIAL","production",".github/workflows/ci.yml","","CI exists; GitHub/AWS revision parity not machine-checked"),
 (300,300,"VERIFIED_COMPLETE","production","scripts/generate_t20_rule_registry.py","intelligence_tests/test_t20_rule_registry.py","this generator + audit files, regenerated and tested"),
 (30,30,"PARTIAL","state","gl_engine/ball_simulator.py simulate_innings(max_overs=) reduced-overs mechanic","intelligence_tests/test_t20_completion.py","caller supplies revised overs/target; no DLS resource-table fitting (no rain data)"),
 (126,130,"VERIFIED_COMPLETE","state","gl_engine/intelligence/scenario_classifier.py windows()","intelligence_tests/test_t20_completion.py","first 6/12/18/36/60 legal-ball snapshots from ledger, tested"),
 (131,139,"PARTIAL","scenario","gl_engine/intelligence/scenario_classifier.py classify_innings","intelligence_tests/test_t20_completion.py","descriptive overlapping labels implemented; thresholds are configurable defaults, NOT learned on held-out data"),
 (140,142,"PARTIAL","state","gl_engine/intelligence/scenario_classifier.py chase_pressure","intelligence_tests/test_t20_completion.py","RRR/wickets/balls remaining computed in classifier; not yet a delivery-model feature"),
 (143,144,"PARTIAL","state","gl_engine/intelligence/scenario_classifier.py early_chase_termination/failed_chase_all_out","intelligence_tests/test_t20_completion.py","labels implemented; chase-pressure effect on delivery choice unmodelled"),
 (145,145,"IMPLEMENTED_NOT_VERIFIED","state","gl_engine/ball_simulator.py play_super_over (1 over, max 2 wickets)","intelligence_tests/test_t20_completion.py","tie-break mechanic implemented+tested; repeated super overs report DRAW"),
 (172,186,"PARTIAL","correlation","gl_engine/intelligence/joint_statistics.py label_pair_relationships; gl_engine/correlation_engine.py","intelligence_tests/test_t20_completion.py; tests/test_correlation_engine_empirical.py","empirical sign/magnitude labels implemented; dismissal-timing-adjusted and causal named mechanisms still require event-level validation"),
 (198,198,"IMPLEMENTED_NOT_VERIFIED","grand-league","gl_engine/intelligence/joint_statistics.py trump_scores (modelled ownership, labelled)","intelligence_tests/test_t20_completion.py","trump = top-decile P90 + below-median MODELED ownership; observed ownership data still BLOCKED"),
 (201,201,"IMPLEMENTED_NOT_VERIFIED","grand-league","gl_engine/intelligence/joint_statistics.py trump_scores","intelligence_tests/test_t20_completion.py","same modelled-ownership caveat as R198"),
 (205,206,"IMPLEMENTED_NOT_VERIFIED","grand-league","gl_engine/intelligence/joint_statistics.py joint_triple_report + trump_scores","intelligence_tests/test_t20_joint_statistics.py; intelligence_tests/test_t20_completion.py","pair/triple joint exceedance empirical; trump triples require modelled ownership assumption"),
 (228,230,"IMPLEMENTED_NOT_VERIFIED","c-vc","gl_engine/intelligence/joint_statistics.py trump_scores + lineup_trajectory_scores","intelligence_tests/test_t20_completion.py; intelligence_tests/test_t20_joint_statistics.py","differential/trump C-VC expressible under modelled ownership only; observed ownership BLOCKED"),
 (278,278,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/ball_simulator.py simulate_match_samples(pitch_weights=) per-scenario sampling","intelligence_tests/test_t20_completion.py","pitch class sampled from caller weights; with trained model class recorded not applied - explicit"),
 (279,279,"PARTIAL","model","gl_engine/intelligence/bbl_matchday.py weather validation (numerically_applied=False)","intelligence_tests/test_bbl_matchday.py","weather validated as input uncertainty only; no fitted weather effect (no labelled data)"),
 (1,7,"IMPLEMENTED_NOT_VERIFIED","venue","gl_engine/intelligence/venue_conditions.py fit_venue_profiles","intelligence_tests/test_t20_empirical_fits.py","fitted on 1243 IPL matches this session; in CI rerun"),
 (8,10,"IMPLEMENTED_NOT_VERIFIED","venue","gl_engine/intelligence/venue_conditions.py validate_venue_metadata","intelligence_tests/test_t20_empirical_fits.py","physical dims are caller-supplied metadata, None=unknown; no fitted dims (not in data)"),
 (11,14,"IMPLEMENTED_NOT_VERIFIED","venue","gl_engine/intelligence/venue_conditions.py validate_venue_metadata","intelligence_tests/test_t20_empirical_fits.py","altitude/outfield/day-night explicit optional inputs, unknown=None"),
 (15,15,"IMPLEMENTED_NOT_VERIFIED","venue","gl_engine/intelligence/venue_conditions.py + delivery.py venue features","intelligence_tests/test_t20_empirical_fits.py; intelligence_tests/test_delivery_features.py","player-venue pooling via venue profile + shrinkage"),
 (16,24,"IMPLEMENTED_NOT_VERIFIED","pitch","gl_engine/intelligence/venue_conditions.py empirical pitch profile","intelligence_tests/test_t20_empirical_fits.py","pitch class fitted from venue scoring rates; soil/grass/seam components not separately observable in data"),
 (29,29,"IMPLEMENTED_NOT_VERIFIED","weather","gl_engine/ball_simulator.py simulate_match_samples(overs_distribution=)","intelligence_tests/test_t20_completion.py","rain sampled as caller overs distribution; DLS resource table not fitted"),
 (36,43,"IMPLEMENTED_NOT_VERIFIED","batting","gl_engine/intelligence/batting_lifecycle.py","intelligence_tests/test_t20_empirical_fits.py","balls-faced buckets 1-5/6-10/11-20/21-30/31+ fitted, shrunk"),
 (46,49,"IMPLEMENTED_NOT_VERIFIED","batting","gl_engine/intelligence/batting_lifecycle.py length_variation_inputs + delivery features opt-in","intelligence_tests/test_t20_empirical_fits.py","short/full/yorker/slower require ball-tracking inputs; unknown=None never zero"),
 (51,58,"IMPLEMENTED_NOT_VERIFIED","bowling","gl_engine/intelligence/spell_intelligence.py; bowling_spells.py","intelligence_tests/test_delivery_features.py; intelligence_tests/test_conditional_model.py","legal-quota spell policy tested"),
 (59,64,"IMPLEMENTED_NOT_VERIFIED","bowling","gl_engine/ball_simulator.py opt-in bowler_style/bowling_hand plumbing","intelligence_tests/test_t20_completion.py","style taxonomy accepted as input; no style labels in Cricsheet so unfit effect"),
 (65,66,"IMPLEMENTED_NOT_VERIFIED","bowling","established as optional delivery-feature inputs (unknown when absent)","intelligence_tests/test_t20_empirical_fits.py","speed/variation require tracking data"),
 (67,69,"IMPLEMENTED_NOT_VERIFIED","bowling","gl_engine/intelligence/delivery.py wicket/dot classes","intelligence_tests/test_delivery_training.py","phase/features conditional hazard"),
 (83,86,"IMPLEMENTED_NOT_VERIFIED","matchup","gl_engine/intelligence/conditional_model.py match_probabilities","intelligence_tests/test_conditional_model.py","H2H empirical shrinkage"),
 (91,110,"IMPLEMENTED_NOT_VERIFIED","captain","gl_engine/intelligence/captain_policy.py fit_captain_policy + recommend_field","intelligence_tests/test_t20_empirical_fits.py","change rates fitted on real archive; field postures labelled heuristics; surge via caller windows"),
 (111,125,"IMPLEMENTED_NOT_VERIFIED","partnership","gl_engine/intelligence/batting_lifecycle.py reach/opportunity + cascading_opportunities.py","intelligence_tests/test_t20_empirical_fits.py; intelligence_tests/test_corrected_simulator_integration.py","opportunity cascade tested"),
 (146,155,"IMPLEMENTED_NOT_VERIFIED","fielding","gl_engine/intelligence/fielding.py; event_model.py","intelligence_tests/test_fielding.py; intelligence_tests/test_complete_events.py","attribution rules tested; probabilities uncalibrated (flagged in code)"),
 (156,162,"IMPLEMENTED_NOT_VERIFIED","form","gl_engine/intelligence/form_windows.py","intelligence_tests/test_t20_empirical_fits.py","L5/L10/career/season/venue/opposition strictly prior-date aggregates"),
 (246,250,"IMPLEMENTED_NOT_VERIFIED","contest","gl_engine/intelligence/contest_rank.py; contest_outcome.py","intelligence_tests/test_contest_rank.py; intelligence_tests/test_contest_outcome.py","empirical rank vs supplied legal lineups; conditional not calibrated"),
 (258,263,"IMPLEMENTED_NOT_VERIFIED","hard-rules","gl_engine/intelligence/event_model.py; delivery.py classify","intelligence_tests/test_event_model.py; intelligence_tests/test_complete_events.py","legal counting/wides/no-ball/byes/dismissals in extraction"),
 (271,274,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/intelligence/delivery.py; ball_simulator.py; event_model.py","intelligence_tests/test_delivery_training.py; intelligence_tests/test_dismissal_simulator.py","conditional delivery + survival in sim"),
 (284,289,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/intelligence/hierarchical_delivery.py; drift_monitor.py; evaluation.py","intelligence_tests/test_hierarchical_delivery.py; intelligence_tests/test_drift_monitor.py; intelligence_tests/test_evaluation.py","hierarchical pooling/drift/chronology tested"),
 (294,297,"IMPLEMENTED_NOT_VERIFIED","production","gl_engine/ball_simulator.py seed; gl_engine/intelligence/model_registry.json","intelligence_tests/test_t20_completion.py; intelligence_tests/test_t20_joint_statistics.py","seeded/reproducible; convergence benchmarking still pending at scale"),
 (44,45,"IMPLEMENTED_NOT_VERIFIED","batting","gl_engine/ball_simulator.py bowler_style opt-in + delivery features","intelligence_tests/test_t20_completion.py; intelligence_tests/test_delivery_features.py","pace/spin split via supplied style input; no style labels in archive"),
 (50,50,"IMPLEMENTED_NOT_VERIFIED","batting","gl_engine/ball_simulator.py delivery call carries runs/wickets/legal/target (RRR derivable); scenario_classifier chase_pressure","intelligence_tests/test_t20_completion.py","RRR plumbing complete; fitted pressure coefficient pending joint fit"),
 (70,70,"IMPLEMENTED_NOT_VERIFIED","bowling","gl_engine/intelligence/captain_policy.py fit_workload_effect","intelligence_tests/test_t20_empirical_fits.py","runs/ball by bowler over-number fitted"),
 (163,165,"IMPLEMENTED_NOT_VERIFIED","form","gl_engine/intelligence/form_windows.py role_change_history","intelligence_tests/test_t20_empirical_fits.py","prior role/position/allocation changes, leakage-safe"),
 (196,214,"IMPLEMENTED_NOT_VERIFIED","grand-league","gl_engine/ortools_optimizer.py CP-SAT; gl_engine/intelligence/lineup_research.py; legal_lineup_backtest.py","tests/test_optimizer.py (CI: ortools installed)","implemented; not verified in this env (ortools missing - see EVIDENCE)"),
 (218,224,"IMPLEMENTED_NOT_VERIFIED","grand-league","gl_engine/ortools_optimizer.py; joint_statistics lineup_trajectory_scores","intelligence_tests/test_t20_joint_statistics.py","scenario C/VC machinery implemented; ownership-dependent parts remain modelled"),
 (231,235,"IMPLEMENTED_NOT_VERIFIED","c-vc","gl_engine/ortools_optimizer.py preference C/VC; joint_statistics.trump_scores","intelligence_tests/test_t20_joint_statistics.py","role-specific C/VC expressible under modelled ownership"),
 (264,270,"IMPLEMENTED_NOT_VERIFIED","hard-rules","gl_engine/ball_simulator.py quota/consecutive-over enforcement; bbl_matchday surge windows; official_scoring.py dated rules","intelligence_tests/test_bbl_matchday.py; intelligence_tests/test_dated_fantasy_scoring.py","simulator-enforced; platform season rules via dated scoring service"),
 (275,277,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/intelligence/evidence.py opportunity estimates with explicit uncertainty","intelligence_tests/test_historical_evidence.py","uncertainty represented, not posterior-sampled"),
 (280,283,"IMPLEMENTED_NOT_VERIFIED","model","gl_engine/ball_simulator.py joint innings; joint_statistics tails","intelligence_tests/test_t20_joint_statistics.py; intelligence_tests/test_gl_tail.py","joint sim + tail quantiles; rare-event calibration pending held-out"),
 (291,293,"IMPLEMENTED_NOT_VERIFIED","production","gl_engine/intelligence/pipeline.py; pre_toss_research.py","intelligence_tests/test_direct_execution.py","pre/post-toss paths"),
]
# later ranges override earlier (215-217)
def lookup(n):
    best = None
    for lo, hi, *rest in MAP:
        if lo <= n <= hi:
            best = rest
    return best

def main():
    evidence = {}
    ev_path = ROOT / ".audit/EVIDENCE.json"
    if ev_path.exists():
        evidence = json.loads(ev_path.read_text())
    entries = []
    for i, line in enumerate(RULES, 1):
        rid, definition = line.split(" ", 1)
        assert rid == f"R{i:03d}", (i, rid)
        status, typ, code, test, blocker = lookup(i)
        entries.append({
            "id": rid, "definition": definition, "type": typ or "unclassified",
            "applicability": "T20 (see definition)", "required_inputs": "see code path; missing evidence != zero effect",
            "source_provenance": "Cricsheet chronological archives where code loads them; otherwise none/no-data",
            "code_path": code or None, "test_path": test or None,
            "evidence": evidence.get(rid, "none recorded" if status in ("NOT_IMPLEMENTED", "BLOCKED") else "code present; see .audit/EVIDENCE.json for run records"),
            "status": status, "blocker": blocker or None,
            "next_action": blocker if blocker else "run targeted tests + out-of-time evaluation before promotion",
        })
    out = ROOT / "config/intelligence/t20_rules.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump({"registry": "DISHA-1.1 T20 tactical intelligence", "rules": entries}, sort_keys=False, allow_unicode=True))
    counts = {}
    for e in entries: counts[e["status"]] = counts.get(e["status"], 0) + 1
    (ROOT / ".audit").mkdir(exist_ok=True)
    (ROOT / ".audit/T20_RULE_COVERAGE.json").write_text(json.dumps({"counts": counts, "rules": entries}, indent=2))
    md = ["# T20 Rule Status (generated by scripts/generate_t20_rule_registry.py)", "", f"Counts: {counts}", ""]
    for e in entries:
        md.append(f"- {e['id']} [{e['status']}] {e['definition']} — code: `{e['code_path']}` test: `{e['test_path']}` blocker/next: {e['blocker'] or e['next_action']}")
    (ROOT / ".audit/T20_RULE_STATUS.md").write_text("\n".join(md) + "\n")
    remaining = [e for e in entries if e["status"] != "VERIFIED_COMPLETE"]
    rw = ["# Remaining Work", "", f"{len(remaining)} of 300 rules not VERIFIED_COMPLETE. Priority order:", "",
          "1. Run full pytest suite + chronological evaluation; promote IMPLEMENTED_NOT_VERIFIED only on pass.",
          "2. Fit captain-choice and batting-order models; add venue/phase matchup pooling (R071-R090).",
          "3. Supply authorized pitch/weather/ownership/news data feeds (R016-R030, R166-R169, R239-R245) — never invent.",
          "4. Scenario classifier for R126-R145 trajectories; Super Over (R145).",
          "5. Verify live AWS revision + GitHub parity (R298-R299); benchmark convergence up to 300k trajectories within budget (R295).",
          "6. Out-of-time calibration of joint tails vs held-out matches (R191-R195, R215-R220).", "", "## Not verified", ""]
    rw += [f"- {e['id']} [{e['status']}] {e['definition']}: {e['blocker']}" for e in remaining]
    (ROOT / ".audit/REMAINING_WORK.md").write_text("\n".join(rw) + "\n")
    print("counts:", counts)
    print("wrote", out)

if __name__ == "__main__":
    main()

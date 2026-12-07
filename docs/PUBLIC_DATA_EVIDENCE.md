# Public data evidence verification (2026-12-06)

## Sources and scope

- Dream11 current points rules: https://www.dream11.com/cricket/fantasy/points-system
- Published historical scorecard-derived points across 17 competitions: https://www.dream11.com/cricket/fantasy
- IPL 2026 reference: https://www.dream11.com/cricket/fantasy/ipl-2026
- Cricsheet open match data and register: https://cricsheet.org/licensing/ and https://cricsheet.org/register/ (ODC-BY 1.0, attribution Cricsheet / Stephen Rushe).
- Open-source cricdata SDK: https://github.com/arnavbonigala/cricdata (unofficial ESPN data access; software availability does not grant upstream data use rights).
- OpenCricket API: https://opencricketapi.com/pricing (free starter key available; live data not openly licensed; review terms before use).
- Public dataset candidate: https://github.com/2karthikbhat/Dream-11-Dataset (small workbook, no declared repository license; not verified as an authorized, representative historical contest entry/leaderboard dataset). Published contest research https://www.sciencedirect.com/science/article/pii/S0167923624000708 uses anonymized Dream11 2013–2016 data but is not itself an available full raw contest dataset.

## Verified AWS results
- PR #26 merged; CloudFormation model runtime updated successfully.
- AWS /score reproduced public published 296 and 277 point references; not full fantasy scoring certification or actual paid contest reconciliation. Source pages derive their data from Cricsheet, so they are not independent raw match feeds.
- AWS /analyze produced 22-player, 25-scenario research report for the December 5 WBBL final, opt-in population fallback; predictive_validation=false.
- Cricsheet register Lambda returned VALIDATED_OPEN_REGISTER; S3 snapshot register/v1/80af9b659ebed9074f3b323611af31e7114a7bf54c7b72d77d5acbe2cb73f1c7/manifest.json. Actual people 19033, alias rows 7559, venues 597, venue alias rows 299; source files, digests and external ID counts saved. This does not establish independent current XI.
- No frontend or domain dependency for any of the above.

## Remaining release gates
Do not equate a publicly visible scorecard with rights to automate commercial extraction. Do not claim raw contest records from player-point leaderboards or research abstracts. Validate the exact platform rule history, player eligibility, full event reconstruction, actual historical contest entry data, and predictive calibration; approve a live provider for permitted use. Current auth and API infrastructure are operational research components, not fully certified fantasy prediction.

# Dream11 post-toss screenshot → Top-5 template

After toss, send screenshot(s) showing — or fill `intake.json` with — exactly this:

## From the screenshot header
- Match: `Team A vs Team B`, venue/stadium
- Venue Stats screen (optional but valuable): pitch note ("Good for Pacers"),
  1st/2nd innings averages, avg runs → `venue_stats` in intake. Adjustments:
  pacer pitch BOWL +5%, spin pitch BOWL +3%/AR +2%; avg <150 BAT/WK −3%;
  avg ≥175 BAT/WK +3%.
- Toss: winner + decision (`bat` / `bowl`)
- Contest: league type (Grand League / Small / H2H), **spots** (e.g. 700000, 100, 6, 2), entries

## Per player (all 22 Playing-XI, grouped under their team)
| Field | Screenshot source |
|---|---|
| name | player name under team |
| team | team block (AAA / BBB) |
| role | WK / BAT / AR / BOWL tab |
| credits | `Cr` value |
| sel_pct | Selection % / Sel by % |
| c_pct | Captain % (C%) |
| vc_pct | Vice-captain % (VC%) |
| batting_order, expected_overs | optional, if known |

Empty `sel_pct/c_pct/vc_pct` = treated as unavailable, never fabricated.

## Your choices (optional)
- `preferred_captain` / `preferred_vice_captain`: player **name**, or blank = optimizer picks per scenario
- `locked`: names that must be in every team
- `excluded`: names that must not play

## Run
```bash
python scripts/dream11_post_toss.py --template > intake.json   # fill from screenshot
python scripts/dream11_post_toss.py intake.json                # prints Rank 1-5 + writes intake.top5.json
```

## Output (per team, ranked 1→5 by projected points)
XI grouped WK/BAT/AR/BOWL with team, credits, Sel%; total credits (≤100);
C (2×) and VC (1.5×); projected points. Validation enforced: 11/team pool,
11 selected, max 7 per team, C≠VC, Dream11 role bounds.

> Ranking is our model/heuristic order — **not** a guaranteed Dream11 rank.
> If `projected_points` is blank, the script uses a labelled heuristic:
> `18 + 2.6·credits + 0.10·sel% + role bonus`, plus a small toss adjustment
> (batting-first batters +3%, chasing bowlers +2%). Supply real projections
> to override.

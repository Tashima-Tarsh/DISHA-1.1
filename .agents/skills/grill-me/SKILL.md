---
name: grill-me
description: Stress-test pre-lock fantasy team choices, contest sizing, C/VC rules, and player exposure before locking entries. Adapted from Matt Pocock's `grilling` skill (MIT License).
---

# Grill Me (DISHA-1.1 Pre-Lock Edition)

Adapted from [`mattpocock/skills`](https://github.com/mattpocock/skills) `grilling` (`MIT License`, Copyright (c) 2026 Matt Pocock).

Ask short, sharp decision questions in **rounds** before locking any Hero11 team or changing portfolio rules. Do **not** ask the user for facts you can already look up from Cricbuzz, Hero11, or S3 — check facts first, and only put **decisions** to the user.

## Question Format (One Round = All Open Decisions)

```
**Q1 - <Short decision title>**: <Concrete choice, 1-2 lines>
-> Recommended: <clear yes/no default>
```

Word each question so `"yes"` accepts the recommendation. Stop and wait for answers before locking or modifying teams.

## Pre-Lock DISHA-1.1 Checklist (Ask Only What Isn't Already Settled)

1. **Contest & Budget:** Exact contest tier (`<=50k`, `50k-200k`, `>200k`), entry fee, and max teams for this match? *(Flag ~19% rake on top-heavy 200k Megas vs flatter contests.)*
2. **Toss & Dew Fork:** Did toss/pitch report show dew or chase edge, or is this pre-toss prep?
3. **Captain/VC Safety:** Any pure-bowler Captain projected `< 2.8 ov`? Any team holding the `#1 most-cloned C/VC` or double-chalk (`C >= 10%` and `VC > 6%`)?
4. **Exposure & Bust Protection:** Is any volatile player in `> 80%` (`5/5`) of the pack (e.g., `Maxwell 4 pts` bust risk)? Confirm max exposure (`3/5` or `4/5`).
5. **No Over-Filtering:** Are we accidentally adding extra ad-hoc hard rules (`C<=8.5%`, `VC<=6%`, `same_team_cvc=True`, small-sample H2H veto) that kill real Top-10 winners? *(Run `audit_problem_constraints()` if unsure.)*
6. **Final Confirmation:** Never click `SAVE` or enter contests until the user explicitly confirms the final team card (`WK/BAT/AR/BOWL + C/VC`).

The session is done when every open decision is answered — zero silent assumptions.

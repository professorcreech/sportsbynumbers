# Player intelligence, Phase 1: NFL data feasibility and QB pilot findings

## Data that is reachable (nflverse releases, verified downloadable)
| Source | Seasons | Use |
|---|---|---|
| Play-by-play (`pbp`) | 1999-2026 (pulled 2016-2026) | EPA, CPOE, air yards, QB hits, sacks, pass location/length, run gap/location, passer/rusher/receiver IDs (gsis) |
| Weekly player stats | 1999-2026 | Box-score totals, target share, WOPR, kicking, defense counting stats |
| PFR advanced passing | 2018+ (weekly), season file | Drops, bad throws, pressure/hurry/hit/blitz counts (pfr IDs) |
| FTN charting | 2022+ only | Play-action, screens, RPO, out-of-pocket, blitzers/rushers, drops, catchable/contested, throwaways |
| Participation | 2016+ (large) | Who was on the field (needed for OL/DL/LB/DB credit) |
| Players, rosters, depth charts, injuries | 2025 checked | ID crosswalk (gsis/pfr), position, availability |

Not in play-by-play: pressure, formation, personnel, time to throw, route, coverage. Pressure and blitz come from PFR/FTN (2022+ for FTN). NGS file name guessed wrong (404), so tracking-based metrics are unconfirmed.

## What this means by position group
QB, RB, WR, TE, K/P: workable from play-by-play. OL, EDGE, DT, LB, CB, S: need participation plus charting, and the individual signal is much weaker. Do not rate them until QB/WR methods are validated.

## QB stability (2016-2025 regular season, `players/qb_stability.py`)
Split-half (odd/even games) reliability, QB-seasons with 150+ dropbacks, n=400, Spearman-Brown to full season:
| Metric | Reliability |
|---|---|
| EPA per dropback | 0.60 |
| CPOE | 0.55 |
| Sack rate | 0.61 |
| Average air yards | 0.65 |
| INT rate | 0.19 |
| 3rd-down EPA | 0.26 |
| Scramble rate | about 0 |

Year-over-year, shrinking a QB's EPA toward the league mean cuts next-season prediction error from MSE 0.0123 (raw) to 0.0081 (K=600 dropbacks of prior), with no change in correlation (0.42). Prior strength is still improving at K=600, so the shrinkage should be heavy.

## Read-outs for design
- Player ratings must be heavily shrunk, with uncertainty shown. A single season of EPA is only about 60% signal.
- INT rate, third-down splits and scrambles are mostly noise at one-season samples; they should not be shown as separate ratings.
- Stable styles (air yards, sack rate, CPOE) are the useful dimensions.
- EPA per dropback also reflects receivers, line and play calling. A fair QB number needs adjustment for teammates and opponent, which is the next step.
- Integration into the game model must pass the out-of-sample test before any public use.

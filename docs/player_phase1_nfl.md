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

## QB pilot step 2: opponent/team adjustment (`players/qb_adjusted.py`)
Ridge model with a QB effect, offense-team-season effect and opposing-defense-season effect. Fit on seasons up to t, predicted each QB's EPA/dropback in t+1 (QBs with 200+ dropbacks, 150+ prior), 2019-2025, 209 QB-seasons. Mean squared error:
| Predictor | MSE |
|---|---|
| League mean | 0.01082 |
| Shrunk career raw EPA (K=300 / 600) | 0.00850 / 0.00838 |
| Ridge adjusted (lambda 300 / 600 / 1200) | 0.00849 / 0.00838 / 0.00850 |

Any shrunk career rating beats the league mean by about 22%. The opponent/teammate adjustment adds nothing measurable over shrunk raw EPA, so the adjusted version is used for the display only because it is the more defensible definition (not because it predicts better).

## Pilot output (`players/qb_build.py` -> `data/nfl/qb_ratings.json`)
67 active QBs (300+ dropbacks since 2016): adjusted rating in EPA/dropback vs an average QB, an approximate 80% interval, percentile and rank, plus observed raw EPA, CPOE and sack%. Top of the list on face validity: Purdy, Mahomes, L. Jackson, Burrow, Allen. Known limits: career-pooled (no aging or recency weighting yet), the interval is approximate, and rating does not separate the QB from receivers and line beyond the team-season effect.

## QB pilot step 3: recency weighting (`players/qb_recency.py`)
Same walk-forward test, with older plays down-weighted by season half-life (MSE; lower is better):
| Half-life | lambda 150 | 300 | 600 |
|---|---|---|---|
| none | 0.00878 | 0.00849 | 0.00838 |
| 4 seasons | 0.00852 | 0.00825 | 0.00818 |
| 2.5 | 0.00840 | 0.00814 | 0.00810 |
| 1.5 | 0.00825 | **0.00802** | 0.00805 |
Chosen: half-life 1.5 seasons, lambda 300 (about 4% lower error than the unweighted model). The interval now uses effective (weighted) sample size, so it is wider for QBs whose evidence is old.

## QB availability test (`players/qb_availability.py`)
Does a QB's missed games (team games without 5+ dropbacks) predict next season's? 196 starter pairs (300+ dropbacks in both seasons), 2016-2025. Missed games include benching and injury; they cannot be separated here.
- corr(missed this season, missed next) = 0.08; two-season average vs next = 0.03.
- Next-season misses by prior misses: 0 -> 1.5, 1-2 -> 2.0, 3-5 -> 2.7, 6+ -> 1.6 (SE 0.25-0.46): no clean trend.
- Rushes per game vs next misses: corr 0.06.
- Walk-forward MSE: league average 6.43 beats every shrunk-own-history version (6.46-6.80).
Conclusion: past missed games do not forecast future ones in this data. Show observed games missed as history only; no injury-risk badge or modeled availability. Caveat: survivor bias (only QBs who started again), and no injury-type or age data.

## All positions (players/engine.py, skill_test.py, line_test.py, build_groups.py)
Same recipe everywhere: opponent- and team-adjusted ridge effects, older seasons down-weighted (half-life 1.5 seasons), prior strength chosen by walk-forward holdout. Ratings are EPA per 100 plays above an average player at the position; observed numbers are shown separately.

| Group | Method | Holdout evidence | Label |
|---|---|---|---|
| QB | EPA per dropback | 22% lower error than league average; recency +4% | Strongest |
| WR, TE | EPA per target; QB, offense and defense effects | corr 0.37, 13% lower error (2020-2025), lambda 150 | Good |
| RB (with FB) | receiving + rushing effects, touch-weighted | rushing: corr 0.06, no gain at any lambda; receiving carries the rating | Weak |
| OT, IOL | on-field ridge over pass and run plays (participation) | corr ~0.25, 4-5% lower error, lambda 1500 | Moderate |
| EDGE, DT, LB, CB, S | one on-field ridge for all eleven defenders | corr ~0.11-0.13, ~1% lower error, lambda 3000 | Weak |
| K | points over expected from fg_prob, shrunk | no gain at any prior strength (corr 0.0) | No persistent skill found |
| P | EPA per punt, shrunk | corr 0.27, 6% lower error at K=200 | Some evidence |

Limits: participation covers 2016-2025 (2026 not yet published), so line and defense ratings run through 2025. Positions come from the roster file, so some edge rushers are listed as linebackers. Intervals for linemen and defenders are rough and probably too narrow because teammates cannot be fully separated. None of it is used in the game predictions yet; that test comes next, group by group.

## Composite ratings (components -> overall)
Each player's overall rating is the volume-weighted combination of role components, each rated per 100 plays against a position-average player (components are re-centered within the position) and shrunk separately:
- QB: passing (all dropbacks incl. scrambles) + designed runs. Designed runs held out well (`players/rush_test.py`: corr 0.54, 32% lower error at lambda 30, 53 QB-seasons).
- RB/FB: receiving (good evidence) + rushing (weak: corr 0.06, shrunk near zero).
- WR/TE: receiving + rushing on end-arounds and sweeps (no persistent signal: corr -0.1 at every lambda, so it stays near zero).
- Line and defense: one on-field component. K/P: one component.
Also shown: points added to date this season (rate x plays), so volume counts as well as rate. Blocking by backs, tight ends and receivers is not measured; the data does not say who blocked whom. Components feed scouting views later (for example a receiver's rushing against a defense's edge numbers).

## Do player ratings improve game predictions? (`players/impact_test.py`)
Setup: for test seasons 2024 and 2025 (483 games with logged team-model predictions and lineup data), player ratings were fit only on earlier seasons. Features are home-minus-away sums over who actually played (QB; WR/TE/RB receiving; OL; five defensive groups), in points per game, either as a level or as availability change (this game's lineup minus the team's trailing-8-game normal). The target is the team model's miss (actual margin minus its logged prediction); coefficients were fit on one test season and scored on the other (ridge), so there is no in-sample credit. Baseline RMSE is 13.18.

| Feature set | Level | Availability change |
|---|---|---|
| QB | -0.9% | +1.9% |
| Skill (WR/TE/RB) | +1.3% | -0.3% |
| Offensive line | -2.9% | +0.3% |
| Defense (5 groups) | -0.7% | +0.2% |
| All combined | +0.8% | +1.1% |

Every gain is inside the noise (paired-difference standard errors 0.5-3 on a mean squared error near 170, so only gains above about 3% are detectable with 483 games). A fixed half-weight on the summed availability change moved RMSE from 13.088 to 12.972, also not significant; full weight made it worse.
Decision: none of the ratings is added to the game model. The team model already captures most of what lineups carry, and two seasons are too few to detect a small edge. Ratings stay as descriptive scouting information. Revisit when 2026 lineup data and more replay seasons are available. Caveat: lineups are actual snaps (known after the game), so this test is, if anything, optimistic for the player features.

## College football players and the NFL draft board
College ratings (`players/cfb_build.py`, ESPN play-by-play from the sportsdataverse releases, 2016-2026; ids match our rosters, so class, height and weight come from the roster file). Same recipe as the NFL: opponent- and offense-adjusted ridge effects, recency-weighted, shrunk; prior strengths from holdout tests (`players/cfb_test.py`):
- QB passing: correlation 0.30, 11% lower error (lambda 300). QB rushing (scrambles included; the feed does not separate them): 5.6% (lambda 150).
- Receivers: correlation 0.23, 8% lower error. RB rushing carries some signal in college (correlation 0.19, lambda 300).
- Defenders: college play-by-play has no snap data, so ratings are playmaking events only (sacks, hurries, TFL, PBU, INT valued by EPA, per 100 team plays), labeled Weak. No offensive-line or kicker ratings.
Each player shows class (FR/SO/JR/SR). College ratings are less stable than the NFL's because players change teams and roles.

Draft board (`players/draft_board.py`): trained on nine draft classes (2018-2026; each class's final-season ratings from data through that season only). Leave-one-class-out: AUC 0.83 for being drafted; among drafted players, pick-order rank correlation 0.25, typical miss about 64 picks (production plus position, size and school level; no combine data, medicals or team needs). Seniors are on the board by default; juniors show as "not declared" until `data/draft/declared.csv` marks them, which moves them to the confirmed list. Offensive linemen and kickers are not rated and are not on the board.

## Decision: college player ratings and draft board dropped

Public college data has no snap-level or blocking information, so offensive linemen cannot be rated and defenders only through splash plays. The site will not show individual college ratings for a subset of positions, so the college Players tab, the NFL Draft tab and their daily steps were removed. The code remains in `players/` (cfb_build.py, draft_board.py, draft_declared.py) and `data/draft/` should snap-level data ever become available. NFL player ratings are unchanged.

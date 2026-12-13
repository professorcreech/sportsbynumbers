# Draft declarations

`declared.csv` controls who is confirmed on the NFL draft board. Columns: `player_id` (the ESPN id shown in the college player page link, `#player-<id>`), `name`, `status` (`declared` or `returning`).
- Seniors are on the board by default; a senior marked `returning` (for example, using extra eligibility) is removed.
- Juniors show as "not declared" until marked `declared`; `returning` removes them.
`cohorts/c<season>.json` are past classes' final-season ratings (built once with `CUT=<season> python -m players.cfb_build ...`) used to train the board.

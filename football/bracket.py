"""The 12-team College Football Playoff bracket: official field once the committee announces it, a projection before.

Seeds 1-4 get byes. First round: 5v12, 6v11, 7v10, 8v9 at the higher seed. Quarterfinals: 1 v 8/9, 2 v 7/10, 3 v 6/11,
4 v 5/12 at neutral sites. Semifinals: the 1 and 4 sides meet, as do the 2 and 3 sides. Then the title game.

Each simulation draws every team's true strength around its rating (late-season uncertainty, as in playoff.py) and plays
the bracket out. Games already played are fixed at their real result, so odds update round by round.
"""
from __future__ import annotations

import json

import numpy as np
from scipy.stats import norm

from .playoff import STRENGTH_SD

R1 = [(4, 11), (5, 10), (6, 9), (7, 8)]     # seed indexes (0-based): 5v12, 6v11, 7v10, 8v9
QF_BYE = [0, 1, 2, 3]                        # seed 1..4 meets the winner of R1 game 3, 2, 1, 0 (8/9, 7/10, 6/11, 5/12)


def official_field(rankings_path) -> list[str] | None:
    """The committee's 12 seeds (ESPN lists them as 'CFP Seedings') once released, in seed order."""
    try:
        polls = json.loads(rankings_path.read_text())
    except (OSError, ValueError):
        return None
    for k, v in polls.items():
        if "seeding" in str(v.get("name", "")).lower() + str(v.get("headline", "")).lower() or str(k).lower() == "tournament":
            ranks = sorted(v.get("ranks", []), key=lambda r: r["rank"] or 99)
            if len(ranks) == 12:
                return [str(r["team_id"]) for r in ranks]
    return None


def simulate(model: dict, field: list[str], results: dict, n_sims: int = 20000, seed: int = 5) -> dict:
    """results: {frozenset({a, b}): winner_id} for playoff games already played."""
    idx, hfa, sd = model["idx"], model["hfa"], model["sd"]
    net = np.array([model["O"][idx[t]] - model["D"][idx[t]] if t in idx else -15.0 for t in field])
    rng = np.random.default_rng(seed)
    st = net + rng.normal(0, STRENGTH_SD, (n_sims, 12))
    sims = np.arange(n_sims)

    known = [(field.index(x), field.index(y), field.index(w)) for pair, w in results.items() for x, y in [sorted(pair)]
             if x in field and y in field]

    def game(a, b, home_a=False):
        """a, b: arrays of seed indexes (one per simulation). Returns the winners."""
        m = st[sims, a] - st[sims, b] + (hfa if home_a else 0)
        a_wins = rng.random(n_sims) < norm.cdf(m / sd)
        for x, y, w in known:
            mask = ((a == x) & (b == y)) | ((a == y) & (b == x))
            a_wins = np.where(mask, a == w, a_wins)
        return np.where(a_wins, a, b)

    const = lambda k: np.full(n_sims, k)
    r1 = [game(const(hi), const(lo), True) for hi, lo in R1]
    qf = [game(const(QF_BYE[k]), r1[3 - k]) for k in range(4)]
    sf = [game(qf[0], qf[3]), game(qf[1], qf[2])]
    fin = game(sf[0], sf[1])
    reach = np.zeros((12, 4))
    for t in range(4):
        reach[t, 0] = 1.0
    for w in r1:
        for t in range(12):
            reach[t, 0] += (w == t).mean()
    for t in range(12):
        reach[t, 1] = sum((w == t).mean() for w in qf)      # win quarterfinal = reach semis
        reach[t, 2] = sum((w == t).mean() for w in sf)      # reach title game
        reach[t, 3] = (fin == t).mean()                      # champion
    return {t: {"seed": i + 1, "qf": round(float(reach[i, 0]), 4), "sf": round(float(reach[i, 1]), 4),
                "final": round(float(reach[i, 2]), 4), "title": round(float(reach[i, 3]), 4)} for i, t in enumerate(field)}


def projected_field(res) -> list[str]:
    """Before the committee announces: the 12 teams most often in the field, byes first."""
    top = res.sort_values(["playoff", "bye"], ascending=False).head(12)
    return list(top.sort_values(["bye", "playoff"], ascending=False).team_id)

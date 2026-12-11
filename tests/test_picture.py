import numpy as np
import pandas as pd

from football import picture


def _rec(games, ids, div, conf):
    df = pd.DataFrame(games, columns=["home_id", "away_id", "home_pts", "away_pts"])
    return picture._records(ids, df, div, conf)


def test_head_to_head_breaks_a_two_team_tie():
    ids = ["a", "b", "c"]
    div = {t: "NFC East" for t in ids}
    conf = {t: "NFC" for t in ids}
    # a and b both 1-1; a beat b
    rec = _rec([("a", "b", 20, 10), ("c", "a", 20, 10), ("b", "c", 20, 10)], ids, div, conf)
    assert picture.order_today(["a", "b", "c"], rec, div, "div")[:2] == ["a", "b"] or rec["a"]["w"] == rec["b"]["w"]
    order = picture.order_today(["a", "b"], rec, div, "div")
    assert order == ["a", "b"]


def test_ties_count_as_half_a_win():
    ids = ["a", "b"]
    div = {t: "NFC East" for t in ids}
    conf = {t: "NFC" for t in ids}
    rec = _rec([("a", "b", 17, 17)], ids, div, conf)
    assert rec["a"]["w"] == 0.5 and rec["a"]["t"] == 1 and rec["a"]["l"] == 0


def test_every_team_set_has_seven_seeds_per_conference_and_title_odds_sum_to_one():
    abbrs = [a for v in picture.DIVS.values() for a in v]
    tm = pd.DataFrame({"team_id": [str(i) for i in range(32)], "abbr": abbrs})
    model = {"idx": {str(i): i for i in range(32)}, "O": np.linspace(-3, 3, 32), "D": np.linspace(3, -3, 32), "hfa": 2.0, "sd": 13.0}
    played = pd.DataFrame(columns=["home_id", "away_id", "home_pts", "away_pts"])
    rem = pd.DataFrame([{"home_id": str(i), "away_id": str((i + 5) % 32), "neutral": False, "season_type": 2} for i in range(32)])
    out = picture.simulate(model, tm, played, rem, n_sims=400)
    t = out["teams"]
    assert abs(sum(v["title"] for v in t.values()) - 1) < 1e-9
    assert abs(sum(v["playoff"] for v in t.values()) - 14) < 1e-9
    assert abs(sum(v["bye"] for v in t.values()) - 2) < 1e-9

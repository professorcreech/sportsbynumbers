import numpy as np
import pandas as pd

from basketball import picture


def test_nba_seed_and_title_odds_add_up():
    abbrs = [a for v in picture.DIVS.values() for a in v]
    tm = pd.DataFrame({"team_id": [str(i) for i in range(30)], "abbr": abbrs})
    model = {"idx": {str(i): i for i in range(30)}, "O": np.linspace(-4, 4, 30), "D": np.linspace(4, -4, 30), "T": np.zeros(30),
             "mu": 112.0, "tau": 100.0, "hca": 2.2, "sd": 14.0}
    played = pd.DataFrame(columns=["home_id", "away_id", "home_pts", "away_pts"])
    rem = pd.DataFrame([{"home_id": str(i), "away_id": str((i + 7) % 30), "neutral": False} for i in range(30)] * 20)
    out = picture.simulate(model, tm, played, rem, n_sims=500)
    t = out["teams"]
    assert abs(sum(v["title"] for v in t.values()) - 1) < 1e-9
    assert abs(sum(v["playoff"] for v in t.values()) - 16) < 1e-9      # 6 direct + 2 survivors, per conference
    assert abs(sum(v["direct"] for v in t.values()) - 12) < 1e-9
    assert abs(sum(v["playin"] for v in t.values()) - 8) < 1e-9


def test_head_to_head_orders_tied_records():
    rec = {"a": {"w": 10, "l": 5, "cw": 5, "cg": 8, "pd": 0.0, "h2h": {"b": [1, 1]}},
           "b": {"w": 10, "l": 5, "cw": 9, "cg": 10, "pd": 50.0, "h2h": {"a": [0, 0]}}}
    assert picture.order_today(["b", "a"], rec, set()) == ["a", "b"]

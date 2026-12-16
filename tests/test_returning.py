import pandas as pd
from football import returning


def test_nfl_and_empty_unchanged(monkeypatch):
    p = {"1": (1.0, -1.0)}
    monkeypatch.setattr(returning.config, "IS_NFL", True)
    assert returning.apply(p, 2026) == p
    monkeypatch.setattr(returning.config, "IS_NFL", False)
    assert returning.apply({}, 2026) == {}


def test_shift_is_centered_and_ordered(monkeypatch):
    f = pd.DataFrame({"team": [str(i) for i in range(4)], "ret": [0.2, 0.4, 0.6, 0.8], "tin": [0.1, 0.1, 0.3, 0.3]})
    monkeypatch.setattr(returning.config, "IS_NFL", False)
    monkeypatch.setattr(returning, "features", lambda season: f)
    p = {str(i): (0.0, 0.0) for i in range(4)}
    out = returning.apply(p, 2026)
    assert abs(sum(v[0] for v in out.values())) < 1e-9          # average team unchanged
    assert out["3"][0] > out["0"][0]                              # more returning production -> higher belief
    assert all(out[t][1] == 0.0 for t in out)                     # defense untouched

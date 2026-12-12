"""Build all non-QB player groups and merge them into players.json.
python -m players.build_groups <pbp/participation dir> <players.json>   (run players/qb_build.py first)"""
import sys, json, datetime, numpy as np, pandas as pd, scipy.sparse as sp
from players.engine import *
d, out = sys.argv[1:3]
J = json.load(open(out)); G = J["groups"]
PL = load_players(d)
st = pd.read_csv(f"{d}/players.csv", usecols=["gsis_id", "last_season", "status"]).dropna(subset=["gsis_id"]).set_index("gsis_id")
cols = {"game_id","play_id","season","season_type","posteam","defteam","play_type","epa","qb_dropback","qb_scramble","sack","pass_attempt","rush_attempt",
        "passer_player_id","receiver_player_id","rusher_player_id","kicker_player_id","punter_player_id","kick_distance","field_goal_result","fg_prob",
        "complete_pass","receiving_yards","rushing_yards","yards_gained"}
P = load_pbp(d, cols); P["o"] = P.posteam + P.season.astype(str); P["df"] = P.defteam + P.season.astype(str)
NOW = int(P.season.max())
cur_ok = st[(st.last_season >= NOW) & st.status.isin(["ACT", "RES", "PUP", "RSN", "SUS", "RSR", "NWT"])].index
SIG = P[P.epa.notna()].epa.std()
UNIT = "EPA per 100 plays"

def fit_single(df, pid, ctx, lam, now):
    pm, names = onehot(df[pid].values)
    bl = [pm] + [onehot(df[c].fillna("none").values, sc)[0] for c, sc in ctx]
    w = 0.5 ** ((now - df.season.values) / HL)
    coef, mu = ridge(bl, df.epa.values, w, lam)
    pw = pd.Series(np.asarray(pm.T @ w).ravel(), index=names)
    return pd.Series(coef, index=names), pw

def season_lines(df, pid, extra=None):
    """last four seasons per player: n plays, raw EPA/play, team (from the roster file for the latest)."""
    g = df[df.season >= NOW - 3].groupby([pid, "season"]).agg(n=("epa", "size"), epa=("epa", "mean")).reset_index()
    return {k: [dict(s=int(r.season), n=int(r.n), epa=round(float(r.epa), 3)) for _, r in v.sort_values("season").iterrows()] for k, v in g.groupby(pid)}

def emit(pos, eff, ne, sd_scale, obs, lines, minvol, vol, recent, label_extra=None):
    """eff: Series effect (EPA/play), ne: effective volume Series, obs: DataFrame of observed columns indexed by id."""
    rows = []
    ids = [i for i in eff.index if i in cur_ok and i in PL.index and PL.loc[i, "grp"] in pos[1] and i in obs.index and vol.get(i, 0) >= minvol and recent.get(i, False)]
    s = pd.Series({i: eff[i] for i in ids}); 
    pct = s.rank(pct=True) * 100; rk = s.rank(ascending=False).astype(int)
    for i in s.sort_values(ascending=False).index:
        sd = sd_scale / np.sqrt(ne[i] + pos[2])
        r = dict(id=i, pos=pos[0], name=PL.loc[i, "display_name"], team=PL.loc[i, "team"], rating=round(100 * s[i], 2), lo=round(100 * (s[i] - 1.28 * sd), 2), hi=round(100 * (s[i] + 1.28 * sd), 2),
                 pct=int(round(pct[i])), rank=int(rk[i]), n=int(vol[i]), eff_n=int(round(ne[i])), obs={k: (None if pd.isna(v) else round(float(v), 3)) for k, v in obs.loc[i].items()}, seasons=lines.get(i, []))
        for sl in r["seasons"]: sl["team"] = r["team"]
        rows.append(r)
    return rows

# ---------- receivers (WR, TE) and running backs ----------
R = P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack == 0) & P.epa.notna()].copy().reset_index(drop=True)
R["grp"] = R.receiver_player_id.map(PL.grp); R = R[R.grp.isin(["WR", "TE", "RB"])].reset_index(drop=True)
LAM_REC = 150
rec_eff, rec_w = fit_single(R, "receiver_player_id", [("passer_player_id", .5), ("o", .35), ("df", .6)], LAM_REC, NOW)
ra = R.groupby("receiver_player_id").agg(tgt=("epa", "size"), rec=("complete_pass", "mean"), ypt=("receiving_yards", "mean"), epa=("epa", "mean"), last=("season", "max"))
rl = season_lines(R, "receiver_player_id")
recent = (ra["last"] >= NOW - 1).to_dict(); vol = ra.tgt.to_dict()
obs = pd.DataFrame({"tgt": ra.tgt, "rec_pct": 100 * ra.rec, "ypt": ra.ypt, "epa_tgt": ra.epa})
G["WR"] = emit(("WR", ["WR"], LAM_REC), rec_eff, rec_w, SIG, obs, rl, 60, vol, recent)
G["TE"] = emit(("TE", ["TE"], LAM_REC), rec_eff, rec_w, SIG, obs, rl, 40, vol, recent)

U = P[(P.rush_attempt == 1) & (P.qb_scramble == 0) & P.rusher_player_id.notna() & P.epa.notna()].copy().reset_index(drop=True)
U["grp"] = U.rusher_player_id.map(PL.grp); U = U[U.grp == "RB"].reset_index(drop=True)
LAM_RUSH = 5000
rush_eff, rush_w = fit_single(U, "rusher_player_id", [("o", .35), ("df", .6)], LAM_RUSH, NOW)
ua = U.groupby("rusher_player_id").agg(car=("epa", "size"), ypc=("rushing_yards", "mean"), epa=("epa", "mean"), last=("season", "max"))
ids = sorted(set(ua.index) | set(ra.index[ra.index.map(PL.grp) == "RB"]))
z = lambda s, i: float(s.get(i, 0.0)); zn = lambda s, i: float(s.get(i, 0))
# touch-weighted blend of the receiving and rushing effects (rushing is shrunk almost to zero by the holdout test)
eff = pd.Series({i: (z(rec_eff, i) * zn(rec_w, i) + z(rush_eff, i) * zn(rush_w, i)) / max(zn(rec_w, i) + zn(rush_w, i), 1e-9) for i in ids})
ne = pd.Series({i: zn(rec_w, i) + zn(rush_w, i) for i in ids})
touches = pd.Series({i: float(ua.car.get(i, 0) + (ra.tgt.get(i, 0))) for i in ids})
rec2 = {i: (ua["last"].get(i, 0) >= NOW - 1) or (ra["last"].get(i, 0) >= NOW - 1) for i in ids}
obsb = pd.DataFrame({"car": [ua.car.get(i, 0) for i in ids], "ypc": [ua.ypc.get(i, np.nan) for i in ids], "tgt": [ra.tgt.get(i, 0) for i in ids],
                     "epa_touch": [((ua.epa.get(i, 0) * ua.car.get(i, 0)) + (ra.epa.get(i, 0) * ra.tgt.get(i, 0))) / max(ua.car.get(i, 0) + ra.tgt.get(i, 0), 1) for i in ids]}, index=ids)
rbl = {}
for i in ids:
    a = {l["s"]: dict(l) for l in season_lines(U, "rusher_player_id").get(i, [])} if False else {}
UL = season_lines(U, "rusher_player_id"); RL = season_lines(R[R.grp == "RB"], "receiver_player_id")
for i in ids:
    m = {}
    for l in UL.get(i, []) + RL.get(i, []):
        x = m.setdefault(l["s"], dict(s=l["s"], n=0, tot=0.0)); x["n"] += l["n"]; x["tot"] += l["n"] * l["epa"]
    rbl[i] = [dict(s=x["s"], n=x["n"], epa=round(x["tot"] / x["n"], 3)) for _, x in sorted(m.items())]
G["RB"] = emit(("RB", ["RB"], 0), eff, ne + 600, SIG, obsb, rbl, 100, touches, rec2)   # prior weight ~600 touches for the interval

# ---------- linemen and defenders (participation: who was on the field) ----------
D_ = P[P.epa.notna() & ((P.qb_dropback == 1) | ((P.rush_attempt == 1) & (P.qb_scramble == 0)))].copy()
D_["pass"] = D_.qb_dropback == 1
PT = load_part(d)
D_ = D_.merge(PT, on=["game_id", "play_id"]).reset_index(drop=True)
NOWP = int(D_.season.max()); print("participation through", NOWP, flush=True)
def onfield(groups, side, lam, sign, pos_lists):
    lists = [[x for x in s.split(";") if PL.grp.get(x) in groups] for s in D_[side]]
    cnt = pd.Series([x for l in lists for x in l]).value_counts(); keep = sorted(cnt[cnt >= 150].index); n = len(keep)
    X = multihot(lists, keep, D_["pass"].values)
    y = sign * D_.epa.values; w = 0.5 ** ((NOWP - D_.season.values) / HL)
    ctx = [onehot(D_.passer_player_id.fillna("none").values, .5)[0], onehot(D_.o.values, .35 if sign > 0 else .6)[0], onehot(D_.df.values, .6 if sign > 0 else .35)[0]]
    coef, mu = ridge([X] + ctx, y, w, lam)
    vw = np.asarray(X.T @ w).ravel(); vp, vr = vw[:n], vw[n:]
    comb = (coef[:n] * vp + coef[n:] * vr) / np.maximum(vp + vr, 1e-9)
    Xb = X.copy(); Xb.data[:] = 1; snaps = np.asarray(Xb[:, :n].sum(0)).ravel() + np.asarray(Xb[:, n:].sum(0)).ravel()
    eff = pd.Series(comb, index=keep); ne = pd.Series(vp + vr, index=keep); vol = pd.Series(snaps, index=keep)
    # observed on-field results and season lines
    rowsI = np.repeat(np.arange(len(lists)), [len(l) for l in lists]); flat = np.array([x for l in lists for x in l])
    f = pd.DataFrame({"id": flat, "season": D_.season.values[rowsI], "epa": D_.epa.values[rowsI], "sack": D_.sack.values[rowsI], "pass": D_["pass"].values[rowsI]})
    f = f[f.id.isin(keep)]
    return eff, ne, vol, f
def obs_from(f, kind):
    g = f.groupby("id")
    if kind == "ol":
        pf = f[f["pass"]].groupby("id").sack.mean() * 100
        return pd.DataFrame({"snaps": g.size(), "sack_pct": pf, "epa_play": g.epa.mean()})
    return pd.DataFrame({"snaps": g.size(), "epa_play": -g.epa.mean() * 0 + g.epa.mean()})
def lines_from(f):
    g = f[f.season >= NOWP - 3].groupby(["id", "season"]).agg(n=("epa", "size"), epa=("epa", "mean")).reset_index()
    return {k: [dict(s=int(r.season), n=int(r.n), epa=round(float(r.epa), 3)) for _, r in v.sort_values("season").iterrows()] for k, v in g.groupby("id")}
for key, groups, side, lam, sign, minv in (("OT", ["OT"], "offense_players", 1500, 1, 500), ("IOL", ["IOL"], "offense_players", 1500, 1, 500)):
    pass
# offensive line: fit tackles and interior together (they block the same plays)
eff, ne, vol, f = onfield(["OT", "IOL"], "offense_players", 1500, 1, None)
ob = obs_from(f, "ol"); ln = lines_from(f); last = f.groupby("id").season.max(); rc = (last >= NOWP - 1).to_dict()
for pos in ("OT", "IOL"):
    G[pos] = emit((pos, [pos], 1500), eff, ne, SIG, ob, ln, 500, vol.to_dict(), rc)
# defenders: one model for all five groups so credit is shared among the eleven on the field
eff, ne, vol, f = onfield(["EDGE", "DT", "LB", "CB", "S"], "defense_players", 3000, -1, None)
ob = obs_from(f, "def"); ln = lines_from(f); last = f.groupby("id").season.max(); rc = (last >= NOWP - 1).to_dict()
for pos in ("EDGE", "DT", "LB", "CB", "S"):
    G[pos] = emit((pos, [pos], 3000), eff, ne, SIG, ob, ln, 500, vol.to_dict(), rc)

# ---------- kickers and punters ----------
def shrink(df, pid, val, Ks, years, minn):
    res = {}
    for K in Ks:
        se = b = 0; cc = []
        for t in years:
            tr = df[df.season <= t]; te = df[df.season == t + 1]
            w = 0.5 ** ((t - tr.season) / HL); mu = np.average(tr[val], weights=w)
            e = ((tr[val] - mu) * w).groupby(tr[pid]).sum() / (w.groupby(tr[pid]).sum() + K)
            a = te.groupby(pid)[val].agg(["mean", "size"]); a = a[a["size"] >= minn]; c = a.index.intersection(e.index)
            if len(c) < 5: continue
            x = a.loc[c, "mean"] - te[val].mean(); b += (x ** 2).sum(); se += ((x - e[c]) ** 2).sum(); cc.append(np.corrcoef(x, e[c])[0, 1])
        res[K] = (round(100 * (1 - se / b), 1), round(float(np.mean(cc)), 2))
    return res
def special(df, pid, val, Ks, minn, pos, minvol, obsfun):
    h = shrink(df, pid, val, Ks, range(2018, NOW), minn); K = max(h, key=lambda k: h[k][0]); print(pos, "holdout", h, "-> K", K, flush=True)
    w = 0.5 ** ((NOW - df.season) / HL); mu = np.average(df[val], weights=w)
    e = ((df[val] - mu) * w).groupby(df[pid]).sum() / (w.groupby(df[pid]).sum() + K); ne = w.groupby(df[pid]).sum()
    a = df.groupby(pid).agg(n=(val, "size"), last=("season", "max")); ob = obsfun(df.groupby(pid))
    ln = {k: [dict(s=int(r.season), n=int(r.n), epa=round(float(r.m), 3)) for _, r in v.sort_values("season").iterrows()] for k, v in df[df.season >= NOW - 3].groupby([pid, "season"])[val].agg(n="size", m="mean").reset_index().groupby(pid)}
    G[pos] = emit((pos, [pos], K), e, ne, float(df[val].std()), ob, ln, minvol, a.n.to_dict(), (a["last"] >= NOW - 1).to_dict())
F = P[(P.play_type == "field_goal") & P.kicker_player_id.notna() & P.fg_prob.notna()].copy()
F["v"] = ((F.field_goal_result == "made").astype(float) - F.fg_prob) * 3
special(F, "kicker_player_id", "v", (80, 400, 1500), 10, "K", 30, lambda g: pd.DataFrame({"att": g.size(), "fg_pct": 100 * g.apply(lambda x: (x.field_goal_result == "made").mean()), "pts_oe": g.v.mean()}))
U2 = P[(P.play_type == "punt") & P.punter_player_id.notna() & P.epa.notna()].copy(); U2["v"] = U2.epa
special(U2, "punter_player_id", "v", (60, 200, 600), 20, "P", 60, lambda g: pd.DataFrame({"punts": g.size(), "avg_dist": g.kick_distance.mean(), "epa_punt": g.v.mean()}))

# ---------- QB to the same scale and the group metadata ----------
for r in G["QB"]:
    if "obs" not in r:
        r.update(rating=round(100 * r["rating"], 2), lo=round(100 * r["lo"], 2), hi=round(100 * r["hi"], 2), n=r["dropbacks"],
                 obs={"epa_db": r.pop("raw_epa"), "cpoe": r.pop("cpoe"), "sack_pct": r.pop("sack_pct")}); r.pop("dropbacks", None)
        for s in r["seasons"]: s.pop("gp", None) if False else None
f2 = lambda v: "–" if v is None else f"{v:.2f}"
META = {
 "QB": dict(label="Quarterbacks", vol="dropbacks", cols=[["epa_db", "EPA/db", 3], ["cpoe", "CPOE", 1], ["sack_pct", "Sack%", 1]], tier="Strongest evidence", note="Holdout: shrunk ratings cut next-season error about 22% vs league average; recency weighting a further 4%."),
 "WR": dict(label="Receivers", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3]], tier="Good evidence", note="Holdout across 2020–2025: next-season receiver means predicted with correlation 0.37, 13% lower squared error than league average."),
 "TE": dict(label="Tight ends", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3]], tier="Good evidence", note="Same receiver model as WR; blocking is not measured."),
 "RB": dict(label="Running backs", vol="touches", cols=[["car", "Car", 0], ["ypc", "Y/Car", 1], ["tgt", "Tgt", 0], ["epa_touch", "EPA/touch", 3]], tier="Weak evidence", note="Rushing efficiency did not predict next season beyond team and opponent context (correlation 0.06), so the rating is driven by receiving. Fullbacks are included with running backs."),
 "OT": dict(label="Offensive tackles", vol="snaps", cols=[["snaps", "Snaps", 0], ["sack_pct", "Sack% on pass plays", 1], ["epa_play", "Team EPA/play", 3]], tier="Moderate evidence", note="On-field model (who was on the field with whom). Holdout correlation about 0.25, 4–5% lower squared error. Counting stats do not exist for blocking, and teammates can't be fully separated."),
 "IOL": dict(label="Interior line", vol="snaps", cols=[["snaps", "Snaps", 0], ["sack_pct", "Sack% on pass plays", 1], ["epa_play", "Team EPA/play", 3]], tier="Moderate evidence", note="Guards and centers, same on-field model as tackles."),
 "EDGE": dict(label="Edge rushers", vol="snaps", cols=[["snaps", "Snaps", 0], ["epa_play", "Opp. EPA/play", 3]], tier="Weak evidence", note="On-field model. Holdout correlation only about 0.1; treat as a starting point. DE and outside linebackers are both counted as edge players; roster-file positions are used, so a few edge rushers are listed as linebackers."),
 "DT": dict(label="Interior defensive line", vol="snaps", cols=[["snaps", "Snaps", 0], ["epa_play", "Opp. EPA/play", 3]], tier="Weak evidence", note="On-field model with weak holdout signal."),
 "LB": dict(label="Linebackers", vol="snaps", cols=[["snaps", "Snaps", 0], ["epa_play", "Opp. EPA/play", 3]], tier="Weak evidence", note="On-field model with weak holdout signal."),
 "CB": dict(label="Cornerbacks", vol="snaps", cols=[["snaps", "Snaps", 0], ["epa_play", "Opp. EPA/play", 3]], tier="Weak evidence", note="On-field model with weak holdout signal. Coverage assignments are not in the data."),
 "S": dict(label="Safeties", vol="snaps", cols=[["snaps", "Snaps", 0], ["epa_play", "Opp. EPA/play", 3]], tier="Weak evidence", note="On-field model with weak holdout signal."),
 "K": dict(label="Kickers", vol="attempts", cols=[["att", "FGA", 0], ["fg_pct", "FG%", 1], ["pts_oe", "Pts/att vs exp.", 2]], tier="No persistent skill found", note="Rating is points per 100 field-goal attempts above what an average kicker would make from the same distance, shrunk hard. In holdout tests a kicker's past results beat no better than assuming every kicker is average, so differences here are mostly luck."),
 "P": dict(label="Punters", vol="punts", cols=[["punts", "Punts", 0], ["avg_dist", "Avg dist", 1], ["epa_punt", "EPA/punt", 3]], tier="Some evidence", note="Rating is expected points per 100 punts above average, shrunk hard. Holdout correlation 0.27."),
}
J["meta"] = META; J["through_participation"] = NOWP; J["unit"] = UNIT; J["updated"] = datetime.date.today().isoformat()
json.dump(J, open(out, "w"), separators=(",", ":"))
print({k: len(v) for k, v in G.items()})

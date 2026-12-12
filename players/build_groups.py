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


def center_eff(eff, ne, ids):
    """Re-center a component so an average player at the position (volume-weighted, current players) sits at zero."""
    w = ne.reindex(ids).fillna(0); e = eff.reindex(ids).fillna(0)
    m = float((e * w).sum() / max(w.sum(), 1e-9)); return eff - m

def emit2(pos, comps, obs, lines, minvol, vol, recent, extra_ids=None, center=()):
    """comps: {key: dict(label, eff, ne, lam, tier, n, nnow, sd0)}; builds the composite rating and the component breakdown.
    Composite = volume-weighted average of the components (per 100 plays of all roles); pts = season-to-date points added above a position-average player."""
    ids = [i for i in (obs.index if extra_ids is None else extra_ids) if i in cur_ok and i in PL.index and PL.loc[i, "grp"] == pos and i in obs.index and vol.get(i, 0) >= minvol and recent.get(i, False)]
    C = {}
    for k, c in comps.items():
        e = center_eff(c["eff"], c["ne"], ids) if k in center else c["eff"]
        C[k] = dict(c, e=e)
    comp_rows = {}
    for i in ids:
        parts = []; tot = 0.0; ptsv = 0.0; has_now = False
        for k, c in C.items():
            ne = float(c["ne"].get(i, 0.0)); e = float(c["e"].get(i, 0.0)) if ne > 0 else 0.0
            nn = float(c["nnow"].get(i, 0.0)); sd = c["sd0"] / np.sqrt(ne + c["lam"])
            parts.append(dict(k=k, label=c["label"], tier=c["tier"], e=e, ne=ne, sd=sd, n=int(c["n"].get(i, 0)), nn=int(nn)))
            ptsv += e * nn
        tw = sum(p["ne"] for p in parts)
        comp = sum(p["e"] * p["ne"] for p in parts) / tw if tw > 0 else 0.0
        sdc = float(np.sqrt(sum((p["ne"] / tw) ** 2 * p["sd"] ** 2 for p in parts))) if tw > 0 else 0.0
        comp_rows[i] = (comp, sdc, parts, ptsv, tw)
    s = pd.Series({i: v[0] for i, v in comp_rows.items()})
    pct = s.rank(pct=True) * 100; rk = s.rank(ascending=False).astype(int); rows = []
    for i in s.sort_values(ascending=False).index:
        comp, sdc, parts, ptsv, tw = comp_rows[i]
        cr = [dict(k=p["k"], label=p["label"], tier=p["tier"], rating=round(100 * p["e"], 2), lo=round(100 * (p["e"] - 1.28 * p["sd"]), 2), hi=round(100 * (p["e"] + 1.28 * p["sd"]), 2),
                   n=p["n"], n_now=p["nn"], pts=round(p["e"] * p["nn"], 1)) for p in parts]
        r = dict(id=i, pos=pos, name=PL.loc[i, "display_name"], team=PL.loc[i, "team"], rating=round(100 * comp, 2), lo=round(100 * (comp - 1.28 * sdc), 2), hi=round(100 * (comp + 1.28 * sdc), 2),
                 pct=int(round(pct[i])), rank=int(rk[i]), n=int(vol[i]), eff_n=int(round(tw)), pts=round(ptsv, 1), comps=cr,
                 obs={k: (None if pd.isna(v) else round(float(v), 3)) for k, v in obs.loc[i].items()}, seasons=lines.get(i, []))
        for sl in r["seasons"]: sl["team"] = r["team"]
        rows.append(r)
    return rows

def cdict(label, eff, ne, lam, tier, n, nnow, sd0=None):
    return dict(label=label, eff=eff, ne=ne, lam=lam, tier=tier, n=n, nnow=nnow, sd0=SIG if sd0 is None else sd0)

# ---------- receivers (WR, TE) and running backs ----------
R = P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack == 0) & P.epa.notna()].copy().reset_index(drop=True)
R["grp"] = R.receiver_player_id.map(PL.grp); R = R[R.grp.isin(["WR", "TE", "RB"])].reset_index(drop=True)
LAM_REC = 150
rec_eff, rec_w = fit_single(R, "receiver_player_id", [("passer_player_id", .5), ("o", .35), ("df", .6)], LAM_REC, NOW)
ra = R.groupby("receiver_player_id").agg(tgt=("epa", "size"), rec=("complete_pass", "mean"), ypt=("receiving_yards", "mean"), epa=("epa", "mean"), last=("season", "max"))
rl = season_lines(R, "receiver_player_id")
recent = (ra["last"] >= NOW - 1).to_dict(); vol = ra.tgt.to_dict()
obs = pd.DataFrame({"tgt": ra.tgt, "rec_pct": 100 * ra.rec, "ypt": ra.ypt, "epa_tgt": ra.epa})

def now_counts(df, pid): return df[df.season == NOW].groupby(pid).size()
TIER_REC = "Good evidence"; TIER_QBR = "Good evidence"; TIER_RBR = "Weak evidence"; TIER_WRR = "No persistent signal"
# rushers by position group: RBs, QBs (designed runs), and WR/TE (end-arounds, jet sweeps)
Uall = P[(P.rush_attempt == 1) & (P.qb_scramble == 0) & P.rusher_player_id.notna() & P.epa.notna()].copy().reset_index(drop=True)
Uall["grp"] = Uall.rusher_player_id.map(PL.grp)
def rush_comp(groups, lam, label, tier):
    df = Uall[Uall.grp.isin(groups)].reset_index(drop=True)
    e, w = fit_single(df, "rusher_player_id", [("o", .35), ("df", .6)], lam, NOW)
    g = df.groupby("rusher_player_id").agg(car=("epa", "size"), ypc=("rushing_yards", "mean"), epa=("epa", "mean"), last=("season", "max"))
    return cdict(label, e, w, lam, tier, g.car, now_counts(df, "rusher_player_id")), g, df
rec_n_now = now_counts(R, "receiver_player_id")
REC = cdict("Receiving", rec_eff, rec_w, LAM_REC, TIER_REC, ra.tgt, rec_n_now)
wrr, wrg, wrdf = rush_comp(["WR", "TE"], 5000, "Rushing (end-arounds, sweeps)", TIER_WRR)
obs_wt = obs.assign(car=wrg.car.reindex(obs.index).fillna(0))
UW = season_lines(wrdf, "rusher_player_id")
rl2 = {i: rl.get(i, []) for i in set(rl)}
G["WR"] = emit2("WR", {"rec": REC, "rush": wrr}, obs_wt, rl2, 60, vol, recent, center=("rec", "rush"))
G["TE"] = emit2("TE", {"rec": REC, "rush": wrr}, obs_wt, rl2, 40, vol, recent, center=("rec", "rush"))

rbr, ua, U = rush_comp(["RB"], 5000, "Rushing", TIER_RBR)
ids = sorted(set(ua.index) | set(ra.index[ra.index.map(PL.grp) == "RB"]))
touches = pd.Series({i: float(ua.car.get(i, 0) + ra.tgt.get(i, 0)) for i in ids})
rec2 = {i: (ua["last"].get(i, 0) >= NOW - 1) or (ra["last"].get(i, 0) >= NOW - 1) for i in ids}
obsb = pd.DataFrame({"car": [ua.car.get(i, 0) for i in ids], "ypc": [ua.ypc.get(i, np.nan) for i in ids], "tgt": [ra.tgt.get(i, 0) for i in ids],
                     "epa_touch": [((ua.epa.get(i, 0) * ua.car.get(i, 0)) + (ra.epa.get(i, 0) * ra.tgt.get(i, 0))) / max(ua.car.get(i, 0) + ra.tgt.get(i, 0), 1) for i in ids]}, index=ids)
UL = season_lines(U, "rusher_player_id"); RL = season_lines(R[R.grp == "RB"], "receiver_player_id"); rbl = {}
for i in ids:
    m = {}
    for l in UL.get(i, []) + RL.get(i, []):
        x = m.setdefault(l["s"], dict(s=l["s"], n=0, tot=0.0)); x["n"] += l["n"]; x["tot"] += l["n"] * l["epa"]
    rbl[i] = [dict(s=x["s"], n=x["n"], epa=round(x["tot"] / x["n"], 3)) for _, x in sorted(m.items())]
G["RB"] = emit2("RB", {"rec": dict(REC, label="Receiving"), "rush": rbr}, obsb, rbl, 100, touches, rec2, center=("rec", "rush"))

# quarterbacks: passing (from qb_build) + designed rushing, same position-average zero point
QBR = G["QB"]
if QBR and "comps" in QBR[0]: raise SystemExit("players.json already has composite quarterbacks; run players/qb_build.py first")
qpass_eff = pd.Series({r["id"]: r["rating"] for r in QBR}); qpass_ne = pd.Series({r["id"]: float(r["eff_n"]) for r in QBR}); qpass_n = pd.Series({r["id"]: r["dropbacks"] for r in QBR})
qpass_now = pd.Series({r["id"]: next((x["n"] for x in r["seasons"] if x["s"] == NOW), 0) for r in QBR})
qrush, qg, qdf = rush_comp(["QB"], 30, "Rushing (designed runs)", TIER_QBR)
obs_q = pd.DataFrame({r["id"]: {"epa_db": r["raw_epa"], "cpoe": r["cpoe"], "sack_pct": r["sack_pct"]} for r in QBR}).T
obs_q["car"] = qg.car.reindex(obs_q.index).fillna(0); obs_q["rush_epa"] = qg.epa.reindex(obs_q.index)
qlines = {r["id"]: r["seasons"] for r in QBR}
G["QB"] = emit2("QB", {"pass": cdict("Passing (dropbacks incl. scrambles)", qpass_eff, qpass_ne, 300, "Strongest evidence", qpass_n, qpass_now), "rush": qrush}, obs_q, qlines, 0,
                qpass_n, {i: True for i in qpass_n.index}, center=("rush",))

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
nn = f[f.season == NOWP].groupby("id").size()
for pos in ("OT", "IOL"):
    G[pos] = emit2(pos, {"on": cdict("On-field impact (pass and run blocking)", eff, ne, 1500, "Moderate evidence", vol, nn)}, ob, ln, 500, vol.to_dict(), rc)
# defenders: one model for all five groups so credit is shared among the eleven on the field
eff, ne, vol, f = onfield(["EDGE", "DT", "LB", "CB", "S"], "defense_players", 3000, -1, None)
ob = obs_from(f, "def"); ln = lines_from(f); last = f.groupby("id").season.max(); rc = (last >= NOWP - 1).to_dict()
nn = f[f.season == NOWP].groupby("id").size()
for pos in ("EDGE", "DT", "LB", "CB", "S"):
    G[pos] = emit2(pos, {"on": cdict("On-field impact (pass and run defense)", eff, ne, 3000, "Weak evidence", vol, nn)}, ob, ln, 500, vol.to_dict(), rc)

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
    nn = df[df.season == NOW].groupby(pid).size()
    G[pos] = emit2(pos, {"kick": cdict("Kicking" if pos == "K" else "Punting", e, ne, K, "", a.n, nn, sd0=float(df[val].std()))}, ob, ln, minvol, a.n.to_dict(), (a["last"] >= NOW - 1).to_dict())
F = P[(P.play_type == "field_goal") & P.kicker_player_id.notna() & P.fg_prob.notna()].copy()
F["v"] = ((F.field_goal_result == "made").astype(float) - F.fg_prob) * 3
special(F, "kicker_player_id", "v", (80, 400, 1500), 10, "K", 30, lambda g: pd.DataFrame({"att": g.size(), "fg_pct": 100 * g.apply(lambda x: (x.field_goal_result == "made").mean()), "pts_oe": g.v.mean()}))
U2 = P[(P.play_type == "punt") & P.punter_player_id.notna() & P.epa.notna()].copy(); U2["v"] = U2.epa
special(U2, "punter_player_id", "v", (60, 200, 600), 20, "P", 60, lambda g: pd.DataFrame({"punts": g.size(), "avg_dist": g.kick_distance.mean(), "epa_punt": g.v.mean()}))

# ---------- group metadata ----------
f2 = lambda v: "–" if v is None else f"{v:.2f}"
META = {
 "QB": dict(label="Quarterbacks", vol="dropbacks", cols=[["epa_db", "EPA/db", 3], ["cpoe", "CPOE", 1], ["sack_pct", "Sack%", 1], ["car", "Designed runs", 0], ["rush_epa", "Rush EPA/car", 3]], tier="Strongest evidence", note="Overall rating = passing (all dropbacks, including scrambles) plus designed runs. Passing: shrunk ratings cut next-season error about 22%, recency weighting a further 4%. Designed runs carried real signal too (correlation 0.54 across 53 quarterback seasons)."),
 "WR": dict(label="Receivers", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3], ["car", "Car", 0]], tier="Good evidence", note="Holdout across 2020–2025: next-season receiver means predicted with correlation 0.37, 13% lower squared error than league average."),
 "TE": dict(label="Tight ends", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3], ["car", "Car", 0]], tier="Good evidence", note="Same receiver model as WR; blocking is not measured."),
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

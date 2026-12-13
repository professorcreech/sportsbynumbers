"""College football player ratings from ESPN play-by-play (sportsdataverse espn_cfb_pbp releases).
python -m players.cfb_build <dir with espn_<year>.parquet> <repo data dir> <out json>"""
import sys, glob, json, datetime, numpy as np, pandas as pd
from players.engine import ridge, onehot, HL
d, repo, out = sys.argv[1:4]
COLS = ["game_id","season","season_type","pos_team_id","def_pos_team_id","EPA","rush","pass","sack","completion","scrimmage_play","passer_player_id","rusher_player_id","receiver_player_id",
        "passer_player_position","rusher_player_position","receiver_player_position","yds_rushed","yds_receiving","sack_player_id","sack_player_id2","qb_hurry_player_id","qb_hurry_player_id2",
        "interception_player_id","pass_breakup_player_id","tackle_for_loss_1_player_id","tackle_for_loss_2_player_id","sack_player_position","interception_player_position",
        "pass_breakup_player_position","qb_hurry_player_position","tackle_for_loss_1_player_position","punt","punter_player_id","passer_player_name","rusher_player_name","receiver_player_name","sack_player_name","qb_hurry_player_name","tackle_for_loss_1_player_name","interception_player_name","pass_breakup_player_name","punter_player_name","fg_kicker_player_id","fg_made","fg_make_prob","fg_kicker_player_position","yds_fg","fg_kicker_player_name"]
fr = []
for f in sorted(glob.glob(f"{d}/espn_20*.parquet")):
    x = pd.read_parquet(f); x = x[[c for c in COLS if c in x.columns]]; fr.append(x[x.season_type == "regular"])
import os
CUT = int(os.environ["CUT"]) if os.environ.get("CUT") else None
P = pd.concat(fr, ignore_index=True); P = P[P.EPA.notna() & P.pos_team_id.notna()].reset_index(drop=True); NOW = int(P.season.max())
for c in ("pos_team_id", "def_pos_team_id"): P[c] = P[c].astype(int).astype(str)
P["o"] = P.pos_team_id + "_" + P.season.astype(str); P["df"] = P.def_pos_team_id + "_" + P.season.astype(str)
for c in P.columns:
    if c.endswith("_player_id") or c.endswith("_player_id2"): P[c] = pd.to_numeric(P[c], errors="coerce").astype("Int64").astype("string")
IDC = ["fg_kicker_player_id", "passer_player_id", "rusher_player_id", "receiver_player_id", "sack_player_id", "qb_hurry_player_id", "tackle_for_loss_1_player_id", "interception_player_id", "pass_breakup_player_id", "punter_player_id"]
POSC = {"fg_kicker_player_id": "fg_kicker_player_position", "passer_player_id": "passer_player_position", "rusher_player_id": "rusher_player_position", "receiver_player_id": "receiver_player_position", "sack_player_id": "sack_player_position",
        "qb_hurry_player_id": "qb_hurry_player_position", "tackle_for_loss_1_player_id": "tackle_for_loss_1_player_position", "interception_player_id": "interception_player_position", "pass_breakup_player_id": "pass_breakup_player_position"}
NAMEC = {"fg_kicker_player_id": "fg_kicker_player_name", "passer_player_id": "passer_player_name", "rusher_player_id": "rusher_player_name", "receiver_player_id": "receiver_player_name", "sack_player_id": "sack_player_name", "qb_hurry_player_id": "qb_hurry_player_name",
         "tackle_for_loss_1_player_id": "tackle_for_loss_1_player_name", "interception_player_id": "interception_player_name", "pass_breakup_player_id": "pass_breakup_player_name", "punter_player_id": "punter_player_name"}
pr = []
for ic in IDC:
    cols_ = [ic, "season", "pos_team_id", "def_pos_team_id"] + [c for c in (POSC.get(ic), NAMEC.get(ic)) if c and c in P.columns]
    x = P[P[ic].notna()][cols_].copy(); x["pid"] = pd.to_numeric(x[ic], errors="coerce").astype("Int64").astype("string")
    x["pos"] = x[POSC[ic]] if ic in POSC else "P"; x["nm"] = x[NAMEC[ic]] if NAMEC.get(ic) in x.columns else None
    x["tm"] = x.pos_team_id if ic in ("passer_player_id", "rusher_player_id", "receiver_player_id", "punter_player_id", "fg_kicker_player_id") else x.def_pos_team_id
    pr.append(x[["pid", "season", "pos", "nm", "tm"]])
PR = pd.concat(pr, ignore_index=True).dropna(subset=["pid"]); LASTALL = PR.groupby("pid").season.max()
if CUT: P = P[P.season <= CUT].reset_index(drop=True); PR = PR[PR.season <= CUT]; NOW = CUT
NOWR = max(int(p.name) for p in __import__("pathlib").Path(repo).iterdir() if p.name.isdigit() and (p / "roster.csv").exists())
roster = pd.read_csv(f"{repo}/{NOWR}/roster.csv", dtype={"player_id": str, "team_id": str}).dropna(subset=["player_id"]); roster["player_id"] = roster.player_id.astype(str)
teams = pd.read_csv(f"{repo}/{NOWR}/teams.csv", dtype={"team_id": str}).set_index("team_id")
RS = roster.drop_duplicates("player_id").set_index("player_id")
GRP0 = {"QB": "QB", "RB": "RB", "FB": "RB", "HB": "RB", "WR": "WR", "TE": "TE", "DL": "DL", "DE": "DL", "DT": "DL", "NT": "DL", "EDGE": "DL", "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB", "DB": "DB", "CB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "P": "P", "PK": "K"}
if CUT:   # a past cohort: players whose final college season was CUT, described from the play-by-play itself
    fin = PR[PR.pid.isin(LASTALL[LASTALL == CUT].index) & (PR.season == CUT)]
    RS = pd.DataFrame({"name": PR.dropna(subset=["nm"]).groupby("pid").nm.last(), "pos": PR.dropna(subset=["pos"]).groupby("pid").pos.agg(lambda s: s.mode().iloc[0]),
                       "team_id": fin.groupby("pid").tm.agg(lambda s: str(int(float(s.mode().iloc[0])))), "class": None, "height": np.nan, "weight": np.nan})
    RS = RS[RS.index.isin(fin.pid)].dropna(subset=["name"])
else:     # roster positions can be missing or coarse: fill from the play-by-play
    pp = PR.dropna(subset=["pos"]).groupby("pid").pos.agg(lambda s: s.mode().iloc[0]); RS["pos"] = RS.pos.where(RS.pos.notna(), RS.index.map(pp))
print("plays", len(P), "through", NOW, "roster", len(RS), flush=True)
GRP = {"QB": "QB", "RB": "RB", "FB": "RB", "HB": "RB", "WR": "WR", "TE": "TE", "DL": "DL", "DE": "DL", "DT": "DL", "NT": "DL", "EDGE": "DL", "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB",
       "DB": "DB", "CB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "P": "P", "PK": "K"}
rg = RS.pos.map(GRP)
SIG = P.EPA.std()
def now_n(s): return s[s == NOW]

def fit(df, pid, ctx, lam):
    pm, names = onehot(df[pid].astype(str).values)
    bl = [pm] + [onehot(df[c].values, sc)[0] for c, sc in ctx]
    w = 0.5 ** ((NOW - df.season.values) / HL)
    coef, mu = ridge(bl, df.EPA.values, w, lam); pw = np.asarray(pm.T @ w).ravel()
    return pd.Series(coef, index=names), pd.Series(pw, index=names)

def vols(df, pid):
    g = df.groupby(df[pid].astype(str)); return g.size(), df[df.season == NOW].groupby(df[pid].astype(str)).size(), g.season.max()

# dropbacks, targets, designed rushes (QB runs include scrambles: the feed does not separate them)
DB = P[(P["pass"] == True) & P.passer_player_id.notna()].copy()
RC = P[(P["pass"] == True) & P.receiver_player_id.notna() & (P.sack == False)].copy()
RU = P[(P.rush == True) & P.rusher_player_id.notna()].copy()
LAM = dict(qb=300, rec=100, qbr=150, rbr=300, wrr=5000)
qe, qw = fit(DB, "passer_player_id", [("o", .35), ("df", .6)], LAM["qb"])
re_, rw = fit(RC, "receiver_player_id", [("passer_player_id", .5), ("o", .35), ("df", .6)], LAM["rec"]) if False else fit(RC, "receiver_player_id", [("o", .35), ("df", .6)], LAM["rec"])
pos_of = lambda df, pid, pc: df.dropna(subset=[pc]).groupby(df[pid].astype(str))[pc].agg(lambda s: s.mode().iloc[0]).map(GRP)
rush_grp = pos_of(RU, "rusher_player_id", "rusher_player_position")
rec_grp = pos_of(RC, "receiver_player_id", "receiver_player_position")
def rush_fit(groups, lam):
    ids = rush_grp[rush_grp.isin(groups)].index; df = RU[RU.rusher_player_id.astype(str).isin(ids)]
    e, w = fit(df, "rusher_player_id", [("o", .35), ("df", .6)], lam); n, nn, last = vols(df, "rusher_player_id")
    ob = df.groupby(df.rusher_player_id.astype(str)).agg(car=("EPA", "size"), ypc=("yds_rushed", "mean"), epa=("EPA", "mean"))
    return e, w, n, nn, ob
cur_ids = set(RS.index)
def center(e, w, ids):
    ww = w.reindex(ids).fillna(0); ee = e.reindex(ids).fillna(0); return e - float((ee * ww).sum() / max(ww.sum(), 1e-9))

def comp(label, e, w, lam, tier, n, nn): return dict(label=label, e=e, ne=w, lam=lam, tier=tier, n=n, nn=nn)

def emit(pos, comps, obs, minvol, vol, lines, last, center_keys=()):
    ids = [i for i in obs.index if i in cur_ids and rg.get(i) == pos and vol.get(i, 0) >= minvol and (CUT or last.get(i, 0) >= NOW - 1)]
    C = {k: dict(c, e=center(c["e"], c["ne"], ids) if k in center_keys else c["e"]) for k, c in comps.items()}
    res = {}
    for i in ids:
        parts = []; pts = 0.0
        for k, c in C.items():
            ne = float(c["ne"].get(i, 0)); e = float(c["e"].get(i, 0)) if ne > 0 else 0.0
            sd = SIG / np.sqrt(ne + c["lam"]); nn = float(c["nn"].get(i, 0)); pts += e * nn
            parts.append(dict(k=k, label=c["label"], tier=c["tier"], e=e, ne=ne, sd=sd, n=int(c["n"].get(i, 0)), nn=int(nn)))
        tw = sum(p["ne"] for p in parts); comp_ = sum(p["e"] * p["ne"] for p in parts) / tw if tw > 0 else 0.0
        sdc = float(np.sqrt(sum((p["ne"] / tw) ** 2 * p["sd"] ** 2 for p in parts))) if tw > 0 else 0.0
        res[i] = (comp_, sdc, parts, pts, tw)
    s = pd.Series({i: v[0] for i, v in res.items()}); pct = s.rank(pct=True) * 100; rk = s.rank(ascending=False).astype(int); rows = []
    for i in s.sort_values(ascending=False).index:
        c_, sdc, parts, pts, tw = res[i]; r = RS.loc[i]
        tm = teams.loc[str(r.team_id)] if str(r.team_id) in teams.index else None
        rows.append(dict(id=i, pos=pos, name=r["name"], team=(tm.abbr if tm is not None else ""), cls=(None if pd.isna(r["class"]) else r["class"]), ht=(None if pd.isna(r.height) else float(r.height)), wt=(None if pd.isna(r.weight) else float(r.weight)),
            rating=round(100 * c_, 2), lo=round(100 * (c_ - 1.28 * sdc), 2), hi=round(100 * (c_ + 1.28 * sdc), 2), pct=int(round(pct[i])), rank=int(rk[i]), n=int(vol[i]), eff_n=int(round(tw)), pts=round(pts, 1),
            comps=[dict(k=p["k"], label=p["label"], tier=p["tier"], rating=round(100 * p["e"], 2), lo=round(100 * (p["e"] - 1.28 * p["sd"]), 2), hi=round(100 * (p["e"] + 1.28 * p["sd"]), 2), n=p["n"], n_now=p["nn"], pts=round(p["e"] * p["nn"], 1)) for p in parts],
            obs={k: (None if pd.isna(v) else round(float(v), 3)) for k, v in obs.loc[i].items()}, seasons=lines.get(i, [])))
    return rows

def season_lines(df, pid):
    g = df[df.season >= NOW - 3].groupby([df[pid].astype(str), "season"]).agg(n=("EPA", "size"), epa=("EPA", "mean")).reset_index()
    return {k: [dict(s=int(r.season), n=int(r.n), epa=round(float(r.epa), 3), team="") for _, r in v.sort_values("season").iterrows()] for k, v in g.groupby(g.columns[0])}

G = {}
# QB: passing + rushing
qn, qnn, ql = vols(DB, "passer_player_id"); qob = DB.groupby(DB.passer_player_id.astype(str)).agg(dropbacks=("EPA", "size"), epa_db=("EPA", "mean"), cmp=("completion", "mean"))
qob["cmp"] = qob["cmp"] * 100
r_e, r_w, r_n, r_nn, r_ob = rush_fit(["QB"], LAM["qbr"]); qob["car"] = r_ob.car.reindex(qob.index).fillna(0); qob["rush_epa"] = r_ob.epa.reindex(qob.index)
G["QB"] = emit("QB", {"pass": comp("Passing (dropbacks)", qe, qw, LAM["qb"], "Good evidence", qn, qnn), "rush": comp("Rushing (incl. scrambles)", r_e, r_w, LAM["qbr"], "Some evidence", r_n, r_nn)}, qob, 100, qn, season_lines(DB, "passer_player_id"), ql, ("rush",))
# receiving shared
cn, cnn, cl = vols(RC, "receiver_player_id"); cob = RC.groupby(RC.receiver_player_id.astype(str)).agg(tgt=("EPA", "size"), rec_pct=("completion", "mean"), ypt=("yds_receiving", "mean"), epa_tgt=("EPA", "mean")); cob["rec_pct"] *= 100
REC = comp("Receiving", re_, rw, LAM["rec"], "Good evidence", cn, cnn)
wr_e, wr_w, wr_n, wr_nn, wr_ob = rush_fit(["WR", "TE"], LAM["wrr"]); cob["car"] = wr_ob.car.reindex(cob.index).fillna(0)
cl_lines = season_lines(RC, "receiver_player_id")
for pos in ("WR", "TE"):
    G[pos] = emit(pos, {"rec": REC, "rush": comp("Rushing (end-arounds, sweeps)", wr_e, wr_w, LAM["wrr"], "No persistent signal", wr_n, wr_nn)}, cob, 25, cn, cl_lines, cl, ("rec", "rush"))
# RB: rushing + receiving
rb_e, rb_w, rb_n, rb_nn, rb_ob = rush_fit(["RB"], LAM["rbr"])
ids = sorted(set(rb_ob.index) | set(cob.index[cob.index.map(lambda i: rg.get(i) == "RB")]))
ob = pd.DataFrame({"car": [rb_ob.car.get(i, 0) for i in ids], "ypc": [rb_ob.ypc.get(i, np.nan) for i in ids], "tgt": [cob.tgt.get(i, 0) for i in ids]}, index=ids)
ob["epa_touch"] = [((rb_ob.epa.get(i, 0) * rb_ob.car.get(i, 0)) + (cob.epa_tgt.get(i, 0) * cob.tgt.get(i, 0))) / max(rb_ob.car.get(i, 0) + cob.tgt.get(i, 0), 1) for i in ids]
tch = ob.car + ob.tgt; lastrb = pd.concat([RU.groupby(RU.rusher_player_id.astype(str)).season.max(), RC.groupby(RC.receiver_player_id.astype(str)).season.max()]).groupby(level=0).max()
G["RB"] = emit("RB", {"rec": REC, "rush": comp("Rushing", rb_e, rb_w, LAM["rbr"], "Some evidence", rb_n, rb_nn)}, ob, 40, tch, season_lines(RU, "rusher_player_id"), lastrb, ("rec", "rush"))

# defenders: playmaking events credited to a player (sacks, hurries, tackles for loss, pass breakups, interceptions), as value to the defense
ev = []
EV = [("sack_player_id", "sack_player_position"), ("sack_player_id2", None), ("qb_hurry_player_id", "qb_hurry_player_position"), ("qb_hurry_player_id2", None),
      ("tackle_for_loss_1_player_id", "tackle_for_loss_1_player_position"), ("tackle_for_loss_2_player_id", None), ("pass_breakup_player_id", "pass_breakup_player_position"), ("interception_player_id", "interception_player_position")]
for idc, pc in EV:
    x = P[P[idc].notna()][["season", idc, "EPA", "def_pos_team_id"]].rename(columns={idc: "pid"}); x["val"] = -x.EPA; x["ev"] = idc.split("_player")[0]; ev.append(x)
EVT = pd.concat(ev); EVT["pid"] = EVT.pid.astype(str)
dpl = P.groupby(["def_pos_team_id", "season"]).size().rename("tp")
for pos, grp in (("DL", "DL"), ("LB", "LB"), ("DB", "DB")):
    ids_g = [i for i in cur_ids if rg.get(i) == grp]
    e = EVT[EVT.pid.isin(ids_g)].copy(); e = e.merge(dpl.reset_index(), on=["def_pos_team_id", "season"]); e["w"] = 0.5 ** ((NOW - e.season) / HL)
    # value per 100 team defensive plays, recency weighted; roster players with no events count as zero over their team's plays (this season only)
    tot = e.groupby("pid").apply(lambda g: (g.val * g.w).sum()); tp = e.groupby("pid").apply(lambda g: g.groupby("season").tp.first().mul(0.5 ** ((NOW - g.groupby("season").tp.first().index.to_series()) / HL)).sum())
    cur_tp = {i: float(dpl.get((str(RS.loc[i].team_id), NOW), 0)) for i in ids_g}
    base = pd.Series({i: (tot.get(i, 0.0), tp.get(i, cur_tp[i])) for i in ids_g})
    val = pd.Series({i: b[0] / max(b[1], 1) for i, b in base.items()}); ne = pd.Series({i: b[1] for i, b in base.items()})
    K = 900; est = pd.Series({i: (base[i][0]) / (base[i][1] + K) for i in ids_g})
    est = est - float((est * ne).sum() / ne.sum())
    n_ev = EVT[EVT.pid.isin(ids_g)].groupby("pid").size(); n_now = EVT[(EVT.pid.isin(ids_g)) & (EVT.season == NOW)].groupby("pid").size()
    ob = pd.DataFrame({"events": n_ev.reindex(ids_g).fillna(0), "sacks": EVT[(EVT.ev == "sack") & EVT.pid.isin(ids_g)].groupby("pid").size().reindex(ids_g).fillna(0),
                       "pbu": EVT[(EVT.ev == "pass_breakup") & EVT.pid.isin(ids_g)].groupby("pid").size().reindex(ids_g).fillna(0)}, index=ids_g)
    lastd = EVT[EVT.pid.isin(ids_g)].groupby("pid").season.max()
    G[pos] = emit(pos, {"ev": comp("Playmaking events (per 100 team plays)", est, ne, 0, "Weak evidence", n_ev, n_now)}, ob, 3, n_ev, {}, lastd)
    print(pos, len(G[pos]), flush=True)
# punters
PU = P[(P.punt == True) & P.punter_player_id.notna()].copy()
if len(PU):
    pe, pw = fit(PU, "punter_player_id", [("o", .35)], 200); pn, pnn, pl = vols(PU, "punter_player_id"); pob = PU.groupby(PU.punter_player_id.astype(str)).agg(punts=("EPA", "size"), epa_punt=("EPA", "mean"))
    G["P"] = emit("P", {"kick": comp("Punting", pe, pw, 200, "", pn, pnn)}, pob, 20, pn, {}, pl)

# kickers: points over what an average kicker makes from the same spot (the feed's own make probability), shrunk hard
KK = P[P.fg_kicker_player_id.notna() & P.fg_make_prob.notna()].copy() if "fg_make_prob" in P.columns else P.iloc[0:0]
if len(KK):
    KK["v"] = (KK.fg_made.astype(float) - KK.fg_make_prob) * 3; KK["pid"] = KK.fg_kicker_player_id.astype(str); KK["w"] = 0.5 ** ((NOW - KK.season) / HL)
    kg = KK.groupby("pid"); ke = kg.apply(lambda g: (g.v * g.w).sum() / (g.w.sum() + 300)); kne = kg.w.sum(); kn = kg.size(); knn = KK[KK.season == NOW].groupby("pid").size()
    kob = kg.agg(att=("v", "size"), fg_pct=("fg_made", "mean"), pts_oe=("v", "mean")); kob["fg_pct"] *= 100
    SIGK = float(KK.v.std())
    G["K"] = emit("K", {"kick": dict(label="Kicking", e=ke, ne=kne, lam=300, tier="No persistent skill expected", n=kn, nn=knn)}, kob, 15, kn, {}, kg.season.max())
# offensive line: no individual line data exists in college play-by-play, so rate the unit each player belongs to
OLU = {}
if not CUT:
    try:
        def team_effect(df, y_col, ctx_pid, lam=300):
            pm, names = onehot(df[ctx_pid].astype(str).values)
            om, onames = onehot(df.o.values, 0.12)      # lightly penalised so offense-wide effects can show up
            dm, dnames = onehot(df.df.values, .6)
            import scipy.sparse as sp_; from sklearn.linear_model import Ridge as R_
            w = 0.5 ** ((NOW - df.season.values) / HL); X_ = sp_.hstack([pm, om, dm]).tocsr(); yy = df[y_col].values; mu = np.average(yy, weights=w)
            coef = R_(alpha=lam, fit_intercept=False, solver="sparse_cg", tol=1e-5, max_iter=400).fit(X_, yy - mu, sample_weight=w).coef_
            return pd.Series(coef[len(names):len(names) + len(onames)], index=onames)
        RU["y"] = RU.EPA; DB2 = DB.copy(); DB2["y"] = DB2["sack"].astype(float)
        te = team_effect(RU, "y", "rusher_player_id"); ts = team_effect(DB2, "y", "passer_player_id")
        rows_ = []
        for tid in set(k.split("_")[0] for k in te.index):
            r_ = sum((0.5 if yr == NOW - 1 else 1.0) * te.get(f"{tid}_{yr}", 0) for yr in (NOW, NOW - 1)) / 1.5
            s_ = sum((0.5 if yr == NOW - 1 else 1.0) * ts.get(f"{tid}_{yr}", 0) for yr in (NOW, NOW - 1)) / 1.5
            rows_.append((tid, r_, s_))
        U_ = pd.DataFrame(rows_, columns=["tid", "rush", "sack"]).set_index("tid")
        U_["rush_z"] = (U_.rush - U_.rush.mean()) / U_.rush.std(); U_["prot_z"] = -(U_.sack - U_.sack.mean()) / U_.sack.std(); U_["score"] = (U_.rush_z + U_.prot_z) / 2
        U_["rank"] = U_.score.rank(ascending=False).astype(int)
        for tid, r in U_.iterrows():
            if tid in teams.index: OLU[teams.loc[tid].abbr] = dict(rush_z=round(float(r.rush_z), 2), prot_z=round(float(r.prot_z), 2), score=round(float(r.score), 2), rank=int(r["rank"]))
        olr = RS[RS.pos.map(GRP0).isna() & RS.pos.isin(["OL", "OT", "G", "C"]) & RS["class"].isin(["JR", "SR"])]
        G["OL_watch"] = [dict(id=i, name=r["name"], team=teams.loc[str(r.team_id)].abbr if str(r.team_id) in teams.index else "", cls=r["class"], ht=None if pd.isna(r.height) else float(r.height), wt=None if pd.isna(r.weight) else float(r.weight), pos=r.pos)
                         for i, r in olr.iterrows()]
        print("OL units", len(OLU), "OL candidates", len(G["OL_watch"]), flush=True)
    except Exception as e: print("OL unit step failed:", e)

META = {
 "QB": dict(label="Quarterbacks", vol="dropbacks", cols=[["epa_db", "EPA/db", 3], ["cmp", "Cmp%", 1], ["car", "Runs", 0], ["rush_epa", "Rush EPA", 3]], tier="Good evidence", note="Passing on every dropback plus rushing (scrambles are included; the feed does not separate them), adjusted for opponent and offense. Holdout: passing predicted next-season play with correlation 0.30 and 11% lower error than average; quarterbacks change teams and roles often, so college ratings are less stable than the NFL's."),
 "RB": dict(label="Running backs", vol="touches", cols=[["car", "Car", 0], ["ypc", "Y/Car", 1], ["tgt", "Tgt", 0], ["epa_touch", "EPA/touch", 3]], tier="Some evidence", note="Holdout across 2020-2026: rushing and receiving effects both carried some signal (rushing correlation 0.19). Offensive-line and scheme effects are only partly separable."),
 "WR": dict(label="Receivers", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3], ["car", "Car", 0]], tier="Good evidence", note="EPA per target adjusted for opponent and offense. Holdout: correlation 0.23, about 8% lower error than average."),
 "TE": dict(label="Tight ends", vol="targets", cols=[["tgt", "Tgt", 0], ["rec_pct", "Catch%", 1], ["ypt", "Y/Tgt", 1], ["epa_tgt", "EPA/tgt", 3], ["car", "Car", 0]], tier="Good evidence", note="Same receiver model; blocking is not measured."),
 "DL": dict(label="Defensive line", vol="events", cols=[["events", "Events", 0], ["sacks", "Sacks", 0]], tier="Weak evidence", note="Playmaking events only (sacks, hurries, tackles for loss, pass breakups, interceptions), valued by the plays they ended. College play-by-play has no snap data, so effort and assignments are not measured."),
 "LB": dict(label="Linebackers", vol="events", cols=[["events", "Events", 0], ["sacks", "Sacks", 0]], tier="Weak evidence", note="Playmaking events only; see the defensive line note."),
 "DB": dict(label="Defensive backs", vol="events", cols=[["events", "Events", 0], ["pbu", "PBU", 0]], tier="Weak evidence", note="Playmaking events only; coverage that prevents a target is invisible here."),
 "K": dict(label="Kickers", vol="attempts", cols=[["att", "FGA", 0], ["fg_pct", "FG%", 1], ["pts_oe", "Pts/att vs exp.", 2]], tier="No persistent skill expected", note="Points per field-goal attempt above what an average kicker makes from the same spot (the data feed's own make probability), shrunk hard. In NFL tests kicker results did not carry over between seasons, so differences are mostly luck."),
 "P": dict(label="Punters", vol="punts", cols=[["punts", "Punts", 0], ["epa_punt", "EPA/punt", 3]], tier="Some evidence", note="Expected points per punt, shrunk toward average."),
}
OLW = G.pop("OL_watch", [])
J = dict(updated=datetime.date.today().isoformat(), through=NOW, unit="EPA per 100 plays", groups=G, meta=META, level="college", ol_units=OLU, ol_watch=OLW)
json.dump(J, open(out, "w"), separators=(",", ":"), allow_nan=False); print({k: len(v) for k, v in G.items()})

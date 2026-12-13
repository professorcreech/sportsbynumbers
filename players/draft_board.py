"""NFL draft board: projected from college ratings, trained on past drafts (season-Y cohort -> draft Y+1).
python -m players.draft_board <nflverse dir (draft_picks.csv)> <college players.json> <out draft.json>
Past cohorts: data/draft/cohorts/c<season>.json (built by CUT=<season> players.cfb_build). Declarations: data/draft/declared.csv."""
import sys, re, json, glob, datetime, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
nv, cur_path, out = sys.argv[1:4]
GROUPS = ["QB", "RB", "WR", "TE", "DL", "LB", "DB", "K", "P"]
DPOS = {"QB": "QB", "RB": "RB", "FB": "RB", "WR": "WR", "TE": "TE", "DE": "DL", "DT": "DL", "NT": "DL", "DL": "DL", "EDGE": "DL", "OLB": "LB", "LB": "LB", "ILB": "LB", "CB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "DB": "DB", "K": "K", "P": "P"}
def norm(n): return re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", re.sub(r"[^a-z ]", "", str(n).lower().replace(".", "").replace("'", ""))).split().__str__() if False else " ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", re.sub(r"[^a-z ]", " ", str(n).lower())).split())
TM = pd.read_csv(sorted(glob.glob("data/football/20*/teams.csv"))[-1]).drop_duplicates("abbr").set_index("abbr")
P4 = {"SEC", "Big Ten", "Big 12", "ACC", "Pac-12"}
def rows_of(J):
    out = []
    for g, lst in J["groups"].items():
        for p in lst: out.append(dict(id=p["id"], name=p["name"], grp=g, team=p["team"], rating=p["rating"], lo=p["lo"], hi=p["hi"], pct=p["pct"], n=p["n"], eff_n=p["eff_n"], pts=p["pts"],
                                        cls=p.get("cls"), ht=p.get("ht"), wt=p.get("wt"), comps=p["comps"], obs=p.get("obs", {})))
    return pd.DataFrame(out)
draft = pd.read_csv(f"{nv}/draft_picks.csv", usecols=["season", "round", "pick", "position", "pfr_player_name", "college", "gsis_id"])
NP = pd.read_csv(f"{nv}/players.csv", usecols=["gsis_id", "height", "weight"]).dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id")
draft["ht"] = draft.gsis_id.map(NP.height); draft["wt"] = draft.gsis_id.map(NP.weight); draft["nm"] = draft.pfr_player_name.map(norm)
draft["grp"] = draft.position.map(DPOS)
train = []
for f in sorted(glob.glob("data/draft/cohorts/c*.json")):
    cs = int(re.search(r"c(\d+)\.json", f).group(1)); C = rows_of(json.load(open(f))); C["cohort"] = cs; C["nm"] = C.name.map(norm)
    dy = draft[draft.season == cs + 1]
    # match by name (draft position group may differ from the college position group, e.g. edge rushers listed as LB)
    pick = dy.drop_duplicates("nm").set_index("nm")
    C["pick"] = C.nm.map(pick.pick); C["drafted"] = C.pick.notna().astype(int); C["ht"] = C.nm.map(pick.ht); C["wt"] = C.nm.map(pick.wt)
    C = C.sort_values("n", ascending=False).drop_duplicates("nm")   # a name shared by two players keeps the busier one
    train.append(C)
T = pd.concat(train, ignore_index=True)
T["pct_g"] = T.groupby(["cohort", "grp"]).rating.rank(pct=True)
SZ = T[T.drafted == 1].groupby("grp")[["ht", "wt"]].agg(["mean", "std"])
def size_z(D):
    z = pd.DataFrame(index=D.index)
    for c in ("ht", "wt"):
        m = D.grp.map(SZ[(c, "mean")]); sd = D.grp.map(SZ[(c, "std")]).replace(0, np.nan)
        z[c] = ((pd.to_numeric(D[c], errors="coerce") - m) / sd).fillna(0).clip(-3, 3) / 3
    return z
def feats(D, size=False):
    fbs = D.team.map(TM["div"]).eq("FBS").astype(float); p4 = D.team.map(TM["conf"]).isin(P4).astype(float)
    X = pd.DataFrame({"fbs": fbs, "p4": p4, "pct": D.pct_g if "pct_g" in D else D.pct / 100, "rating": D.rating / 10, "lo": D.lo / 10, "vol": np.log1p(D.eff_n) / 8})
    for g in GROUPS: X["g_" + g] = (D.grp == g).astype(float); X["gp_" + g] = X["g_" + g] * X.pct
    if size:
        z = size_z(D)
        for g in GROUPS: X["ht_" + g] = z.ht * (D.grp == g); X["wt_" + g] = z.wt * (D.grp == g)
    return X
# leave-one-draft-class-out evaluation
from sklearn.metrics import roc_auc_score
res = []
for cs in sorted(T.cohort.unique()):
    tr, te = T[T.cohort != cs], T[T.cohort == cs]
    lr = LogisticRegression(C=1.0, max_iter=500).fit(feats(tr), tr.drafted)
    p = lr.predict_proba(feats(te))[:, 1]
    dtr = tr[tr.drafted == 1]; rg = Ridge(alpha=3.0).fit(feats(dtr, True), np.log(dtr.pick))
    dte = te[te.drafted == 1]; pp = rg.predict(feats(dte, True))
    res.append(dict(cohort=cs + 1, n=len(te), drafted=int(te.drafted.sum()), auc=roc_auc_score(te.drafted, p), rho=pd.Series(pp).corr(pd.Series(np.log(dte.pick.values)), method="spearman"),
                    mae=float(np.mean(np.abs(np.exp(pp) - dte.pick.values)))))
R = pd.DataFrame(res); print(R.round(3).to_string()); print("mean AUC", round(R.auc.mean(), 3), "mean rank corr", round(R.rho.mean(), 3), "mean abs pick error", round(R.mae.mean(), 1))
# baseline: position only
lr = LogisticRegression(C=1.0, max_iter=500).fit(feats(T), T.drafted); dT = T[T.drafted == 1]; rg = Ridge(alpha=3.0).fit(feats(dT, True), np.log(dT.pick)); resid = float(np.std(np.log(dT.pick) - rg.predict(feats(dT, True))))
# ---- current class (2027 draft) ----
CUR = rows_of(json.load(open(cur_path))); CUR = CUR[CUR.cls.isin(["SR", "JR"])].copy(); CUR["nm"] = CUR.name.map(norm)
CUR["pct_g"] = CUR.groupby("grp").rating.rank(pct=True)   # percentile among this year's eligible players at the position
CUR["p_draft"] = lr.predict_proba(feats(CUR))[:, 1]; CUR["proj"] = np.exp(rg.predict(feats(CUR, True)))
CUR["slot"] = CUR.proj + (1 - CUR.p_draft) * 150
try: dec = pd.read_csv("data/draft/declared.csv", dtype=str)
except Exception: dec = pd.DataFrame(columns=["player_id", "status"])
st = dec.set_index("player_id").status.str.lower().to_dict()
try: ESP = set(pd.read_csv("data/draft/espn_prospects.csv", dtype=str).player_id)
except Exception: ESP = set()
today = datetime.date.today(); dyear = today.year + (1 if today.month >= 6 else 0)
ESPN_TRUSTED = today >= datetime.date(dyear, 1, 16) and len(ESP) >= 200   # after the early-entry deadline a published list means declared
def status(r):
    s = st.get(str(r.id))
    if s == "returning": return "returning"
    if r.cls == "SR": return "senior"
    if s == "declared" or (ESPN_TRUSTED and str(r.id) in ESP): return "declared"
    return "undeclared"
CUR["status"] = CUR.apply(status, axis=1); CUR = CUR[CUR.status != "returning"]
CUR = CUR[(CUR.p_draft >= 0.15)].sort_values("slot").reset_index(drop=True)
def rng(x): return [int(max(1, round(x * np.exp(-resid)))), int(min(262, round(x * np.exp(resid))))]
def rd(pk): return int(min(7, (pk - 1) // 32 + 1))
rows = []
for i, r in CUR.iterrows():
    lo_, hi_ = rng(r.proj)
    rows.append(dict(rank=i + 1, id=str(r.id), name=r["name"], pos=r.grp, team=r.team, cls=r.cls, ht=None if pd.isna(r.ht) else r.ht, wt=None if pd.isna(r.wt) else r.wt, status=r.status,
                     proj=int(round(r.proj)), rd=rd(r.proj), lo=lo_, hi=hi_, p_draft=round(float(r.p_draft), 3), rating=r.rating, pct=int(r.pct), n=int(r.n), comps=[dict(label=c["label"], rating=c["rating"]) for c in r.comps]))
meta = dict(updated=datetime.date.today().isoformat(), draft_year=int(datetime.date.today().year + (1 if datetime.date.today().month >= 6 else 0)), n=len(rows),
            declared=int(sum(1 for r in rows if r["status"] == "declared")), seniors=int(sum(1 for r in rows if r["status"] == "senior")), undeclared=int(sum(1 for r in rows if r["status"] == "undeclared")),
            eval=dict(classes=[int(x) for x in R.cohort], auc=round(float(R.auc.mean()), 3), rank_corr=round(float(R.rho.mean()), 3), mean_abs_pick_error=round(float(R.mae.mean()), 1), pick_sd_log=round(resid, 3), trained_on=int(len(T))))
# offensive line: no individual line data exists, so this is a watch list ranked by the school's line (run and pass protection, adjusted) and physical size, not a rating of the player
J = json.load(open(cur_path)); OLU = J.get("ol_units", {}); OLW = pd.DataFrame(J.get("ol_watch", []))
ol_rows = []
if len(OLW):
    dp = draft[draft.position.isin(["T", "G", "C", "OL", "OT", "OG"])].dropna(subset=["ht", "wt"]); mh, sh, mw, sw = dp.ht.mean(), dp.ht.std(), dp.wt.mean(), dp.wt.std()
    OLW["hz"] = ((pd.to_numeric(OLW.ht, errors="coerce") - mh) / sh).fillna(-1).clip(-3, 3); OLW["wz"] = ((pd.to_numeric(OLW.wt, errors="coerce") - mw) / sw).fillna(-1).clip(-3, 3)
    OLW["unit"] = OLW.team.map(lambda t: OLU.get(t, {}).get("score", 0.0)); OLW["urank"] = OLW.team.map(lambda t: OLU.get(t, {}).get("rank", 0))
    OLW["score"] = 0.35 * OLW.hz + 0.35 * OLW.wz + 0.30 * OLW.unit
    OLW["status"] = OLW.apply(status, axis=1); OLW = OLW[OLW.status != "returning"].sort_values("score", ascending=False).head(150).reset_index(drop=True)
    for i, r in OLW.iterrows():
        ol_rows.append(dict(rank=i + 1, id=str(r.id), name=r["name"], pos="OL", team=r.team, cls=r.cls, ht=None if pd.isna(r.ht) else float(r.ht), wt=None if pd.isna(r.wt) else float(r.wt), status=r.status,
                            unit_rank=int(r.urank), score=round(float(r.score), 2), espn=str(r.id) in ESP))
json.dump(dict(meta=meta, board=rows, ol=ol_rows), open(out, "w"), separators=(",", ":"), allow_nan=False); print(meta)

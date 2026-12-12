"""NFL QB pilot: are per-QB metrics stable enough to rate? Split-half and year-over-year.
Usage: python -I players/qb_stability.py <dir with pbp_<year>.csv.gz>"""
import sys, numpy as np, pandas as pd
d = sys.argv[1]
cols = ["season","season_type","game_id","week","posteam","passer_player_id","passer_player_name","qb_dropback","pass_attempt","sack","epa","cpoe","qb_scramble","interception","air_yards","down","ydstogo"]
fr = []
for y in range(2016, 2026):
    p = pd.read_csv(f"{d}/pbp_{y}.csv.gz", usecols=lambda c: c in cols, low_memory=False)
    fr.append(p[(p.season_type=="REG") & (p.qb_dropback==1) & p.epa.notna()])
P = pd.concat(fr)
P["qb"] = P.passer_player_id
P = P[P.qb.notna()]
P["third"] = (P.down==3)
print("dropbacks", len(P), "QB-seasons>=200:", (P.groupby(["qb","season"]).size()>=200).sum())

def rel(metric, n_min=150):
    """split-half (odd/even games) reliability, Spearman-Brown corrected."""
    out=[]
    for (q,s),g in P.groupby(["qb","season"]):
        if len(g)<n_min: continue
        gm = sorted(g.game_id.unique()); a=g[g.game_id.isin(gm[::2])]; b=g[g.game_id.isin(gm[1::2])]
        out.append((metric(a),metric(b)))
    x=np.array(out); r=np.corrcoef(x[:,0],x[:,1])[0,1]
    return len(x), r, 2*r/(1+r)
M = {
 "EPA/dropback": lambda g: g.epa.mean(),
 "CPOE (passes)": lambda g: g.cpoe.mean(),
 "Sack rate": lambda g: g.sack.mean(),
 "INT rate": lambda g: g.interception.fillna(0).mean(),
 "Scramble rate": lambda g: g.qb_scramble.mean(),
 "Avg air yds": lambda g: g.air_yards.mean(),
 "3rd-down EPA": lambda g: g[g.third].epa.mean() if g.third.sum()>20 else np.nan,
}
print("\nSplit-half reliability (QB-seasons with >=150 dropbacks)")
for k,f in M.items():
    # drop nans
    out=[]
    for (q,s),g in P.groupby(["qb","season"]):
        if len(g)<150: continue
        gm=sorted(g.game_id.unique()); a=g[g.game_id.isin(gm[::2])]; b=g[g.game_id.isin(gm[1::2])]
        va,vb=f(a),f(b)
        if np.isfinite(va) and np.isfinite(vb): out.append((va,vb))
    x=np.array(out); r=np.corrcoef(x[:,0],x[:,1])[0,1]
    print(f"  {k:15s} n={len(x):3d} r={r:.2f}  full-season reliability={2*r/(1+r):.2f}")

print("\nYear-over-year (season t vs t+1, both >=200 dropbacks), raw vs shrunk")
S = P.groupby(["qb","season"]).agg(n=("epa","size"),epa=("epa","mean")).reset_index()
lg = P.epa.mean()
# shrink with K estimated from split-half: K = n * (1-rel)/rel at n~500
K=None
for K in (0,150,300,600):
    S["sh"] = (S.epa*S.n + lg*K)/(S.n+K)
    m = S.merge(S.assign(season=S.season-1), on=["qb","season"], suffixes=("","_nx"))
    m = m[(m.n>=200)&(m.n_nx>=200)]
    print(f"  K={K:3d} pairs={len(m)}  corr(next-season raw EPA, this-season est)={np.corrcoef(m.sh,m.epa_nx)[0,1]:.2f}  MSE={((m.sh-m.epa_nx)**2).mean():.4f}")

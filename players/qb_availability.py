"""Does a QB's past missed games predict next-season missed games? Usage: python -I players/qb_availability.py <pbp dir>"""
import sys, numpy as np, pandas as pd
d=sys.argv[1]
use=["season","season_type","game_id","posteam","passer_player_id","rusher_player_id","qb_dropback","qb_scramble","rush_attempt","week"]
P=pd.concat([pd.read_csv(f"{d}/pbp_{y}.csv.gz",usecols=use,low_memory=False) for y in range(2016,2026)])
P=P[P.season_type=="REG"]
tg=P.groupby(["season","posteam"]).game_id.nunique().rename("tg")
db=P[(P.qb_dropback==1)&P.passer_player_id.notna()]
g=db.groupby(["season","posteam","passer_player_id","game_id"]).size().rename("k").reset_index()
g=g[g.k>=5]; gp=g.groupby(["season","posteam","passer_player_id"]).size().rename("gp").reset_index()
tot=db.groupby(["season","passer_player_id"]).size().rename("n").reset_index()
gp=gp.merge(tg.reset_index(),on=["season","posteam"])
# QB-season totals (QBs who changed teams: use team with most games)
gp=gp.sort_values("gp").groupby(["season","passer_player_id"]).tail(1)
gp["miss"]=gp.tg-gp.gp
gp=gp.merge(tot,on=["season","passer_player_id"])
# scramble/designed-run exposure
r=P[P.rusher_player_id.notna()].groupby(["season","rusher_player_id"]).size().rename("rushes").reset_index().rename(columns={"rusher_player_id":"passer_player_id"})
gp=gp.merge(r,how="left",on=["season","passer_player_id"]).fillna({"rushes":0}); gp["rpg"]=gp.rushes/gp.gp
st=gp[gp.n>=300].copy()   # QBs who were starters in a season
nx=st[["passer_player_id","season","miss","gp","tg"]].assign(season=lambda x:x.season-1).rename(columns={"miss":"miss_nx","gp":"gp_nx","tg":"tg_nx"})
pv=st[["passer_player_id","season","miss"]].assign(season=lambda x:x.season+1).rename(columns={"miss":"miss_pv"})
m=st.merge(nx,on=["passer_player_id","season"]).merge(pv,how="left",on=["passer_player_id","season"])
# outcome: missed games next season, only QBs who were starters again (n>=300 next year)
print("QB-season pairs:",len(m),"  mean missed next:",round(m.miss_nx.mean(),2))
print("corr(miss_t, miss_t+1) =",round(m.miss.corr(m.miss_nx),3),"  rushes/game vs miss_t+1 =",round(m.rpg.corr(m.miss_nx),3))
mm=m.dropna(subset=["miss_pv"]); print("pairs with 2 prior seasons:",len(mm)," corr(avg of 2 prior, next) =",round(((mm.miss+mm.miss_pv)/2).corr(mm.miss_nx),3))
m["bin"]=pd.cut(m.miss,[-1,0,2,5,17],labels=["0","1-2","3-5","6+"])
print(m.groupby("bin",observed=True).agg(n=("miss_nx","size"),next_missed=("miss_nx","mean"),se=("miss_nx",lambda x:x.std()/np.sqrt(len(x)))).round(2))
m["rb"]=pd.qcut(m.rpg,3,labels=["low-rush","mid","high-rush"])
print(m.groupby("rb",observed=True).agg(n=("miss_nx","size"),missed_t=("miss","mean"),next_missed=("miss_nx","mean")).round(2))
# walk-forward MSE: league mean vs shrunk own history
for K in (0,1,2,4):
    se=[];
    for t in range(2018,2025):
        tr=m[m.season<t+0]; te=m[m.season==t]
        mu=tr.miss_nx.mean()
        h=st[st.season<=t].groupby("passer_player_id").miss.agg(["sum","size"])
        e=te.passer_player_id.map((h["sum"]+mu*K)/(h["size"]+K)) if K else pd.Series(mu,index=te.index)
        se+=list(((te.miss_nx-e)**2))
    print(f"prior weight K={K} seasons: MSE={np.mean(se):.2f}")

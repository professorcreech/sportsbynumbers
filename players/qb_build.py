"""Build NFL QB ratings: opponent-adjusted ridge effect (EPA/dropback vs average QB), with 80% interval and percentile.
Observed = raw EPA/dropback, CPOE, sack %; modeled = adjusted rating. Usage: python -I players/qb_build.py <pbp dir> <out json>"""
import sys, json, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.linear_model import Ridge
d,out=sys.argv[1:3]
use=["game_id","season","season_type","posteam","defteam","passer_player_id","passer_player_name","qb_dropback","epa","cpoe","sack","pass_attempt"]
fr=[]
import glob
for f in sorted(glob.glob(f"{d}/pbp_20*.csv.gz")):
    fr.append(pd.read_csv(f,usecols=use,low_memory=False,compression="gzip"))
ALL=pd.concat(fr); ALL=ALL[ALL.season_type=="REG"]; NOW=int(ALL.season.max())
TG=ALL.groupby(["season","posteam"]).game_id.nunique()
P=ALL; P=P[(P.season_type=="REG")&(P.qb_dropback==1)&P.epa.notna()&P.passer_player_id.notna()].copy()
P["o"]=P.posteam+P.season.astype(str); P["df"]=P.defteam+P.season.astype(str)
cats=[pd.Categorical(P[c],categories=sorted(P[c].unique())) for c in ("passer_player_id","o","df")]
sc=[1,.35,.6]; X=sp.hstack([sp.csr_matrix((np.full(len(P),s),(np.arange(len(P)),c.codes)),shape=(len(P),len(c.categories))) for c,s in zip(cats,sc)]).tocsr()
LAM=300; HL=1.5; P["w"]=0.5**((NOW-P.season)/HL); mu=np.average(P.epa,weights=P.w); r=Ridge(alpha=LAM,fit_intercept=False).fit(X,P.epa-mu,sample_weight=P.w.values)
q=pd.Series(r.coef_[:len(cats[0].categories)],index=cats[0].categories)
sig=P.epa.std()
g=P.groupby("passer_player_id")
T=pd.DataFrame({"name":g.passer_player_name.last(),"team":g.posteam.last(),"last":g.season.max(),"n":g.size(),"ne":g.w.sum(),
  "epa":g.epa.mean(),"cpoe":g.cpoe.mean(),"sack":g.sack.mean()})
T["rating"]=q; T["sd"]=sig/np.sqrt(T["ne"]+LAM)   # approximate posterior sd of true talent
ABBR={"LA":"LAR","WAS":"WSH","OAK":"LV","SD":"LAC","STL":"LAR"}
PL=pd.read_csv(f"{d}/players.csv",usecols=["gsis_id","latest_team","last_season","status"]).dropna(subset=["gsis_id"]).set_index("gsis_id")
# current = on a roster now (active or reserve/injured), last season listed is the current one; team comes from the roster file
on=PL[(PL.last_season>=NOW)&PL.status.isin(["ACT","RES","PUP","RSN","SUS","RSR","NWT"])]
T=T[T.index.isin(on.index)].copy(); T["team"]=on.latest_team.reindex(T.index).values
cur=T[T.n>=150].copy()     # 150+ dropbacks since 2016
cur["pct"]=(cur.rating.rank(pct=True)*100).round(0)
cur["rank"]=cur.rating.rank(ascending=False).astype(int)
cur=cur.sort_values("rating",ascending=False)
# season lines: games with 5+ dropbacks, team games, raw EPA
gp=P.groupby(["passer_player_id","season","posteam"]).agg(n=("epa","size"),epa=("epa","mean")).reset_index()
gg=P.groupby(["passer_player_id","season","posteam","game_id"]).size().rename("k").reset_index(); gg=gg[gg.k>=5]
gg=gg.groupby(["passer_player_id","season","posteam"]).size().rename("gp").reset_index()
gp=gp.merge(gg,how="left",on=["passer_player_id","season","posteam"]).fillna({"gp":0})
gp["tg"]=[int(TG.get((s,t),0)) for s,t in zip(gp.season,gp.posteam)]
def seasons(pid):
    x=gp[(gp.passer_player_id==pid)&(gp.season>=NOW-3)].sort_values("season")
    return [dict(s=int(r.season),team=ABBR.get(r.posteam,r.posteam),gp=int(r.gp),tg=int(r.tg),n=int(r.n),epa=round(r.epa,3)) for _,r in x.iterrows()]
rows=[dict(id=pid,pos="QB",name=r["name"],team=ABBR.get(r.team,r.team),dropbacks=int(r.n),eff_n=int(round(r["ne"])),rating=round(r.rating,3),lo=round(r.rating-1.28*r.sd,3),hi=round(r.rating+1.28*r.sd,3),
  pct=int(r.pct),rank=int(r["rank"]),raw_epa=round(r.epa,3),cpoe=round(r.cpoe,2),sack_pct=round(100*r.sack,1),seasons=seasons(pid)) for pid,r in cur.iterrows()]
import datetime
json.dump({"updated":datetime.date.today().isoformat(),"through":NOW,"unit":"EPA per dropback vs an average QB (opponent- and team-adjusted)","shrink_K":LAM,"recency_half_life_seasons":HL,"groups":{"QB":rows}},open(out,"w"),separators=(",",":"))
print(len(rows),"QBs; sample:",rows[0]["name"],rows[0]["seasons"])

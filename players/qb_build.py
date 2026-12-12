"""Build NFL QB ratings: opponent-adjusted ridge effect (EPA/dropback vs average QB), with 80% interval and percentile.
Observed = raw EPA/dropback, CPOE, sack %; modeled = adjusted rating. Usage: python -I players/qb_build.py <pbp dir> <out json>"""
import sys, json, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.linear_model import Ridge
d,out=sys.argv[1:3]
use=["season","season_type","posteam","defteam","passer_player_id","passer_player_name","qb_dropback","epa","cpoe","sack","pass_attempt"]
fr=[]
for y in range(2016,2027):
    f=f"{d}/pbp_{y}.csv.gz" if y<2026 else f"{d}/play_by_play_2026.csv.gz.t"
    fr.append(pd.read_csv(f,usecols=use,low_memory=False,compression="gzip"))
P=pd.concat(fr); P=P[(P.season_type=="REG")&(P.qb_dropback==1)&P.epa.notna()&P.passer_player_id.notna()].copy()
P["o"]=P.posteam+P.season.astype(str); P["df"]=P.defteam+P.season.astype(str)
cats=[pd.Categorical(P[c],categories=sorted(P[c].unique())) for c in ("passer_player_id","o","df")]
sc=[1,.35,.6]; X=sp.hstack([sp.csr_matrix((np.full(len(P),s),(np.arange(len(P)),c.codes)),shape=(len(P),len(c.categories))) for c,s in zip(cats,sc)]).tocsr()
LAM=300; HL=1.5; P["w"]=0.5**((2026-P.season)/HL); mu=np.average(P.epa,weights=P.w); r=Ridge(alpha=LAM,fit_intercept=False).fit(X,P.epa-mu,sample_weight=P.w.values)
q=pd.Series(r.coef_[:len(cats[0].categories)],index=cats[0].categories)
sig=P.epa.std()
g=P.groupby("passer_player_id")
T=pd.DataFrame({"name":g.passer_player_name.last(),"team":g.posteam.last(),"last":g.season.max(),"n":g.size(),"ne":g.w.sum(),
  "epa":g.epa.mean(),"cpoe":g.cpoe.mean(),"sack":g.sack.mean()})
T["rating"]=q; T["sd"]=sig/np.sqrt(T["ne"]+LAM)   # approximate posterior sd of true talent
cur=T[(T["last"]>=2025)&(T.n>=300)].copy()     # active, 300+ dropbacks since 2016
cur["pct"]=(cur.rating.rank(pct=True)*100).round(0)
cur["rank"]=cur.rating.rank(ascending=False).astype(int)
cur=cur.sort_values("rating",ascending=False)
rows=[dict(name=r["name"],team=r.team,dropbacks=int(r.n),rating=round(r.rating,3),lo=round(r.rating-1.28*r.sd,3),hi=round(r.rating+1.28*r.sd,3),
  pct=int(r.pct),rank=int(r["rank"]),raw_epa=round(r.epa,3),cpoe=round(r.cpoe,2),sack_pct=round(100*r.sack,1)) for _,r in cur.iterrows()]
json.dump({"unit":"EPA per dropback vs average QB, opponent- and team-adjusted","seasons":"2016-2026 reg season","shrink_K":LAM,"recency_half_life_seasons":HL,"qbs":rows},open(out,"w"),indent=1)
print(pd.DataFrame(rows).head(12)[["name","team","dropbacks","rating","lo","hi","raw_epa","cpoe"]].to_string())
print(pd.DataFrame(rows).tail(5)[["name","team","dropbacks","rating","lo","hi","raw_epa"]].to_string()); print(len(rows))

"""Does recency weighting (season half-life) improve out-of-sample QB prediction? Usage: python -I players/qb_recency.py <pbp dir>"""
import sys, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.linear_model import Ridge
d=sys.argv[1]
use=["season","season_type","posteam","defteam","passer_player_id","qb_dropback","epa"]
P=pd.concat([pd.read_csv(f"{d}/pbp_{y}.csv.gz",usecols=use,low_memory=False) for y in range(2016,2026)])
P=P[(P.season_type=="REG")&(P.qb_dropback==1)&P.epa.notna()&P.passer_player_id.notna()].copy()
P["o"]=P.posteam+P.season.astype(str); P["df"]=P.defteam+P.season.astype(str)
S=P.groupby(["passer_player_id","season"]).agg(n=("epa","size"),epa=("epa","mean")).reset_index()
def fit(T,lam,hl,t):
    cats=[pd.Categorical(T[c],categories=sorted(T[c].unique())) for c in ("passer_player_id","o","df")]
    X=sp.hstack([sp.csr_matrix((np.full(len(T),s),(np.arange(len(T)),c.codes)),shape=(len(T),len(c.categories))) for c,s in zip(cats,[1,.35,.6])]).tocsr()
    w=np.ones(len(T)) if hl is None else 0.5**((t-T.season.values)/hl)
    mu=np.average(T.epa,weights=w); r=Ridge(alpha=lam,fit_intercept=False).fit(X,T.epa-mu,sample_weight=w)
    return pd.Series(r.coef_[:len(cats[0].categories)],index=cats[0].categories),mu
res={}
for hl in (None,4,2.5,1.5):
  for lam in (150,300,600):
    se=0;n=0
    for t in range(2018,2025):
        tr=P[P.season<=t]; tg=S[(S.season==t+1)&(S.n>=200)]
        h=tr.groupby("passer_player_id").size(); tg=tg[tg.passer_player_id.map(h).fillna(0)>=150]
        q,mu=fit(tr,lam,hl,t); e=mu+tg.passer_player_id.map(q).fillna(0)
        se+=((tg.epa-e)**2).sum(); n+=len(tg)
    res[(hl,lam)]=se/n
for k,v in res.items(): print(k,round(v,5))

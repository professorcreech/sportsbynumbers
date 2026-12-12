"""NFL QB pilot: opponent/team-adjusted QB effect (ridge) vs shrunk raw EPA, tested out of sample.
Fit on seasons <= t, predict each QB's EPA/dropback in t+1. Usage: python -I players/qb_adjusted.py <pbp dir>"""
import sys, numpy as np, pandas as pd, scipy.sparse as sp
from sklearn.linear_model import Ridge
d=sys.argv[1]
use=["season","season_type","posteam","defteam","passer_player_id","qb_dropback","epa"]
P=pd.concat([pd.read_csv(f"{d}/pbp_{y}.csv.gz",usecols=use,low_memory=False) for y in range(2016,2026)])
P=P[(P.season_type=="REG")&(P.qb_dropback==1)&P.epa.notna()&P.passer_player_id.notna()].copy()
P["o"]=P.posteam+P.season.astype(str); P["df"]=P.defteam+P.season.astype(str)
def design(T, cols, sc):
    mats=[];keys=[]
    for c,s in zip(cols,sc):
        cat=T[c].astype("category") if False else pd.Categorical(T[c],categories=sorted(T[c].unique()))
        m=sp.csr_matrix((np.full(len(T),s),(np.arange(len(T)),cat.codes)),shape=(len(T),len(cat.categories)))
        mats.append(m);keys.append(list(cat.categories))
    return sp.hstack(mats).tocsr(),keys
def fit(T,lam_q,so=0.35,sd=0.6):
    X,keys=design(T,["passer_player_id","o","df"],[1.0,so,sd])
    mu=T.epa.mean(); r=Ridge(alpha=lam_q,fit_intercept=False).fit(X,T.epa-mu)
    nq=len(keys[0]); return dict(zip(keys[0],r.coef_[:nq])),mu
S=P.groupby(["passer_player_id","season"]).agg(n=("epa","size"),epa=("epa","mean")).reset_index()
print("test season  n_qb  MSE_mean  MSE_prevRawShrunk  MSE_ridge(lam)")
res={}
for t in range(2018,2025):
    tr=P[P.season<=t]; tgt=S[(S.season==t+1)&(S.n>=200)]
    # keep QBs with history
    hist=tr.groupby("passer_player_id").size()
    tgt=tgt[tgt.passer_player_id.map(hist).fillna(0)>=150]
    lg=tr.epa.mean()
    prev=S[(S.season==t)].set_index("passer_player_id")
    row={"n":len(tgt),"mean":((tgt.epa-lg)**2).mean()}
    # shrunk career raw
    c=tr.groupby("passer_player_id").epa.agg(["sum","size"])
    for K in (300,600):
        est=(c["sum"]+lg*K)/(c["size"]+K); row[f"raw{K}"]=((tgt.epa-tgt.passer_player_id.map(est))**2).mean()
    for lam in (300,600,1200):
        q,mu=fit(tr,lam); est=mu+tgt.passer_player_id.map(q); row[f"ridge{lam}"]=((tgt.epa-est)**2).mean()
    res[t+1]=row
R=pd.DataFrame(res).T; print(R.round(4)); 
w=R.n; print("\nweighted mean MSE"); print((R.drop(columns="n").mul(w,axis=0).sum()/w.sum()).round(5))

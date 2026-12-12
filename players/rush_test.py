"""Holdout: does designed-run efficiency persist for QBs and for WR/TE? python -m players.rush_test <dir>"""
import sys, numpy as np, pandas as pd
from players.engine import *
d = sys.argv[1]
cols = {"season","season_type","posteam","defteam","epa","qb_scramble","rush_attempt","rusher_player_id","sack"}
P = load_pbp(d, cols); P = P[P.epa.notna()]; PL = load_players(d)
P["o"] = P.posteam + P.season.astype(str); P["df"] = P.defteam + P.season.astype(str)
U = P[(P.rush_attempt == 1) & (P.qb_scramble == 0) & P.rusher_player_id.notna()].copy()
U["grp"] = U.rusher_player_id.map(PL.grp)
for g in ("QB", "WR"):
    df = U[U.grp.isin(["WR", "TE"] if g == "WR" else ["QB"])].reset_index(drop=True)
    season = df.season.values; y = df.epa.values
    def build(mask):
        s = df[mask]; pm, names = onehot(s.rusher_player_id.values)
        return [pm, onehot(s.o.values, .35)[0], onehot(s.df.values, .6)[0]], names
    print(g, len(df), holdout(season, y, None, build, (30, 100, 300, 1000, 5000), [2019, 2021, 2023, 2024], minn=(25 if g == "QB" else 8)), flush=True)

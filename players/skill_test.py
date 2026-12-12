"""Holdout tests + lambda choice for skill positions (receivers, rushers). python -I -m players.skill_test <pbp dir>"""
import sys, numpy as np, pandas as pd
from players.engine import *
d = sys.argv[1]
cols = {"game_id","season","season_type","posteam","defteam","play_type","epa","qb_dropback","qb_scramble","sack","pass_attempt","rush_attempt","passer_player_id","receiver_player_id","rusher_player_id"}
P = load_pbp(d, cols); P = P[P.epa.notna()]
PL = load_players(d)
P["o"] = P.posteam + P.season.astype(str); P["df"] = P.defteam + P.season.astype(str)

def mk(df, pid, ctx):
    season = df.season.values; y = df.epa.values
    def build(mask):
        s = df[mask]
        pm, names = onehot(s[pid].values)
        bl = [pm] + [onehot(s[c].fillna("none").values, sc)[0] for c, sc in ctx]
        return bl, names
    return season, y, build

# receivers: any targeted pass (receiver known)
R = P[(P.pass_attempt == 1) & P.receiver_player_id.notna() & (P.sack == 0)].copy().reset_index(drop=True)
R["grp"] = R.receiver_player_id.map(PL.grp)
R = R[R.grp.isin(["WR", "TE", "RB"])].reset_index(drop=True)
# rushers: designed runs by RB/FB
U = P[(P.rush_attempt == 1) & (P.qb_scramble == 0) & P.rusher_player_id.notna()].copy().reset_index(drop=True)
U["grp"] = U.rusher_player_id.map(PL.grp); U = U[U.grp == "RB"].reset_index(drop=True)
print("receiver rows", len(R), "rusher rows", len(U))
for name, df, pid, ctx, lams in (("receivers", R, "receiver_player_id", [("passer_player_id", .5), ("o", .35), ("df", .6)], (40, 100, 200)),
                                  ("rushers", U, "rusher_player_id", [("o", .35), ("df", .6)], (1500, 5000, 20000))):
    season, y, build = mk(df, pid, ctx)
    print(name, holdout(season, y, None, build, lams, [2019, 2021, 2023, 2024], minn=40), flush=True)

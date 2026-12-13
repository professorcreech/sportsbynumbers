"""College holdout: do QB/receiver/rusher effects persist season to season? python -m players.cfb_test <parquet dir>"""
import sys, glob, numpy as np, pandas as pd
from players.engine import *
d = sys.argv[1]; C = ["season","season_type","pos_team_id","def_pos_team_id","EPA","rush","pass","sack","passer_player_id","rusher_player_id","receiver_player_id","rusher_player_position"]
fr = [pd.read_parquet(f, columns=C) for f in sorted(glob.glob(f"{d}/espn_20*.parquet"))]
P = pd.concat(fr, ignore_index=True); P = P[(P.season_type == "regular") & P.EPA.notna() & P.pos_team_id.notna()].reset_index(drop=True)
P["o"] = P.pos_team_id.astype(int).astype(str) + P.season.astype(str); P["df"] = P.def_pos_team_id.astype(int).astype(str) + P.season.astype(str)
def run(name, df, pid, ctx, lams, minn):
    df = df.reset_index(drop=True); df["epa"] = df.EPA; df[pid] = df[pid].astype(int).astype(str)
    season = df.season.values; y = df.EPA.values
    def build(mask):
        s = df[mask]; pm, names = onehot(s[pid].values); return [pm] + [onehot(s[c].values, sc)[0] for c, sc in ctx], names
    print(name, len(df), holdout(season, y, None, build, lams, [2019, 2021, 2023, 2025], minn=minn), flush=True)
run("QB passing", P[(P["pass"] == True) & P.passer_player_id.notna()], "passer_player_id", [("o", .35), ("df", .6)], (150, 300, 600), 100)
run("receivers", P[(P["pass"] == True) & P.receiver_player_id.notna() & (P.sack == False)], "receiver_player_id", [("o", .35), ("df", .6)], (60, 150, 400), 30)
run("QB rushing", P[(P.rush == True) & (P.rusher_player_position == "QB") & P.rusher_player_id.notna()], "rusher_player_id", [("o", .35), ("df", .6)], (30, 150, 600), 25)
run("RB rushing", P[(P.rush == True) & P.rusher_player_position.isin(["RB", "FB"]) & P.rusher_player_id.notna()], "rusher_player_id", [("o", .35), ("df", .6)], (300, 1500, 6000), 40)

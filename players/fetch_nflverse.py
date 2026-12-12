"""Download nflverse play-by-play to a cache directory. Finished seasons are kept; the last two are refreshed.
Usage: python -m players.fetch_nflverse <dir> [first_year]"""
import sys, time, datetime, pathlib, urllib.request
URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{y}.csv.gz"
PART = "https://github.com/nflverse/nflverse-data/releases/download/pbp_participation/pbp_participation_{y}.csv"
PLAYERS = "https://github.com/nflverse/nflverse-data/releases/download/players/players.csv"
def main(d, first=2016):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True)
    now = datetime.date.today(); cur = now.year if now.month >= 3 else now.year - 1
    for y in range(first, cur + 1):
        f = d / f"pbp_{y}.csv.gz"
        if f.exists() and y < cur - 0:   # finished season already cached
            continue
        for k in range(3):
            try:
                urllib.request.urlretrieve(URL.format(y=y), f.with_suffix(".tmp")); f.with_suffix(".tmp").replace(f); print("got", y); break
            except Exception as e:
                print("retry", y, e); time.sleep(5)
def participation(d, first=2016):
    """Who was on the field, per play. Finished seasons are cached; the current one is tried each run (it can be missing)."""
    d = pathlib.Path(d); now = datetime.date.today(); cur = now.year if now.month >= 3 else now.year - 1
    for y in range(first, cur + 1):
        f = d / f"part_{y}.csv"
        if f.exists() and f.stat().st_size > 1000 and y < cur: continue
        try:
            urllib.request.urlretrieve(PART.format(y=y), f.with_suffix(".tmp"))
            if f.with_suffix(".tmp").stat().st_size > 1000: f.with_suffix(".tmp").replace(f); print("got participation", y)
            else: f.with_suffix(".tmp").unlink(); print("participation not published yet for", y)
        except Exception as e:
            print("participation", y, "unavailable:", e)
    try: urllib.request.urlretrieve(PLAYERS, d / "players.csv"); print("got players")
    except Exception as e: print("players.csv failed", e)

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2016); participation(sys.argv[1])

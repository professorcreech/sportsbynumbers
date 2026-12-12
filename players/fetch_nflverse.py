"""Download nflverse play-by-play to a cache directory. Finished seasons are kept; the last two are refreshed.
Usage: python -m players.fetch_nflverse <dir> [first_year]"""
import sys, time, datetime, pathlib, urllib.request
URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{y}.csv.gz"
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
if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2016)

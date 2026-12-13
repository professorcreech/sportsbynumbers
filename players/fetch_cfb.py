"""Download ESPN college play-by-play (sportsdataverse releases) to a cache dir; finished seasons are kept, the current one refreshed.
python -m players.fetch_cfb <dir> [first_year]"""
import sys, time, datetime, pathlib, urllib.request
URL = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_cfb_pbp/play_by_play_{y}.parquet"
def main(d, first=2016):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True); now = datetime.date.today(); cur = now.year if now.month >= 8 else now.year - 1
    for y in range(first, cur + 1):
        f = d / f"espn_{y}.parquet"
        if f.exists() and f.stat().st_size > 1000 and y < cur: continue
        for k in range(3):
            try:
                urllib.request.urlretrieve(URL.format(y=y), f.with_suffix(".tmp")); f.with_suffix(".tmp").replace(f); print("got", y); break
            except Exception as e:
                print("retry", y, e); time.sleep(5)
if __name__ == "__main__": main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2016)

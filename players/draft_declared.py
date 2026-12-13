"""Pull ESPN's NFL draft prospect list for the upcoming draft (declared underclassmen and seniors appear once ESPN publishes it).
Writes data/draft/espn_prospects.csv (player_id = ESPN college athlete id, which matches our college player ids).
python -m players.draft_declared [draft_year]"""
import sys, csv, json, datetime, pathlib, concurrent.futures as cf, urllib.request
BASE = "https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/seasons/{y}/draft/athletes?limit=300&page={p}"
OUT = pathlib.Path("data/draft/espn_prospects.csv")
def get_json(url):
    req = urllib.request.Request(url.replace("http://", "https://"), headers={"User-Agent": "sportsbynumbers/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
def tail_id(ref): return str(ref).split("?")[0].rstrip("/").split("/")[-1]
def fetch(year, get=get_json, workers=16):
    refs, p = [], 1
    while True:
        j = get(BASE.format(y=year, p=p)); refs += [i["$ref"] for i in j.get("items", [])]
        if p >= j.get("pageCount", 1): break
        p += 1
    def one(ref):
        try:
            j = get(ref); a = (j.get("athlete") or {}).get("$ref"); t = (j.get("team") or {}).get("$ref"); pos = j.get("position") or {}
            return dict(player_id=tail_id(a) if a else "", name=j.get("fullName", ""), college_team_id=tail_id(t) if t else "", pos=pos.get("abbreviation", ""), height=j.get("height", ""), weight=j.get("weight", ""))
        except Exception: return None
    with cf.ThreadPoolExecutor(workers) as ex: rows = [r for r in ex.map(one, refs) if r and r["player_id"]]
    return rows
def main(year=None):
    today = datetime.date.today(); year = year or (today.year + (1 if today.month >= 6 else 0))
    rows = fetch(year)
    if not rows: print("ESPN has no prospect list for", year, "yet; keeping the existing file"); return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) + ["fetched"]); w.writeheader()
        for r in rows: w.writerow(dict(r, fetched=today.isoformat()))
    print("wrote", len(rows), "prospects for", year)
if __name__ == "__main__":
    try: main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
    except Exception as e: print("prospect fetch failed:", e)

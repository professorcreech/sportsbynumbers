"""Athletics budgets from the U.S. Dept. of Education's Equity in Athletics Disclosure Act (EADA) data.

  python tools/eada.py fetch   # download the newest EADA file, keep Division I rows -> data/spending/eada_<year>.csv
  python tools/eada.py build   # match schools to our teams -> site/<football|basketball>/data/spending.json

This is what a school reports SPENDING on a program. It is not what athletes are paid (that is not public school by school).
"""
import io, json, re, sys, unicodedata, urllib.parse, urllib.request, zipfile, difflib
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "spending"
BASE = "https://ope.ed.gov/athletics/api/dataFiles"
UA = {"User-Agent": "Mozilla/5.0 (sportsbynumbers; +https://professorcreech.github.io/sportsbynumbers/)"}
D1 = ("NCAA Division I-FBS", "NCAA Division I-FCS", "NCAA Division I without football")


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def newest():
    lst = json.loads(get(BASE + "/fileList"))
    best = None
    for f in lst:
        m = re.match(r"^EADA (\d{4})-(\d{4})\.zip$", f["FileName"])
        if m and (best is None or int(m.group(2)) > best[0]):
            best = (int(m.group(2)), f["FileName"])
    return best


def fetch():
    end, fn = newest()
    label = f"{end - 1}-{str(end)[2:]}"
    print("newest EADA file:", fn, "->", label)
    raw = None
    for name in (fn.replace(" ", "_"), fn):
        try:
            raw = get(BASE + "/file?fileName=" + urllib.parse.quote(name)); break
        except Exception as e:
            print("download failed for", name, e)
    z = zipfile.ZipFile(io.BytesIO(raw))
    sc = pd.read_excel(io.BytesIO(z.read("schools.xlsx")))
    il = pd.read_excel(io.BytesIO(z.read("instLevel.xlsx")))
    print("Sports values:", sorted(sc["Sports"].dropna().astype(str).unique())[:60])
    sc = sc[sc.classification_name.isin(D1)].copy()
    sc["sp"] = sc["Sports"].astype(str).str.strip().str.lower()

    def part(sport, p):
        d = sc[sc.sp == sport].drop_duplicates("unitid").set_index("unitid")
        return pd.DataFrame({p + "_partic": d.PARTIC_MEN, p + "_exp": d.EXP_MEN, p + "_rev": d.REV_MEN})

    il = il[il.classification_name.isin(D1)].set_index("unitid")
    base = pd.DataFrame({
        "name": il.institution_name, "state": il.state_cd, "cls": il.classification_name,
        "dept_exp": il.GRND_TOTAL_EXPENSE, "dept_rev": il.GRND_TOTAL_REVENUE,
    })
    df = base.join(part("football", "fb")).join(part("basketball", "bb")).reset_index()
    df.insert(0, "year", label)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("eada_*.csv"):
        old.unlink()
    df.to_csv(OUT / f"eada_{label}.csv", index=False)
    print(len(df), "Division I schools;", df.fb_exp.notna().sum(), "with football;", df.bb_exp.notna().sum(), "with men's basketball")


# ---- matching EADA schools to our (ESPN) teams -------------------------------------------------
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s.replace("'", ""))
    return re.sub(r"\s+", " ", s).strip()


def ekeys(name):
    """Candidate lookup keys for an EADA institution name."""
    n = re.sub(r"^the ", "", name.strip(), flags=re.I)
    parts = [n] + [p for p in re.split(r"\s*[-–]\s*", n) if p and p != n]
    out = []
    for p in parts:
        q = norm(p)
        q = re.sub(r"^university of ", "", q)
        q = re.sub(r"\buniversity\b", "", q)
        q = re.sub(r"\bcollege of\b", "", q)
        q = re.sub(r" at ", " ", " " + q + " ")
        q = re.sub(r"\s+", " ", q).strip()
        out.append(q)
        out.append(q.replace(" state", " st"))
    return [k for k in dict.fromkeys(out) if k]


# EADA name (normalized, exact) -> ESPN short name, for schools whose names don't line up on their own.
OVERRIDES = {
    "university of miami": "Miami", "miami university": "Miami (OH)", "miami university oxford": "Miami (OH)",
    "louisiana state university and agricultural and mechanical college": "LSU",
    "university of california los angeles": "UCLA", "university of california berkeley": "California",
    "university of california san diego": "UC San Diego", "university of california davis": "UC Davis",
    "university of california irvine": "UC Irvine", "university of california santa barbara": "UC Santa Barbara",
    "university of california riverside": "UC Riverside",
    "texas a and m university college station": "Texas A&M", "texas a and m university": "Texas A&M",
    "university of texas at austin": "Texas", "the university of texas at austin": "Texas",
    "virginia polytechnic institute and state university": "Virginia Tech",
    "brigham young university": "BYU", "university of southern california": "USC",
    "university of central florida": "UCF", "university of nevada las vegas": "UNLV",
    "university of alabama at birmingham": "UAB", "university of texas at el paso": "UTEP",
    "university of texas at san antonio": "UTSA", "university of texas at arlington": "UT Arlington",
    "the university of texas rio grande valley": "UT Rio Grande Valley", "university of texas rio grande valley": "UT Rio Grande Valley",
    "the university of tennessee at martin": "UT Martin", "university of tennessee at martin": "UT Martin",
    "university of tennessee knoxville": "Tennessee", "university of tennessee": "Tennessee",
    "university of north carolina at chapel hill": "North Carolina", "university of north carolina chapel hill": "North Carolina",
    "north carolina state university": "NC State", "north carolina state university at raleigh": "NC State",
    "university of north carolina at charlotte": "Charlotte", "university of north carolina charlotte": "Charlotte",
    "university of north carolina at greensboro": "UNC Greensboro", "university of north carolina wilmington": "UNC Wilmington",
    "university of north carolina at asheville": "UNC Asheville", "university of massachusetts amherst": "UMass",
    "university of maryland college park": "Maryland", "university of maryland baltimore county": "UMBC",
    "university of maryland eastern shore": "Maryland Eastern Shore", "university of south carolina columbia": "South Carolina",
    "university of south florida main campus": "South Florida", "university of connecticut": "UConn",
    "university of illinois urbana champaign": "Illinois", "university of illinois at chicago": "UIC",
    "university of missouri columbia": "Missouri", "university of missouri kansas city": "Kansas City",
    "university of nebraska lincoln": "Nebraska", "university of nebraska omaha": "Omaha",
    "pennsylvania state university main campus": "Penn State", "ohio state university main campus": "Ohio State",
    "the ohio state university": "Ohio State", "rutgers university new brunswick": "Rutgers",
    "university of wisconsin madison": "Wisconsin", "university of wisconsin milwaukee": "Milwaukee",
    "university of minnesota twin cities": "Minnesota", "university at buffalo": "Buffalo",
    "state university of new york at binghamton": "Binghamton", "university at albany": "Albany",
    "stony brook university": "Stony Brook", "long island university": "LIU",
    "southern methodist university": "SMU", "texas christian university": "TCU",
    "florida international university": "FIU", "florida atlantic university": "Florida Atlantic",
    "georgia institute of technology main campus": "Georgia Tech", "georgia institute of technology": "Georgia Tech",
    "massachusetts institute of technology": "MIT", "mississippi state university": "Mississippi State",
    "university of mississippi": "Ole Miss", "university of louisiana at lafayette": "Louisiana",
    "university of louisiana at monroe": "UL Monroe", "louisiana tech university": "Louisiana Tech",
    "texas a and m university commerce": "East Texas A&M", "texas a and m university corpus christi": "Texas A&M-Corpus Christi",
    "william and mary": "William & Mary", "college of william and mary": "William & Mary",
    "saint johns university": "St. John's", "st johns university": "St. John's", "saint marys college of california": "Saint Mary's",
    "saint josephs university": "Saint Joseph's", "saint louis university": "Saint Louis", "saint peters university": "Saint Peter's",
    "loyola university chicago": "Loyola Chicago", "loyola marymount university": "Loyola Marymount",
    "loyola university maryland": "Loyola Maryland", "university of the pacific": "Pacific",
    "college of charleston": "Charleston", "the citadel": "The Citadel", "the military college of south carolina": "The Citadel",
    "united states military academy": "Army", "united states naval academy": "Navy", "united states air force academy": "Air Force",
    "university of hawaii at manoa": "Hawai'i", "university of hawaii manoa": "Hawai'i",
    "san jose state university": "San José State", "university of illinois chicago": "UIC",
    "university of arkansas": "Arkansas", "university of arkansas at pine bluff": "Arkansas-Pine Bluff",
    "university of arkansas little rock": "Little Rock", "university of tennessee chattanooga": "Chattanooga",
    "university of nevada reno": "Nevada", "university of nevada": "Nevada", "university of texas at arlington": "UT Arlington",
    "university of colorado boulder": "Colorado", "university of massachusetts lowell": "UMass Lowell",
    "university of north carolina at wilmington": "UNC Wilmington", "university of southern mississippi": "Southern Miss",
    "university of toledo": "Toledo", "northern illinois university": "Northern Illinois", "western michigan university": "Western Michigan",
    "university of detroit mercy": "Detroit Mercy", "university of north dakota": "North Dakota", "university of memphis": "Memphis",
    "ball state university": "Ball State", "bowling green state university": "Bowling Green", "kent state university": "Kent State",
    "oklahoma state university main campus": "Oklahoma State", "kansas state university": "Kansas State",
}


def build():
    csvs = sorted(OUT.glob("eada_*.csv"))
    if not csvs:
        sys.exit("run fetch first")
    df = pd.read_csv(csvs[-1])
    year = str(df.year.iloc[0])
    ov = {k: norm(v) for k, v in OVERRIDES.items()}
    for lg, sport, col in (("football", "fb", "football"), ("basketball", "bb", "mens basketball")):
        teams = json.loads((ROOT / "site" / lg / "data" / "teams.json").read_text())
        keymap = {}
        for t in teams:
            ks = {norm(t["short"]), norm(t.get("abbr") or "")}
            toks = norm(t["name"]).split()
            for cut in (1, 2):
                if len(toks) > cut:
                    ks.add(" ".join(toks[:-cut]))
            for k in ks:
                if k:
                    keymap.setdefault(k, set()).add(t["id"])
        short2id = {norm(t["short"]): t["id"] for t in teams}
        byid = {t["id"]: t for t in teams}
        sub = df[df[sport + "_exp"].notna() & (df[sport + "_exp"] > 0)]
        out, used, miss = {}, {}, []
        for _, r in sub.iterrows():
            raw = re.sub(r"^the ", "", str(r["name"]).strip(), flags=re.I)
            tid = None
            why = ""
            k = norm(raw)
            if k in ov:
                tid, why = short2id.get(ov[k]), "override"
            if tid is None:
                for kk in ekeys(r["name"]):
                    ids = keymap.get(kk)
                    if ids and len(ids) == 1:
                        tid, why = next(iter(ids)), "exact"; break
            if tid is None:
                cands = [norm(t["short"]) for t in teams]
                best = max(((difflib.SequenceMatcher(None, ekeys(r["name"])[0], c).ratio(), c) for c in cands), default=(0, ""))
                if best[0] >= 0.93:
                    tid, why = short2id[best[1]], f"fuzzy {best[0]:.2f}"
            if tid is None or tid in used:
                miss.append(f"{r['name']} ({r['state']}) {'DUP of ' + used[tid] if tid in used else ''}")
                continue
            used[tid] = r["name"]
            out[tid] = {"inst": r["name"], "exp": int(r[sport + "_exp"]), "rev": None if pd.isna(r[sport + "_rev"]) else int(r[sport + "_rev"]),
                        "n": None if pd.isna(r[sport + "_partic"]) else int(r[sport + "_partic"]),
                        "dept_exp": None if pd.isna(r["dept_exp"]) else int(r["dept_exp"]),
                        "dept_rev": None if pd.isna(r["dept_rev"]) else int(r["dept_rev"])}
            if why != "exact":
                print(f"  [{lg}] {r['name']} -> {byid[tid]['short']}  ({why})")
        print(f"[{lg}] matched {len(out)} of {len(sub)} Division I schools with a {col} program; {len(teams)} of our teams")
        for m in miss:
            print("   UNMATCHED:", m)
        (OUT / f"unmatched_{lg}.txt").write_text("\n".join(miss) + "\n")
        ours = [t for t in teams if t["id"] not in out and (lg == "basketball" or t.get("div") == "FBS")]
        print(f"[{lg}] our teams with no budget row ({len(ours)}):", ", ".join(t["short"] for t in ours[:80]))
        doc = {"year": year, "source": "U.S. Department of Education, Equity in Athletics Disclosure Act (EADA) survey",
               "program": "Football" if lg == "football" else "Men's basketball", "teams": out}
        (ROOT / "site" / lg / "data" / "spending.json").write_text(json.dumps(doc, separators=(",", ":")))


if __name__ == "__main__":
    {"fetch": fetch, "build": build}[sys.argv[1]]()

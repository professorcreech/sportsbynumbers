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


def fetch():
    raw, label = None, None
    for end in range(2028, 2016, -1):            # newest academic year that the Department has posted
        fn = f"EADA_{end - 1}-{end}.zip"
        try:
            raw = get(BASE + "/file?fileName=" + fn)
            label = f"{end - 1}-{str(end)[2:]}"
            print("downloaded", fn); break
        except Exception as e:
            print("not available:", fn, e)
    if raw is None:
        sys.exit("no EADA file found")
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
    parts = [n]
    if "-" in n:                      # "Indiana University-Bloomington": the part before the hyphen is the school only for a main campus
        head, tail = n.split("-", 1)
        if re.search(r"main campus|campus|ann arbor|bloomington|college station|norman|seattle|columbus|at kent|lincoln|amherst|madison|knoxville|charlottesville|new brunswick|chapel hill|boulder|urbana", tail, re.I):
            parts.append(head)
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


# EADA name -> our short name, for the rest (both leagues; a short that a league lacks is ignored).
MORE = [
 ("Arizona State University Campus Immersion","Arizona St"),("California Polytechnic State University-San Luis Obispo","Cal Poly"),
 ("California State University-Fresno","Fresno St"),("California State University-Sacramento","Sacramento St"),
 ("California State University-Bakersfield","Bakersfield"),("California State University-Fullerton","Fullerton"),
 ("California State University-Northridge","CSU Northridge"),("University of California-Santa Barbara","UC Santa Barbara"),
 ("Colorado State University-Fort Collins","Colorado St"),("Central Connecticut State University","C Connecticut"),
 ("Florida Agricultural and Mechanical University","Florida A&M"),("Southern Illinois University-Carbondale","S Illinois"),
 ("Southern Illinois University Edwardsville","SIUE"),("Indiana University-Bloomington","Indiana"),("Indiana University-Indianapolis","IU Indy"),
 ("Grambling State University","Grambling"),("McNeese State University","McNeese"),("Nicholls State University","Nicholls"),
 ("Northwestern State University of Louisiana","N'Western St"),("Southeastern Louisiana University","SE Louisiana"),
 ("Southern University and A & M College","Southern"),("Tulane University of Louisiana","Tulane"),("College of the Holy Cross","Holy Cross"),
 ("Merrimack College","Merrimack"),("Stonehill College","Stonehill"),("University of Michigan-Ann Arbor","Michigan"),
 ("Missouri State University-Springfield","Missouri St"),("Dartmouth College","Dartmouth"),("University of New Mexico-Main Campus","New Mexico"),
 ("Columbia University in the City of New York","Columbia"),("University at Albany","UAlbany"),("Wagner College","Wagner"),
 ("Appalachian State University","App State"),("Davidson College","Davidson"),("North Carolina A & T State University","NC A&T"),
 ("University of Akron Main Campus","Akron"),("Bowling Green State University-Main Campus","Bowling Green"),("Kent State University at Kent","Kent State"),
 ("Ohio University-Main Campus","Ohio"),("University of Oklahoma-Norman Campus","Oklahoma"),("Lafayette College","Lafayette"),
 ("Citadel Military College of South Carolina","The Citadel"),("Wofford College","Wofford"),("Austin Peay State University","Austin Peay"),
 ("Middle Tennessee State University","MTSU"),("The University of Tennessee-Martin","UT Martin"),("Tennessee Technological University","Tennessee Tech"),
 ("University of the Incarnate Word","Incarnate Word"),("Sam Houston State University","Sam Houston"),("Stephen F Austin State University","SF Austin"),
 ("University of Virginia-Main Campus","Virginia"),("University of Washington-Seattle Campus","Washington"),
 ("University of Arkansas at Little Rock","Little Rock"),("Boston University","Boston U"),("Siena College","Siena"),("Le Moyne College","Le Moyne"),
 ("Queens University of Charlotte","Queens"),("University of North Carolina Asheville","UNC Asheville"),("Providence College","Providence"),
 ("University of Nebraska at Omaha","Omaha"),("St. John's University-New York","St John's"),("Saint Joseph's University - Philadelphia","Saint Joseph's"),
 ("The University of Texas Rio Grande Valley","UT Rio Grande"),("Virginia Commonwealth University","VCU"),("University of Wisconsin-Green Bay","Green Bay"),
 ("University of Wisconsin-Milwaukee","Milwaukee"),("Virginia Military Institute","VMI"),("University of New Orleans","New Orleans"),
 ("University of New Orleans","LSU N Orleans"),("University of California-Santa Barbara","Santa Barbara"),("New Jersey Institute of Technology","NJIT"),("California State University-Long Beach","Long Beach St"),
]
OVERRIDES.update({re.sub(r"^the ", "", norm(a)): b for a, b in MORE})


def build():
    csvs = sorted(OUT.glob("eada_*.csv"))
    if not csvs:
        sys.exit("run fetch first")
    df = pd.read_csv(csvs[-1])
    year = str(df.year.iloc[0])
    ov = {re.sub(r"^the ", "", k): norm(v) for k, v in OVERRIDES.items()}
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
                for j, kk in enumerate(ekeys(r["name"])):
                    ids = keymap.get(kk)
                    if ids and len(ids) == 1:
                        tid, why = next(iter(ids)), "exact" if j < 2 else "part"; break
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
        print(f"[{lg}] our teams with no budget row ({len(ours)}):", " | ".join(t["short"] for t in ours))
        doc = {"year": year, "source": "U.S. Department of Education, Equity in Athletics Disclosure Act (EADA) survey",
               "program": "Football" if lg == "football" else "Men's basketball", "teams": out}
        (ROOT / "site" / lg / "data" / "spending.json").write_text(json.dumps(doc, separators=(",", ":")))


if __name__ == "__main__":
    {"fetch": fetch, "build": build}[sys.argv[1]]()

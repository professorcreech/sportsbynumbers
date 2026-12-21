"""One-off probe: find and describe the EADA bulk download (run on the Actions runner)."""
import io, json, sys, zipfile, urllib.request

BASE = "https://ope.ed.gov/athletics/api/dataFiles"
UA = {"User-Agent": "Mozilla/5.0 (sportsbynumbers probe)"}

def get(url, n=None):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=90) as r:
        print("GET", url, r.status, r.headers.get("content-type"), flush=True)
        return r.read()

for u in (f"{BASE}/fileList", f"{BASE}/fileList?surveyYear=2025"):
    try:
        b = get(u)
        print(b[:3000].decode("utf8", "replace"))
    except Exception as e:
        print("ERR", u, e)

for y in ("2024-2025", "2025-2026", "2023-2024"):
    u = f"{BASE}/file?fileName=EADA_{y}.zip"
    try:
        b = get(u)
        z = zipfile.ZipFile(io.BytesIO(b))
        print("ZIP", y, len(b), "bytes")
        for i in z.infolist():
            print("  ", i.filename, i.file_size)
        open(f"/tmp/EADA_{y}.zip", "wb").write(b)
    except Exception as e:
        print("ERR", u, e)

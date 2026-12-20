"""Download the latest 10-Q/10-K XBRL instance for each BDC in FUNDS.
SEC fair-access: declared User-Agent, <10 requests/second."""
import json, os, time, urllib.request, pathlib, sys

UA = os.environ.get("SEC_UA", "").strip()  # "Name email": SEC requires a declared contact. Set as GitHub secret SEC_UA.
ROOT = pathlib.Path(__file__).parent
RAW = ROOT / "raw"; RAW.mkdir(exist_ok=True)

FUNDS = [
    # id, cik, name, manager, type
    ("ARCC", 1287750, "Ares Capital", "Ares", "listed"),
    ("OBDC", 1655888, "Blue Owl Capital Corp", "Blue Owl", "listed"),
    ("BXSL", 1736035, "Blackstone Secured Lending", "Blackstone", "listed"),
    ("FSK", 1422183, "FS KKR Capital", "KKR / FS", "listed"),
    ("GBDC", 1476765, "Golub Capital BDC", "Golub", "listed"),
    ("TCPC", 1370755, "BlackRock TCP Capital", "BlackRock", "listed"),
    ("GSBD", 1572694, "Goldman Sachs BDC", "Goldman Sachs", "listed"),
    ("MSDL", 1782524, "Morgan Stanley Direct Lending", "Morgan Stanley", "listed"),
    ("OCSL", 1414932, "Oaktree Specialty Lending", "Oaktree", "listed"),
    ("TSLX", 1508655, "Sixth Street Specialty Lending", "Sixth Street", "listed"),
    ("NMFC", 1496099, "New Mountain Finance", "New Mountain", "listed"),
    ("CGBD", 1544206, "Carlyle Secured Lending", "Carlyle", "listed"),
    ("BBDC", 1379785, "Barings BDC", "Barings", "listed"),
    ("MFIC", 1278752, "MidCap Financial", "Apollo", "listed"),
    ("OTF", 1747777, "Blue Owl Technology Finance", "Blue Owl", "listed"),
    ("BCRED", 1803498, "Blackstone Private Credit Fund", "Blackstone", "non-traded"),
    ("ADS", 1837532, "Apollo Debt Solutions BDC", "Apollo", "non-traded"),
    ("HLEND", 1838126, "HPS Corporate Lending Fund", "BlackRock / HPS", "non-traded"),
    ("OCIC", 1812554, "Blue Owl Credit Income Corp", "Blue Owl", "non-traded"),
    ("OTIC", 1869453, "Blue Owl Technology Income Corp", "Blue Owl", "non-traded"),
    ("ASIF", 1918712, "Ares Strategic Income Fund", "Ares", "non-traded"),
    ("NHPIF", 1851322, "North Haven Private Income Fund", "Morgan Stanley", "non-traded"),
    ("BDEBT", 1902649, "BlackRock Private Credit Fund", "BlackRock", "non-traded"),
    ("GCRED", 1930087, "Golub Capital Private Credit Fund", "Golub", "non-traded"),
    ("KFIT", 1930679, "KKR FS Income Trust", "KKR / FS", "non-traded"),
    ("OSCF", 1872371, "Oaktree Strategic Credit Fund", "Oaktree", "non-traded"),
]

def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            time.sleep(0.15)
            return data if binary else data.decode("utf-8", "replace")
        except Exception as e:
            print("  retry", url, e, file=sys.stderr); time.sleep(2 + attempt * 3)
    raise RuntimeError(url)

def latest_filing(cik):
    sub = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    r = sub["filings"]["recent"]
    for i, f in enumerate(r["form"]):
        if f in ("10-Q", "10-K"):
            return {"form": f, "period": r["reportDate"][i], "filed": r["filingDate"][i],
                    "acc": r["accessionNumber"][i], "primary": r["primaryDocument"][i]}

def main(only=None):
    if not UA or "@" not in UA:
        sys.exit("Set the SEC_UA environment variable to 'Name email' (SEC fair-access rule).")
    manifest = {}
    mpath = ROOT / "manifest.json"
    if mpath.exists(): manifest = json.loads(mpath.read_text())
    for fid, cik, name, mgr, typ in FUNDS:
        if only and fid not in only: continue
        f = latest_filing(cik)
        acc = f["acc"].replace("-", "")
        out = RAW / f"{fid}_{f['period']}.xml"
        if not out.exists():
            idx = json.loads(get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/index.json"))
            inst = [it["name"] for it in idx["directory"]["item"] if it["name"].endswith("_htm.xml")]
            if not inst:
                print(fid, "no XBRL instance", f); continue
            out.write_bytes(get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{inst[0]}", binary=True))
        f.update({"id": fid, "cik": cik, "name": name, "manager": mgr, "type": typ, "file": out.name,
                  "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{f['primary']}"})
        manifest[fid] = f
        print(fid, f["form"], f["period"], f["filed"], out.stat().st_size // 1024, "KB")
    # keep only funds that have filed for the latest period (others are still on the previous quarter)
    latest = max(m["period"] for m in manifest.values())
    late = sorted(k for k, m in manifest.items() if m["period"] != latest)
    if late:
        print("Not yet filed for", latest, "-> excluded:", ", ".join(late))
    manifest = {k: m for k, m in manifest.items() if m["period"] == latest}
    mpath.write_text(json.dumps(manifest, indent=1))

if __name__ == "__main__":
    main(sys.argv[1:] or None)

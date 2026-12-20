"""Export the site subset of the loan-tape analysis to ../data/loantape.json."""
import json, pathlib
ROOT = pathlib.Path(__file__).parent
a = json.load(open(ROOT / "analysis.json")); man = json.load(open(ROOT / "manifest.json"))
def hs(hl, n=12): return [{"f": h["fund"], "m": h["mark"], "p": h["par_m"], "na": h["na"], "d": h.get("lien_disclosed", True)} for h in hl[:n]]
F = a["funds"]
def validation_rows():
    vp = ROOT.parent / "data" / "loantape_validation.json"
    if not vp.exists(): return []
    v = json.load(open(vp))
    if v.get("period") != a["summary"]["period"]:
        print("validation figures are for", v.get("period"), "- not shown until updated for", a["summary"]["period"])
        return []
    return [[r["fund"], r["measure"], r["published"], F[r["fund"]][r["metric"]]] for r in v["rows"] if r["fund"] in F]
out = {"summary": a["summary"],
 "funds": [{k: f[k] for k in ("id","name","manager","type","debt_fv_bn","positions","wavg_mark","below90","below80","pik","pik_at_par","na_cost","na_fv","vs_peers","shared_n","stressed_pct","lien_disclosed","url")} for f in F.values()],
 "dispersion": [{"issuer": d["issuer"], "gap": d["gap"], "hi": d["hi"], "lo": d["lo"], "n": d["n_mgr"], "par": d["par_m"], "all": d["all_disclosed"], "h": hs(d["holders"])} for d in a["dispersion"][:30]],
 "nad": [{"issuer": d["issuer"], "h": hs(d["holders"])} for d in a["nonaccrual_disagree"]],
 "stressed": [{"issuer": s["issuer"], "lo": s["lo"], "hi": s["hi"], "nf": s["n_funds"], "nm": s["n_mgr"], "par": s["par_m"], "na": s["na"], "h": hs(s["holders"], 10)} for s in a["stressed"][:25]],
 "filings": [{"id": m["id"], "name": m["name"], "url": m["url"], "filed": m["filed"]} for m in man.values()],
 "validation": validation_rows()}
json.dump(out, open(ROOT.parent / "data" / "loantape.json", "w"), indent=0)
print("wrote data/loantape.json")

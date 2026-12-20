#!/usr/bin/env python3
"""Build The 5% Gate from data/*.json + src/*.

Outputs:
  dist/the-5pct-gate.html        standalone page (open in any browser, email, host anywhere)
  dist/artifact.html             same page without <html>/<head>/<body> wrapper (for claude.ai Artifact publish)
  docs/index.html                the public site (GitHub Pages serves the docs/ folder)

Usage: python3 build.py            (prints the computed stress index and checks)
"""
import json, pathlib, re, sys

ROOT = pathlib.Path(__file__).parent
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))
site, funds, events = load("data/site.json"), load("data/funds.json"), load("data/events.json")
loantape = load("data/loantape.json") if (ROOT / "data/loantape.json").exists() else None

# ---------- panel averages from the fund tracker ----------
panel_funds = [f for f in funds["funds"] if f.get("panel")]
PANEL_N = len(panel_funds)
panel = []
for q in ["Q1 2026", "Q2 2026", "Q3 2026", "Q4 2026", "Q1 2027", "Q2 2027", "Q3 2027", "Q4 2027"]:
    vals = [f["q"][q] for f in panel_funds if q in f["q"] and f["q"][q].get("req") is not None]
    if not vals:
        continue
    avg = sum(v["req"] for v in vals) / len(vals)
    prorating = sum(1 for v in vals if v["status"] in ("capped", "halted")) / len(vals) * 100
    panel.append({"q": q, "avg": round(avg, 2), "gate": round(prorating, 1), "n": len(vals)})
panel_by_q = {p["q"]: p for p in panel}

# ---------- stress index ----------
comps = site["index"]["components"]
def score(c, x):
    v = (x - c["lo"]) / (c["hi"] - c["lo"]) * 100
    return max(0.0, min(100.0, v))

def compute(comps_):
    hist = []
    for row in site["index"]["history"]:
        raw = {}
        for c in comps_:
            v = row[c["key"]]
            if v == "panel":
                p = panel_by_q[row["q"]]
                v = p["avg"] if c["key"] == "A" else p["gate"]
            raw[c["key"]] = v
        sc = {c["key"]: score(c, raw[c["key"]]) for c in comps_}
        con = {c["key"]: sc[c["key"]] * c["weight"] for c in comps_}
        hist.append({"q": row["q"], "raw": raw, "score": sc, "contrib": con,
                     "total": sum(con.values()), "flags": row.get("flags", {}),
                     "provisional": row.get("provisional", False)})
    return hist

history = compute(comps)
assert abs(sum(c["weight"] for c in comps) - 1) < 1e-9, "weights must sum to 1"

# sensitivity: move each anchor by +/-20% of its value, report range of the latest reading
latest = history[-1]["total"]
sens = []
for i, c in enumerate(comps):
    for key in ("lo", "hi"):
        for f in (0.8, 1.2):
            alt = [dict(x) for x in comps]
            alt[i][key] = c[key] * f if c[key] else (c["hi"] * 0.2 if f > 1 else 0)
            if alt[i]["hi"] <= alt[i]["lo"]:
                continue
            sens.append(compute(alt)[-1]["total"] - latest)

computed = {"panel": panel, "history": history, "latest": history[-1],
            "sensitivity": [round(min(sens), 1), round(max(sens), 1)]}

# ---------- checks ----------
dates = [e["date"] for e in events["events"]]
for e in events["events"]:
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", e["date"]), e
    assert e["cat"] in events["categories"], e
    assert e["src"] and all(s["url"].startswith("http") for s in e["src"]), e
assert max(dates) <= site["meta"]["as_of"], "event after as_of date"

# ---------- assemble ----------
data = {"site": site, "funds": funds, "events": events, "computed": computed, "loantape": loantape}
blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
css = (ROOT / "src/styles.css").read_text(encoding="utf-8")
body = (ROOT / "src/body.html").read_text(encoding="utf-8")
js = (ROOT / "src/app.js").read_text(encoding="utf-8")

head = f"""<title>{site['meta']['title']}</title>
<meta name="description" content="{site['meta']['subtitle']}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&amp;family=Schibsted+Grotesk:wght@400;500;600;700;800&amp;family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400&amp;display=swap">
<style>
{css}
</style>"""
page = f"""{body}
<script>window.PC={blob};</script>
<script>
{js}
</script>"""

standalone = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    '<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 26 26%22%3E%3Crect x=%221%22 y=%221%22 width=%2224%22 height=%2224%22 rx=%226%22 fill=%22%230d1b2e%22/%3E%3Crect x=%226%22 y=%2216%22 width=%2214%22 height=%224%22 rx=%221%22 fill=%22%23f5f8fc%22/%3E%3Cline x1=%224%22 y1=%2215%22 x2=%2222%22 y2=%2215%22 stroke=%22%23e0662b%22 stroke-width=%221.6%22/%3E%3C/svg%3E">\n'
    + head + "\n</head>\n<body>\n" + page + "\n</body>\n</html>\n")
(ROOT / "dist").mkdir(exist_ok=True)
(ROOT / "dist/artifact.html").write_text(head + "\n" + page, encoding="utf-8")
(ROOT / "dist/the-5pct-gate.html").write_text(standalone, encoding="utf-8")
(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs/index.html").write_text(standalone, encoding="utf-8")   # served by GitHub Pages
(ROOT / "docs/.nojekyll").write_text("", encoding="utf-8")

print("Panel:", panel)
for h in history:
    print(f"{h['q']}: {h['total']:.1f}  " + "  ".join(f"{k}={h['raw'][k]}->{h['score'][k]:.0f}" for k in h['raw']))
print("Sensitivity of latest to +/-20% anchor moves:", computed["sensitivity"])
print("Events:", len(events["events"]), " Funds:", len(funds["funds"]))
print("Wrote docs/index.html, dist/artifact.html and dist/the-5pct-gate.html")

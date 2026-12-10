"""Post-build checks for dist/: core pages, Biggest Movers, story-page context blocks, SEO hygiene (robots vs sitemap), JSON data files."""
import glob, json, os, re, sys

ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg)
    ok &= bool(cond)


d = json.load(open("dist/data/trends.json"))
items = {}
for i in d["industries"]:
    for it in i["items"]:
        items.setdefault(it["id"], it)
check(len(d["industries"]) == 22, "22 industries")
home = open("dist/index.html").read()
check('content="index, follow"' in home and "/biggest-movers/" in home, "home is indexable and links to /biggest-movers/")
check('id="gen"' in home and all(f'data-ch="{c}"' in home for c in ("threads", "hooks", "contrarian", "xthread", "shorts", "poll", "subjects")), "Threads + 6 generator tabs present")
check("/share.js?v=" in home and os.path.exists("dist/share.js"), "share.js shipped and cache-busted")
mv = open("dist/biggest-movers/index.html").read()
check("<h2>" in mv and mv.count("<li>") >= 10 and 'content="index, follow"' in mv, f"/biggest-movers/ has sections ({mv.count('<li>')} entries)")
check(not os.path.exists("dist/_movers.html") and not os.path.exists("dist/_industry.html"), "templates removed from dist")
sm = open("dist/sitemap.xml").read()
locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
check("https://viralpostideas.com/biggest-movers/" in locs and "https://viralpostideas.com/" in locs, "sitemap has core pages")
pages = glob.glob("dist/story/*/index.html")
bad, n_idx, n_no, n_sp, n_wd = [], 0, 0, 0, 0
for p in pages:
    t = open(p).read()
    url = "https://viralpostideas.com/" + p[len("dist/"):-len("index.html")]
    noindex = 'content="noindex, follow"' in t
    rich = ('class="why"' in t and "<ul>" in t) or 'class="spark"' in t or 'class="facts"' in t
    n_sp += 'class="spark"' in t
    n_wd += 'class="facts"' in t
    if noindex:
        n_no += 1
        if url in locs:
            bad.append("noindex in sitemap: " + url)
    else:
        n_idx += 1
        if url not in locs:
            bad.append("indexable but not in sitemap: " + url)
        if not rich:
            bad.append("indexable without context: " + url)
    if 'id="shareTools"' not in t:
        bad.append("no share tools: " + url)
check(not bad, f"story SEO hygiene ({n_idx} index, {n_no} noindex, {n_sp} sparklines, {n_wd} quick facts)" + ("" if not bad else ": " + "; ".join(bad[:5])))
check(n_sp >= 5 and n_wd >= 5, "at least 5 story pages with sparkline and with quick facts")
h = json.load(open("dist/data/rank_history.json"))
check(len(h.get("snaps", [])) >= 1, f"rank history has {len(h.get('snaps', []))} snapshot(s)")
check(all(it.get("sb") and len(it["sb"]) == 5 for it in items.values() if it.get("sb") is not None), "score breakdowns have 5 weighted parts")
sys.exit(0 if ok else 1)

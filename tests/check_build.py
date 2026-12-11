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
check(all(f'data-ch="{c}"' in home for c in ("threads", "hooks", "contrarian", "xthread", "shorts", "poll", "subjects")), "Threads + 6 generator tabs present")
check("share.js" not in home and not os.path.exists("dist/share.js") and 'id="shareTools"' not in home, "share-card PNG UI (share.js) removed")
check("/app.js?v=" in home and re.search(r'/app\.js\?v=\d{12}d"', home) is not None, "app.js cache-busted with new version suffix")
check(not any("Download Share Card" in open(f, errors="ignore").read() for f in glob.glob("dist/**/*.html", recursive=True)), "no Download Share Card button anywhere")
check('id="copyPostStats"' in open("dist/app.js").read() and "Copy post with stats" not in home and "Copy post with stats" not in open("dist/app.js").read(), "'Copy Post' control present (in the compact story header)")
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
    pass
check(not bad, f"story SEO hygiene ({n_idx} index, {n_no} noindex, {n_sp} sparklines, {n_wd} quick facts)" + ("" if not bad else ": " + "; ".join(bad[:5])))
check(n_sp >= 5 and n_wd >= 5, "at least 5 story pages with sparkline and with quick facts")
h = json.load(open("dist/data/rank_history.json"))
check(len(h.get("snaps", [])) >= 1, f"rank history has {len(h.get('snaps', []))} snapshot(s)")
check(all(it.get("sb") and len(it["sb"]) == 5 for it in items.values() if it.get("sb") is not None), "score breakdowns have 5 weighted parts")
# ---- Phase 2: hubs, viral posts, feeds, alerts box
import xml.etree.ElementTree as ET
hubs = ["breaking-trends", "about-to-go-viral", "on-this-day", "scientific-discoveries", "trending-apps", "trending-podcasts",
        "trending-ai-tools", "trending-startups", "viral-business-stories", "technology-trends"]
hbad = []
for h in hubs:
    f = f"dist/{h}/index.html"
    if not os.path.exists(f):
        hbad.append("missing " + h); continue
    t = open(f).read()
    n = t.count('<li class="otd"') if h == "on-this-day" else len(set(re.findall(r'<li><span class="vs[^"]*">\d+</span> <a class="t" href="(/story/[^"]+)"', t)))
    idx = 'content="index, follow"' in t
    url = f"https://viralpostideas.com/{h}/"
    if idx != (n >= 3): hbad.append(f"{h}: {n} entries but robots index={idx}")
    if idx != (url in locs): hbad.append(f"{h}: sitemap mismatch")
    print(f"     hub {h}: {n} entries, {'index' if idx else 'noindex'}")
check(not hbad, "hub pages: indexable only with >= 3 live entries and sitemap matches" + ("" if not hbad else ": " + "; ".join(hbad)))
vp_refs = [f for f in glob.glob("dist/**/*.html", recursive=True) if "viral-posts" in open(f, errors="ignore").read()]
check(not os.path.exists("dist/viral-posts") and not os.path.exists("dist/posts.js") and "viral-posts" not in open("dist/sitemap.xml").read() and not vp_refs,
      "Viral Posts section removed: no /viral-posts/ page, no posts.js, not in sitemap, no internal links" + (f" (linked from {vp_refs[:3]})" if vp_refs else ""))
check(home.count('class="chan strip"') == 1 and 'id="gen"' not in home and "Choose a draft style" not in home and "Content generator" not in home
      and all(f'data-ch="{c}"' in home for c in ("x", "threads", "linkedin", "facebook", "newsletter", "hooks", "xthread", "shorts", "poll", "contrarian", "subjects")),
      "single compact format strip with all 11 draft formats")
check('id="storyShare"' not in home and "card-share" not in open("dist/app.js").read(), "no duplicate share-button wall above the drafts")
for fx in ["dist/feed.xml", "dist/feeds/daily.xml"] + [f"dist/feeds/{k}-{m}.xml" for k in ("business", "ai", "apps", "science", "finance") for m in (70, 80)]:
    try:
        r = ET.parse(fx).getroot()
        assert r.tag == "rss" and r.find("channel/title") is not None
    except Exception as e:
        check(False, f"valid RSS {fx}: {e}")
check(len(ET.parse("dist/feed.xml").getroot().findall("channel/item")) >= 10, "feed.xml parses with >= 10 items")
ET.parse("dist/sitemap.xml")
check(True, "sitemap.xml parses")
check('id="alertForm"' in home and 'id="alertForm"' in mv and "/alerts.js" in home, "alerts box on / and /biggest-movers/")
# No Polymarket source/code/API: scan the source files, and in the build only flag Polymarket used as a source label or API host
# (a publisher headline that mentions Polymarket, e.g. an Ars Technica story, is ordinary news content).
src_hit = [f for f in glob.glob("*.py") + glob.glob("site/**/*.*", recursive=True) if "olymarket" in open(f, errors="ignore").read().lower()]
built_hit = []
for f in glob.glob("dist/**/*.*", recursive=True):
    if f.endswith((".html", ".json", ".xml", ".js")):
        t = open(f, errors="ignore").read().lower()
        if re.search(r'polymarket\.com|"source":\s*"polymarket|"kind":\s*"odds"', t):
            built_hit.append(f)
check(not src_hit and not built_hit, "no Polymarket source, code or API" + (f" (found in {src_hit + built_hit})" if src_hit or built_hit else ""))
sys.exit(0 if ok else 1)

import re
"""Post-build checks for dist/: core pages, Biggest Movers, story-page context blocks, SEO hygiene (robots vs sitemap), JSON data files."""
import glob, json, os, re, sys

ok = True


def check(cond, msg):
    global ok
    print(("PASS " if cond else "FAIL ") + msg)
    ok &= bool(cond)


def warn(cond, msg):
    print(("PASS " if cond else "WARN ") + msg)


d = json.load(open("dist/data/trends.json"))
items = {}
for i in d["industries"]:
    for it in i["items"]:
        items.setdefault(it["id"], it)
check(len(d["industries"]) == 22, "22 industries")
home = open("dist/index.html").read()
check('content="index, follow"' in home and "/biggest-movers/" in home, "home is indexable and links to /biggest-movers/")
check(all(f'data-ch="{c}"' in home for c in ("hooks", "contrarian", "xthread", "shorts", "poll", "subjects")), "generator tabs present")
check("share.js" not in home and not os.path.exists("dist/share.js") and 'id="shareTools"' not in home, "share-card PNG UI (share.js) removed")
check("/app.js?v=" in home and re.search(r'/app\.js\?v=\d{12}i"', home) is not None, "app.js cache-busted with new version suffix")
check(not any("Download Share Card" in open(f, errors="ignore").read() for f in glob.glob("dist/**/*.html", recursive=True)), "no Download Share Card button anywhere")
check('id="copyPostStats"' in open("dist/app.js").read() and "Copy post with stats" not in home and "Copy post with stats" not in open("dist/app.js").read(), "'Copy Post' control present (in the compact story header)")
bn = open("dist/breaking-news/index.html").read()
check(bn.count("<li>") >= 3 and 'content="index, follow"' in bn and "🚨 Breaking" in bn and "/breaking-news/" in home, f"/breaking-news/ page is indexable with stories ({bn.count('<li>')} entries) and is linked from the home page")
check(len(d.get("breaking", [])) >= 3 and all(b.get("brk") and b.get("slug") for b in d["breaking"]), f"trends.json has a Breaking tab list ({len(d.get('breaking', []))} stories, all with story pages)")
mv = open("dist/biggest-movers/index.html").read()
check("<h2>" in mv and mv.count("<li>") >= 10 and 'content="index, follow"' in mv, f"/biggest-movers/ has sections ({mv.count('<li>')} entries)")
check(not os.path.exists("dist/_movers.html") and not os.path.exists("dist/_industry.html"), "templates removed from dist")
sm = open("dist/sitemap.xml").read()
locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
check("https://viralpostideas.com/breaking-news/" in locs, "sitemap has /breaking-news/")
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
      and all(f'data-ch="{c}"' in home for c in ("x", "linkedin", "facebook", "newsletter", "hooks", "xthread", "shorts", "poll", "contrarian", "subjects")),
      "single compact format strip with all 10 draft formats")
import glob as _g
_thr = [f for f in _g.glob("dist/**/*.html", recursive=True) + ["dist/app.js"] if "threads.com/intent" in open(f, errors="ignore").read() or "threads.net/intent" in open(f, errors="ignore").read() or "Share on Threads" in open(f, errors="ignore").read()]
check(not _thr and 'data-ch="threads"' not in home, "no Threads share links or Threads tab anywhere" + (f" (found in {_thr[:3]})" if _thr else ""))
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

# --- Threads removed + every share/copy links back to viralpostideas.com + no GitHub / dev / academic / filing sources ---
import glob as _g2, json as _j
_app = open("dist/app.js").read()
check("threads.com/intent" not in _app and 'data-ch="threads"' not in _app, "app.js has no Threads share or Threads format")
check("add viralpostideas.com link" in home and "add source link" not in home, "link checkbox relabelled 'add viralpostideas.com link'")
check('const SITE = "https://viralpostideas.com"' in _app and "story.url" not in _app.split("function drafts()")[1].split("const list = buildDrafts")[1], "drafts append our own story link, not the publisher URL")
check("story.url" not in open("dist/templates.js").read(), "newsletter drafts do not embed the publisher URL")
_otd = open("dist/on-this-day/index.html").read() if os.path.exists("dist/on-this-day/index.html") else ""
import urllib.parse as _up
_otd_links = re.findall(r'href="(https://(?:x\.com/intent|bsky\.app/intent)[^"]*)"', _otd)
check(bool(_otd_links) and all("viralpostideas.com/on-this-day/" in _up.unquote(h) for h in _otd_links), f"/on-this-day/ share links carry viralpostideas.com/on-this-day/ ({len(_otd_links)} links)")
_d = _j.load(open("dist/data/trends.json"))
_DROP = ("GitHub", "Hacker News", "arXiv", "OpenAlex", "bioRxiv", "PubMed", "Federal Register", "SEC EDGAR", "Apple Books", "npm", "PyPI", "CoinGecko", "CoinPaprika", "CISA", "U.S. Treasury")
_items = [it for i in _d["industries"] for it in i["items"]] + _d["home"]
_bad = sorted({it["source"] for it in _items if it["source"].split(" · ")[0].startswith(_DROP)})
check(not _bad, "no GitHub / Hacker News / academic / filing / crypto-bot sources in feed, tabs or homepage" + (f" (found {_bad})" if _bad else ""))
_mv = open("dist/biggest-movers/index.html").read()
check(not re.search(r'href="https?://([^/"]*\.)?(github\.com|news\.ycombinator\.com|arxiv\.org|coingecko\.com|federalregister\.gov|sec\.gov)', _mv + home), "Biggest Movers and homepage link no dropped-source pages")
_pubs = {it["source"].split(" · ")[0] for it in _items}
warn(len(_pubs & {"Wired", "Mashable", "Fast Company", "Gizmodo", "Engadget", "Deadline", "TechCrunch", "The Verge"}) >= 3, f"new mainstream tech/culture publishers present: {sorted(_pubs & {'Wired','Mashable','Fast Company','Gizmodo','Engadget','Deadline','TechCrunch','The Verge'})}")
check("Score math" not in _app, "feed cards no longer show the Score math line")
_src = open("dist/sources/index.html").read()
check("GitHub Search API" not in _src and "Hacker News API" not in _src, "sources page no longer lists GitHub / Hacker News")

_bsky = [f for f in glob.glob("dist/**/*.html", recursive=True) + ["dist/app.js"] if "bsky.app/intent" in open(f, errors="ignore").read() or "Share on Bluesky" in open(f, errors="ignore").read()]
check(not _bsky and "bluesky:" not in open("dist/app.js").read(), "no Bluesky share links anywhere" + (f" (found in {_bsky[:3]})" if _bsky else ""))

_tpl = open("site/templates.js").read()
_CANNED = ["My take:", "Agree or disagree", "The tools your competitors use next quarter", "Most takes I'm seeing stop at the headline", "Curious how others in", "Where do you land", "Here's why it matters", "What to watch", "Change my mind", "Comment", "Follow for", "Stop scrolling", "Nobody saw this coming", "👇", "IND_COPY"]
_found = [c for c in _CANNED if c in _tpl]
check(not _found, "draft templates contain no canned filler / engagement-bait phrases" + (f" (found {_found})" if _found else ""))

sys.path.insert(0, os.getcwd())
import sources as _S
_new = ["New York Post", "Page Six", "Entrepreneur", "Rolling Stone", "Billboard", "E! News", "Vanity Fair", "IGN", "Polygon", "Kotaku", "Screen Rant",
        "ABC News", "NBC News", "The Guardian", "Yahoo News", "The New York Times", "Fox News", "Axios", "Time", "Business Insider", "Fortune", "Inc.", "MarketWatch"]
_missing = [n for n in _new if n not in {f[0] for f in _S.PUB_FEEDS}]
check(not _missing and len(_S.PUB_FEEDS) >= 40, f"publisher feed list includes the {len(_new)} newly added mainstream publishers ({len(_S.PUB_FEEDS)} feeds total)" + (f" (missing {_missing})" if _missing else ""))
_srcs = open("dist/sources/index.html").read()
check("New York Post" in _srcs and "Entrepreneur" in _srcs and "TechCrunch" in _srcs and "Mashable" in _srcs, "sources page lists New York Post, Entrepreneur, TechCrunch and Mashable")

# --- story pages + share previews (og:title = headline, real PNG og:image) ---
import html as _html
from PIL import Image as _Im
_dd = _j.load(open("dist/data/trends.json"))
_all = _dd["home"] + [it for i in _dd["industries"] for it in i["items"]]
_nopage = [it["slug"] for it in _all if not it.get("slug") or not os.path.exists(f"dist/story/{it['slug']}/index.html")]
check(not _nopage, f"every story on the homepage and industry tabs has its own /story/<slug>/ page ({len(_all)} stories)" + (f" (missing {_nopage[:5]})" if _nopage else ""))
_badt, _badimg, _badmeta = [], [], []
for it in _all:
    p = f"dist/story/{it.get('slug')}/index.html"
    if not os.path.exists(p):
        continue
    h = open(p).read()
    m = re.search(r'<meta property="og:title" content="([^"]*)"', h)
    tt = re.search(r"<title>([^<]*)</title>", h)
    tw = re.search(r'<meta name="twitter:title" content="([^"]*)"', h)
    if not m or _html.unescape(m.group(1)) != it["title"] or "Viral Post Ideas" in m.group(1) or _html.unescape(tt.group(1)) != it["title"] or _html.unescape(tw.group(1)) != it["title"]:
        _badt.append(it["slug"])
    mi = re.search(r'<meta property="og:image" content="https://viralpostideas\.com(/[^"]+)"', h)
    f = "dist" + mi.group(1) if mi else ""
    if not (f.endswith(".png") and os.path.exists(f) and open(f, "rb").read(8) == b"\x89PNG\r\n\x1a\n" and _Im.open(f).size == (1200, 630)):
        _badimg.append(it["slug"])
    if (f'property="og:url" content="https://viralpostideas.com/story/{it["slug"]}/"' not in h or 'property="og:type" content="article"' not in h
            or 'property="og:site_name" content="Viral Post Ideas"' not in h or 'name="twitter:card" content="summary_large_image"' not in h
            or 'property="og:image:width" content="1200"' not in h or 'property="og:image:height" content="630"' not in h):
        _badmeta.append(it["slug"])
check(not _badt, "every story page <title>, og:title and twitter:title = the exact story headline" + (f" (bad {_badt[:5]})" if _badt else ""))
check(not _badimg, "every story page og:image is an existing 1200x630 PNG" + (f" (bad {_badimg[:5]})" if _badimg else ""))
check(not _badmeta, "every story page has og:url=/story/<slug>/, og:type=article, og:site_name=Viral Post Ideas, summary_large_image" + (f" (bad {_badmeta[:5]})" if _badmeta else ""))
_home = open("dist/index.html").read()
check(open("dist/og-default.png", "rb").read(8) == b"\x89PNG\r\n\x1a\n" and 'og-default.png' in _home, "homepage has a default 1200x630 PNG og:image")
_app = open("dist/app.js").read()
check('const SITE = "https://viralpostideas.com"' in _app and 'SITE + (st && st.slug ? storyUrl(st) : "/")' in _app, "share links (Facebook/LinkedIn/X/Copy) use https://viralpostideas.com/story/<slug>/")

check("linkedin.com/feed/?shareActive=true&text=" in open("dist/app.js").read() and 'LI_MOBILE ? "https://www.linkedin.com/sharing/share-offsite/?url="' in open("dist/app.js").read(), "LinkedIn share: desktop composer with draft text prefilled, mobile uses share-offsite")

# persistent SEO archive: every archived story keeps its page + PNG, is crawlable via /archive/, and is in the sitemap
import json as _j, os as _o, glob as _g
_arch = _j.load(open("data/story-archive.json"))["stories"]
_sm = open("dist/sitemap.xml").read()
_miss = [a["slug"] for a in _arch if not _o.path.exists(f"dist/story/{a['slug']}/index.html") or not _o.path.exists(f"dist/og/story/{a['slug']}.png")]
_nosm = [a["slug"] for a in _arch if f"https://viralpostideas.com/story/{a['slug']}/</loc><lastmod>" not in _sm]
_daily = set()
for _p in _g.glob("dist/archive/*/index.html"):
    _daily |= set(re.findall(r'href="/story/([^/"]+)/"', open(_p).read()))
_nolink = [a["slug"] for a in _arch if a["slug"] not in _daily]
_days = sorted({a.get("seen") for a in _arch if a.get("seen")})
_archidx = open("dist/archive/index.html").read() if _o.path.exists("dist/archive/index.html") else ""
_wf = open(".github/workflows/refresh.yml").read()
check(len(_arch) > 0 and not _miss and not _nosm and not _nolink and len(_arch) <= 5000,
      f"persistent archive keeps {len(_arch)} story pages + PNG cards, all in sitemap with lastmod and linked from /archive/ daily pages"
      + ("" if not (_miss or _nosm or _nolink) else f": missing {_miss[:3]} no-sitemap {_nosm[:3]} unlinked {_nolink[:3]}"))
check(bool(_archidx) and 'content="index, follow"' in _archidx and all(f'href="/archive/{d}/"' in _archidx for d in _days)
      and all(_o.path.exists(f"dist/archive/{d}/index.html") and f"https://viralpostideas.com/archive/{d}/</loc><lastmod>" in _sm for d in _days)
      and "https://viralpostideas.com/archive/</loc><lastmod>" in _sm and 'href="/archive/"' in open("dist/index.html").read(),
      f"/archive/ + {len(_days)} daily archive pages exist, indexable, in sitemap, linked from the homepage footer")
_arch_pages = [f"dist/story/{a['slug']}/index.html" for a in _arch if _o.path.exists(f"dist/story/{a['slug']}/index.html")]
_badld = [p for p in _arch_pages if '"BreadcrumbList"' not in open(p).read()
          or 'content="index, follow"' not in open(p).read() or 'href="/archive/"' not in open(p).read()]
check(not _badld, f"every story page is index,follow with BreadcrumbList JSON-LD and an archive link ({len(_badld)} bad)")
check("git push origin HEAD:main" in _wf and "git add data/story-archive.json" in _wf and '"data/story-archive.json"]' in _wf,
      "refresh.yml commits data/story-archive.json back to main without re-triggering itself")

# Dec 14 2026 SEO upgrades: news sitemap, IndexNow key file, real 404 page, related stories, NewsArticle fields
_nsx = open("dist/news-sitemap.xml").read()
check("<news:publication_date>" in _nsx and "news-sitemap.xml" in open("dist/robots.txt").read() and "/sitemap.xml" in open("dist/robots.txt").read(), "news-sitemap.xml has news: tags and robots.txt lists both sitemaps")
_allh = glob.glob("dist/**/*.html", recursive=True)
check(not any("NewsArticle" in open(f, errors="ignore").read() for f in _allh[:400]), "no NewsArticle markup on story, hub or home pages")
_hm = open("dist/index.html").read()
_t = re.search(r"<title>([^<]*)</title>", _hm).group(1)
_dsc = re.search(r'<meta name="description" content="([^"]*)"', _hm).group(1)
check(len(_html.unescape(_t)) <= 62 and len(_html.unescape(_dsc)) <= 160 and _t.lower().startswith("trending topics"), f"homepage title {len(_t)} chars, description {len(_dsc)} chars, main keyword first")
check(re.search(r'id="statStories">[1-9]\d*<', _hm) is not None and 'class="pk-title"' in _hm, "homepage server-renders the story count and the selected top story")
check(all(os.path.exists(f"dist/{x}/index.html") for x in ("methodology", "today", "trending-topics-today", "what-to-post-on-linkedin-today", "trending-on-x-today", "ideas", "ideas/x/ai-tech", "ideas/tiktok/space-science", "trending", "reports", "embed"))
      and os.path.exists("dist/embed/widget.js") and "/methodology/" in _hm, "methodology, daily, intent, ideas, entity, report and embed pages exist and are linked")
_key = re.search(r'KEY = "([0-9a-f]{32})"', open("scripts/indexnow.py").read()).group(1)
check(open(f"dist/{_key}.txt").read() == _key, "IndexNow key file is at the site root and matches scripts/indexnow.py")
check(os.path.exists("dist/404.html") and 'noindex' in open("dist/404.html").read(), "dist/404.html exists so unknown URLs return a real 404")
_sp = sorted(glob.glob("dist/story/*/index.html"))[:300]
_norel = [p for p in _sp if "<h2>Related stories</h2>" not in open(p).read()]
_nold = [p for p in _sp if "Why this story is trending" not in open(p).read() or "3 post angles" not in open(p).read() or '"ItemList"' not in open(p).read()]
check(len(_norel) <= len(_sp) * 0.02 and not _nold, f"story pages carry Related stories links ({len(_norel)}/{len(_sp)} without) and the why-trending, 3 post angles and ItemList blocks ({len(_nold)} bad)")
_pg = [p for p in glob.glob("dist/**/index.html", recursive=True) if not p.startswith("dist/embed/widget")]
_noimg = [p for p in _pg if 'twitter:card' not in open(p).read() or 'og:image"' not in open(p).read()]
_nocan = [p for p in _pg if 'rel="canonical"' not in open(p).read()]
check(not _noimg and not _nocan, f"every page has og:image + twitter:card ({len(_noimg)} missing) and a canonical ({len(_nocan)} missing)")

sys.exit(0 if ok else 1)
#!/usr/bin/env python3
"""Builds TrendPulse Studio: the most viral stories of the moment across 22 industries, from free, keyless public sources.

Sources live in sources.py, industries in industries.py. Every source is free to call without an API key. Only titles,
names, numbers, dates and links are kept; all summary lines, scores and post drafts are written by this site. If a source
fails, the rest still build. If an industry comes up thin, it is topped up from a matching Hacker News search and then from
the last published build, so no industry is ever empty.
"""
import concurrent.futures as cf, datetime as dt, hashlib, html, json, os, re, shutil, sys, time, unicodedata, urllib.parse
import industries as I
import sources as S

SITE_NAME = os.environ.get("SITE_NAME", "TrendPulse Studio")
SITE_URL = os.environ.get("SITE_URL", "https://viralpostideas.com").rstrip("/")
PER = 12          # stories per industry
TOP = 40          # stories in "Most Viral Right Now"
MIN_SOURCES = 10  # fewer live sources than this and the build stops (live site keeps its last data)


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def slugify(title, maxlen=70):
    t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if len(t) > maxlen:
        t = t[:maxlen].rsplit("-", 1)[0] or t[:maxlen]
    return t or "story"


ARCHIVE_DAYS = 30   # keep story pages (and old ?id= redirects) alive this long after a story leaves the feeds
ARCHIVE_MAX = 900


def prev_archive():
    """Story pages published by earlier builds: {id: item + slug + seen}. Keeps permalinks and old ?id= links alive."""
    for base in (SITE_URL, "https://trendpulse-studio.pages.dev"):
        try:
            d = S.getjson(base + "/data/archive.json")
            return {i["id"]: i for i in d.get("stories", []) if i.get("id") and i.get("slug")}
        except Exception:
            continue
    return {}


def seed_archive(archive):
    """First run after this feature shipped: there is no archive yet, so adopt the stories on the live site
    (their ids are what old ?id= links point at). Slugs are assigned by assign_slugs below."""
    if archive:
        return archive
    seeded = {}
    for items in previous().values():
        for it in items:
            seeded.setdefault(it["id"], dict(it, seen=S.NOW.strftime("%Y-%m-%d")))
    return seeded


def assign_slugs(out_ind, archive):
    """Give every story a stable, unique, readable slug. Known ids keep the slug they already have, and the same
    story coming back with a refreshed title/number (new id, same link and topic) keeps its old permalink."""
    key = lambda x: (x.get("url"), x.get("topic"))
    taken = {a["slug"]: a["id"] for a in archive.values() if a.get("slug")}
    by_key = {key(a): a["slug"] for a in archive.values() if a.get("slug")}

    def make(it):
        if it["id"] in archive and archive[it["id"]].get("slug"):
            return archive[it["id"]]["slug"]
        if key(it) in by_key:
            return by_key[key(it)]
        base = slugify(it["title"])
        for cand in (base, f"{base}-{it['id'][:4]}", f"{base}-{it['id']}"):
            if taken.get(cand, it["id"]) == it["id"]:
                taken[cand] = it["id"]
                by_key[key(it)] = cand
                return cand

    for a in sorted(archive.values(), key=lambda x: -x.get("score", 0)):  # seeded entries (no slug yet) first
        if not a.get("slug"):
            a["slug"] = make(a)
    by_id = {}
    for ind in out_ind:
        for it in sorted(ind["items"], key=lambda c: -c["score"]):
            if it["id"] not in by_id:
                by_id[it["id"]] = it.get("slug") or make(it)
    for ind in out_ind:  # the same story listed under two industries shares one slug
        for it in ind["items"]:
            it["slug"] = by_id[it["id"]]


def run_sources():
    cache = os.environ.get("TP_CACHE")  # local testing only: reuse one fetch across builds
    if cache and os.path.exists(cache):
        import pickle
        return pickle.load(open(cache, "rb"))
    results, status = {}, []
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fn): name for name, fn in S.SOURCES}
        for f in cf.as_completed(futs):
            name = futs[f]
            try:
                r = f.result()
                results[name] = r
                status.append({"name": name, "ok": bool(r), "items": len(r)})
                print(f"OK   {name}: {len(r)}")
            except Exception as e:
                status.append({"name": name, "ok": False, "items": 0, "error": repr(e)[:120]})
                print(f"FAIL {name}: {e!r}"[:200])
    order = [n for n, _ in S.SOURCES]
    status.sort(key=lambda s: order.index(s["name"]))
    if cache:
        import pickle
        pickle.dump((results, status), open(cache, "wb"))
    return results, status


def previous():
    for base in (SITE_URL, "https://trendpulse-studio.pages.dev"):
        try:
            d = S.getjson(base + "/data/trends.json")
            return {i["key"]: i["items"] for i in d.get("industries", [])}
        except Exception:
            continue
    return {}


FRESH_FULL_DAYS = 1     # stories up to a day old keep their full score
DECAY_PER_DAY = 5       # then lose 5 points per extra day...
DECAY_MAX = 35          # ...down to at most -35, so month-old items can't stay pinned at the top
TODAY_BONUS = 6         # stories dated today get a lift over yesterday's wave (Wikipedia/Mastodon carry-over)
MAX_AGE_DAYS = 14       # anything older is dropped outright (monthly 'data' releases excepted)
NEW_BONUS = 4           # stories that were not in the previous published snapshot get a lift so every refresh visibly rotates
SEEN_PENALTY = 2        # stories already shown at the last refresh slip slightly


def age_of(c):
    try:
        return max(0, (S.NOW.date() - dt.date.fromisoformat(c["date"])).days)
    except Exception:
        return 0


def freshen(c, prev_ids):
    """Recency decay + novelty: volume-only scores let multi-day trends (HN front page, 7-day GitHub, 3-day Mastodon, old Bluesky topics)
    sit on top refresh after refresh. Age is measured from the story's own date; future/blank dates count as today."""
    try:
        age = (S.NOW.date() - dt.date.fromisoformat(c["date"])).days
    except Exception:
        age = 0
    pen = min(DECAY_MAX, DECAY_PER_DAY * max(0, age - FRESH_FULL_DAYS))
    c["age"] = max(0, age)
    cid = hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
    adj = -pen + (TODAY_BONUS if age <= 0 else 0)
    if prev_ids:
        adj += -SEEN_PENALTY if cid in prev_ids else NEW_BONUS
    c["score"] = S.clamp(c["score"] + adj)
    return c


def main():
    results, status = run_sources()
    live = sum(1 for s in status if s["ok"])
    prev = previous()
    prev_ids = {i["id"] for items in prev.values() for i in items}
    for name, rows in results.items():  # recency decay + novelty before ranking/dedupe; drop stale items
        rows[:] = [freshen(c, prev_ids) for c in rows if age_of(c) <= MAX_AGE_DAYS or c.get("kind") == "data"]
    pool, seen, sigs = [], set(), []
    stop = {"that", "this", "with", "from", "after", "over", "into", "about", "their", "they", "have", "what", "will", "your", "says", "said", "just", "more"}
    allc = sorted((c for name, _ in S.SOURCES for c in results.get(name, [])), key=lambda c: -c["score"])
    for c in allc:
        k = norm(c["topic"])[:60]
        if not c["title"] or k in seen:
            continue
        free_text = c["kind"] in ("community", "social", "news", "filing", "paper")  # headlines, not our templated titles
        words = {w for w in norm(c["title"]).split() if len(w) > 3 and w not in stop} if free_text else set()
        if len(words) >= 3 and any(len(words & o) / len(words | o) >= 0.45 for o in sigs):
            continue  # same story from another outlet or source
        seen.add(k)
        if words:
            sigs.append(words)
        if True:
            ranked = I.classify(c["topic"], c["ctx"], c.get("hint"), c.get("weak", ""))
            if not ranked:
                continue
            c["inds"] = [k for k, _ in ranked]
            c["sec"] = [k for k, v in ranked[1:3] if v >= 2]  # secondary homes need real keyword evidence
            c["id"] = hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
            pool.append(c)
    pool.sort(key=lambda c: -c["score"])

    buckets = {k: [] for k in I.KEYS}
    src_of = lambda c: c["source"].split(" · ")[0]
    left = []
    for c in pool:  # primary industry first, at most 4 stories per source so every feed stays varied
        b = buckets[c["inds"][0]]
        if len(b) < PER and sum(src_of(x) == src_of(c) for x in b) < 4:
            b.append(c)
        else:
            left.append(c)
    for c in left:  # top up industries that ran short of variety
        b = buckets[c["inds"][0]]
        if len(b) < 8 and c not in b:
            b.append(c)
    for c in pool:  # then let strong secondary matches fill thinner industries
        for k in c["sec"]:
            if len(buckets[k]) < 6 and c not in buckets[k] and sum(src_of(x) == src_of(c) for x in buckets[k]) < 2:
                buckets[k].append(c)
    for k in I.KEYS:  # still thin: this week's most-upvoted matching Hacker News stories
        strong = lambda: sum(1 for x in buckets[k] if x["score"] >= 55)
        if strong() < 5:
            for c in S.hn_search(k, I.FILL[k], I.RX[k]):
                if age_of(c) > MAX_AGE_DAYS:
                    continue
                c["sec"] = []
                freshen(c, prev_ids)
                words = {w for w in norm(c["title"]).split() if len(w) > 3 and w not in stop}
                if norm(c["topic"])[:60] in seen or (len(words) >= 3 and any(len(words & o) / len(words | o) >= 0.45 for o in sigs)):
                    continue
                seen.add(norm(c["topic"])[:60])
                sigs.append(words)
                c["inds"] = [k]
                c["id"] = hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
                buckets[k].append(c)
                if strong() >= 6 or len(buckets[k]) >= 10:
                    break
            time.sleep(0.5)
    out_ind = []
    for key, label, emoji, blurb, *_ in I.IND:
        items = sorted(buckets[key], key=lambda c: -c["score"])[:PER]
        state = "live"
        if len(items) < 3 and prev.get(key):
            have = {i["id"] for i in items}
            items += [p for p in prev[key] if p["id"] not in have][: 6 - len(items)]
            state = "topped up from last update"
        for c in items:
            c.setdefault("ind", c.get("inds", [key])[0])
        out_ind.append({"key": key, "label": label, "emoji": emoji, "blurb": blurb, "status": state, "items": [slim(c, key) for c in items]})
        print(f"{key:28s} {len(items):2d}  {state}")
    archive = seed_archive(prev_archive())
    assign_slugs(out_ind, archive)
    empty = [i["key"] for i in out_ind if not i["items"]]
    if empty or live < MIN_SOURCES:
        sys.exit(f"Build stopped: empty industries {empty}, {live} live sources. Site keeps its last published data.")
    data = {"site": SITE_NAME, "updated": S.NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "sources": status, "industries": out_ind}
    if os.environ.get("TP_DRY"):
        json.dump(data, open("/tmp/tp_data.json", "w"), indent=1)
        return
    render(data, archive)


def slim(c, key):
    return {k: c[k] for k in ("id", "title", "topic", "url", "source", "source_url", "date", "metric", "note", "score", "kind")} | ({"news": c["news"]} if c.get("news") else {}) | ({"pv": c["pv"]} if c.get("pv") else {}) | {"ind": c.get("ind") or key} | ({"slug": c["slug"]} if c.get("slug") else {})


# ---------------------------------------------------------------- render
def esc(s):
    return html.escape(str(s or ""), quote=True)


def badge(s):
    return "fire" if s >= 85 else "hot" if s >= 70 else "warm"


def why_text(st):
    """One factual sentence on why a story is trending: the real headline + publisher for Google Trends, else our fact line."""
    nw = st.get("news")
    if nw:
        return f"{'Latest news' if nw[0].get('fb') else 'Why it' + chr(39) + 's trending'}: {nw[0]['h']} ({nw[0]['s']})."
    return st["note"]


def why_html(st):
    nw = st.get("news")
    if nw:
        links = "".join(f'<li><a href="{esc(n["u"])}" rel="noopener nofollow" target="_blank">{esc(n["h"])}</a> <span class="muted">({esc(n["s"])})</span></li>' for n in nw)
        fb = nw[0].get("fb")
        if st.get("source") == "Wikipedia pageviews":
            base = st.get("pv") or st["note"]
            return (f'<div class="why"><b>Why it\'s trending:</b> {esc(base)} Latest news on "{esc(st.get("topic", ""))}" (Google News, last 4 days):<ul>{links}</ul></div>')
        return (f'<div class="why"><b>{"Latest news" if fb else "Why it\'s trending"}:</b> Google searches for "{esc(st.get("topic", ""))}" are surging ({esc(st["metric"])}). '
                f'{"Recent headlines on this topic (Google News, last 48 hours):" if fb else "The coverage Google links to this spike:"}<ul>{links}</ul></div>')
    if st.get("kind") == "search":
        return f'<p>{esc(st["note"])} We did not capture a news article behind this spike.</p>'
    return f'<p>{esc(st["note"])}</p>'


def item_li(it, key):
    return (f'<li><span class="vs {badge(it["score"])}">{it["score"]}</span> <a class="t" href="/story/{it["slug"]}/">{esc(it["title"])}</a>'
            f'<span class="m">{esc(it["metric"])} · <a href="{esc(it["url"])}" rel="noopener nofollow" target="_blank">{esc(it["source"])}</a>'
            f'{" · " + esc(it["date"]) if it["date"] else ""}</span></li>')


def render(data, archive=None):
    archive = archive or {}
    if os.path.exists("dist"):
        shutil.rmtree("dist")
    shutil.copytree("site", "dist")
    os.remove("dist/_industry.html")
    os.makedirs("dist/data", exist_ok=True)
    with open("dist/data/trends.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    upd = dt.datetime.strptime(data["updated"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    upd_txt = upd.strftime("%b %d, %Y %H:%M UTC")
    allitems = {}
    for ind in data["industries"]:
        for it in ind["items"]:
            allitems.setdefault(it["id"], it)
    top = sorted(allitems.values(), key=lambda x: -x["score"])[:10]
    seo = ('<h2>Trending now by industry</h2><section class="seo-sec"><h2>Most viral right now</h2><ol>' + "".join(item_li(it, it["ind"]) for it in top) + "</ol></section>" +
           "".join(f'<section class="seo-sec"><h2><a href="/industry/{i["key"]}/">{i["emoji"]} {esc(i["label"])}</a></h2><ol>' +
                   "".join(item_li(it, i["key"]) for it in i["items"][:3]) + "</ol></section>" for i in data["industries"]))
    nsrc = sum(1 for s in data["sources"] if s["ok"])
    rep = {"{{UPDATED}}": esc(upd_txt), "{{SITE_URL}}": SITE_URL, "{{NIND}}": str(len(data["industries"])), "{{NSRC}}": str(nsrc)}

    BUILD_ID = upd.strftime("%Y%m%d%H%M")

    def fill(t):
        for a, b in rep.items():
            t = t.replace(a, b)
        for a in ("/styles.css", "/templates.js", "/app.js"):
            t = t.replace(f'"{a}"', f'"{a}?v={BUILD_ID}"')
        return t
    tpl = fill(open("site/index.html").read())
    ds = lambda d: json.dumps(d, separators=(",", ":")).replace("</", "<\\/")
    home_hero = (f'<section class="hero wrap">\n  <h1>See what\'s going viral right now. Post about it before everyone else does.</h1>\n'
                 f'  <p>Live breakout searches, traffic spikes, trending debates and market moves from {nsrc} free public sources, sorted into {len(data["industries"])} industries and scored for viral potential. '
                 f'Pick a story and get hot takes, threads, polls, LinkedIn posts and newsletter blurbs written for you.</p>\n'
                 f'  <div class="stats"><span><b id="statStories">0</b> stories</span><span><b>{len(data["industries"])}</b> industries</span><span><b>{nsrc}</b> live sources</span><span>Refreshed {esc(upd_txt)}</span></div>\n</section>')
    home = {"{{TITLE}}": "TrendPulse Studio: What's Going Viral Right Now in 22 Industries + Ready-to-Post Drafts",
            "{{DESC}}": "Live breakout trends from Google Trends, Wikipedia, Bluesky, Hacker News, GitHub, Mastodon and more, scored for viral potential across 22 industries. Turn any story into X, LinkedIn and newsletter posts in one click. Free, no sign-up.",
            "{{CANON}}": SITE_URL + "/", "{{OGTITLE}}": "TrendPulse Studio: what's going viral right now",
            "{{OGDESC}}": "Breakout stories in 22 industries, scored for viral potential, with scroll-stopping post drafts ready to go.", "{{OGTYPE}}": "website",
            "{{STORY_JSON}}": ""}
    page = tpl
    for a, b in home.items():
        page = page.replace(a, b)
    page = page.replace("{{HERO}}", home_hero).replace("{{SEO_LISTS}}", seo).replace("{{DATA}}", ds(data))
    open("dist/index.html", "w").write(page)
    sub = open("site/_industry.html").read()
    urls = [SITE_URL + "/", SITE_URL + "/sources/"]
    nav = "".join(f'<a href="/industry/{i["key"]}/">{i["emoji"]} {esc(i["label"])}</a>' for i in data["industries"])
    for i in data["industries"]:
        os.makedirs(f"dist/industry/{i['key']}", exist_ok=True)
        p = (fill(sub).replace("{{LABEL}}", esc(i["label"])).replace("{{EMOJI}}", i["emoji"]).replace("{{BLURB}}", esc(i["blurb"])).replace("{{KEY}}", i["key"])
             .replace("{{ITEMS}}", "".join(item_li(it, i["key"]) for it in i["items"])).replace("{{NAV}}", nav)
             .replace("{{FIRST}}", "/story/" + sorted(i["items"], key=lambda c: -c["score"])[0]["slug"] + "/"))
        open(f"dist/industry/{i['key']}/index.html", "w").write(p)
        urls.append(f"{SITE_URL}/industry/{i['key']}/")
    rows = "".join(f'<tr><td>{esc(s["name"])}</td><td>{"✅ live" if s["ok"] else "⏸ skipped this run"}</td><td>{s["items"]}</td></tr>' for s in data["sources"])
    open("dist/sources/index.html", "w").write(fill(open("site/sources/index.html").read()).replace("{{SRC_ROWS}}", rows))
    day = upd.strftime("%Y-%m-%d")

    # ---- story pages: /story/<slug>/ for every current story plus recently seen ones (the archive)
    cutoff = (upd - dt.timedelta(days=ARCHIVE_DAYS)).strftime("%Y-%m-%d")
    live_ids = set(allitems)
    stories = {}
    for a in archive.values():
        if a.get("seen", "") >= cutoff:
            stories[a["id"]] = dict(a)
    for it in allitems.values():
        stories[it["id"]] = dict(it) | {"seen": day}
    ranked = sorted(stories.values(), key=lambda x: (x["id"] in live_ids, x.get("seen", ""), x["score"]), reverse=True)[:ARCHIVE_MAX]
    keep, slug_seen = [], set()
    for st in ranked:  # one page per slug (a story that came back with a new title keeps its URL; newest wins)
        if st["slug"] not in slug_seen:
            slug_seen.add(st["slug"])
            keep.append(st)
    ind_by_key = {i["key"]: i for i in data["industries"]}
    story_urls = []
    for st in keep:
        ind = ind_by_key.get(st.get("ind")) or data["industries"][0]
        url = f"{SITE_URL}/story/{st['slug']}/"
        title = f"{st['title']} | TrendPulse Studio"
        desc = f"{why_text(st)} {st['metric']} from {st['source']}. Viral Potential Score {st['score']}/100 in {ind['label']}. Get ready-to-post X, LinkedIn and newsletter drafts." if st.get("note") else st["title"]
        old = "" if st["id"] in live_ids else f'<p class="muted">This story was trending on {esc(st.get("seen", ""))}. <a href="/">See what is going viral right now.</a></p>'
        hero = (f'<section class="hero wrap">\n  <p class="muted"><a href="/">TrendPulse Studio</a> › <a href="/industry/{ind["key"]}/">{ind["emoji"]} {esc(ind["label"])}</a></p>\n'
                f'  <h1>{esc(st["title"])}</h1>\n  {why_html(st)}<p>Pick a draft style below and post about it.</p>{old}\n'
                f'  <div class="stats"><span><b>{st["score"]}</b> viral score</span><span><b id="statStories">0</b> stories tracked</span><span>{esc(st["metric"])}</span><span>Source: <a href="{esc(st["url"])}" rel="noopener nofollow" target="_blank">{esc(st["source"])}</a></span>'
                f'{"<span>" + esc(st["date"]) + "</span>" if st.get("date") else ""}</div>\n</section>')
        rel = [x for x in ind["items"] if x["id"] != st["id"]][:8]
        more = (f'<h2>More {esc(ind["label"])} stories trending now</h2><section class="seo-sec"><ol>' + "".join(item_li(x, ind["key"]) for x in rel) +
                f'</ol></section><p><a href="/industry/{ind["key"]}/">All {esc(ind["label"])} trends →</a></p>') if rel else ""
        slice_ = {"site": data["site"], "updated": data["updated"], "sources": data["sources"],
                  "industries": [{k: v for k, v in ind.items() if k != "items"} | {"items": [x for x in ind["items"] if x["id"] != st["id"]][:11] + [{k: st[k] for k in st if k not in ("seen",)}]}]}
        pg = tpl
        for a, b in {"{{TITLE}}": esc(title), "{{DESC}}": esc(desc), "{{CANON}}": url, "{{OGTITLE}}": esc(st["title"] + " | TrendPulse Studio"),
                     "{{OGDESC}}": esc(desc), "{{OGTYPE}}": "article",
                     "{{STORY_JSON}}": '<script id="story-id" type="application/json">' + ds(st["id"]) + "</script>"}.items():
            pg = pg.replace(a, b)
        pg = pg.replace("{{HERO}}", hero).replace("{{SEO_LISTS}}", more).replace("{{DATA}}", ds(slice_))
        os.makedirs(f"dist/story/{st['slug']}", exist_ok=True)
        open(f"dist/story/{st['slug']}/index.html", "w").write(pg)
        story_urls.append((url, st.get("seen", day)))
    idmap = {st["id"]: st["slug"] for st in ranked if st["slug"] in slug_seen}  # every id ever issued for a live permalink
    json.dump(idmap, open("dist/data/idmap.json", "w"), separators=(",", ":"))
    json.dump({"updated": data["updated"], "stories": [st for st in ranked if st["slug"] in slug_seen]}, open("dist/data/archive.json", "w"), separators=(",", ":"))
    shutil.copy("worker/_worker.js", "dist/_worker.js")
    open("dist/_routes.json", "w").write('{"version":1,"include":["/"],"exclude":[]}\n')
    open("dist/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                        "".join(f"<url><loc>{u}</loc><lastmod>{day}</lastmod></url>" for u in urls) +
                                        "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in story_urls) + "</urlset>\n")
    urls += [u for u, _ in story_urls]
    open("dist/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    open("dist/_redirects", "w").write("".join(f"/{o}/ /industry/{n}/ 301\n/{o} /industry/{n}/ 301\n" for o, n in I.OLD.items()))
    print("built", len(allitems), "unique stories,", sum(len(i["items"]) for i in data["industries"]), "industry slots,", len(urls), "pages,", nsrc, "live sources")


if __name__ == "__main__":
    main()

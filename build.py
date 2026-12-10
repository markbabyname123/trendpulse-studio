#!/usr/bin/env python3
"""Builds TrendPulse Studio: the most viral stories of the moment across 22 industries, from free, keyless public sources.

Sources live in sources.py, industries in industries.py. Every source is free to call without an API key. Only titles,
names, numbers, dates and links are kept; all summary lines, scores and post drafts are written by this site. If a source
fails, the rest still build. If an industry comes up thin, it is topped up from a matching Hacker News search and then from
the last published build, so no industry is ever empty.
"""
import concurrent.futures as cf, datetime as dt, hashlib, html, json, os, re, shutil, sys, time, urllib.parse
import industries as I
import sources as S

SITE_NAME = os.environ.get("SITE_NAME", "TrendPulse Studio")
SITE_URL = os.environ.get("SITE_URL", "https://viralpostideas.com").rstrip("/")
PER = 12          # stories per industry
TOP = 40          # stories in "Most Viral Right Now"
MIN_SOURCES = 10  # fewer live sources than this and the build stops (live site keeps its last data)


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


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


def main():
    results, status = run_sources()
    live = sum(1 for s in status if s["ok"])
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
                c["sec"] = []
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
    prev = previous()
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
    empty = [i["key"] for i in out_ind if not i["items"]]
    if empty or live < MIN_SOURCES:
        sys.exit(f"Build stopped: empty industries {empty}, {live} live sources. Site keeps its last published data.")
    data = {"site": SITE_NAME, "updated": S.NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "sources": status, "industries": out_ind}
    if os.environ.get("TP_DRY"):
        json.dump(data, open("/tmp/tp_data.json", "w"), indent=1)
        return
    render(data)


def slim(c, key):
    return {k: c[k] for k in ("id", "title", "topic", "url", "source", "source_url", "date", "metric", "note", "score", "kind")} | {"ind": c.get("ind") or key}


# ---------------------------------------------------------------- render
def esc(s):
    return html.escape(str(s or ""), quote=True)


def badge(s):
    return "fire" if s >= 85 else "hot" if s >= 70 else "warm"


def item_li(it, key):
    return (f'<li><span class="vs {badge(it["score"])}">{it["score"]}</span> <a class="t" href="/?i={key}&amp;id={it["id"]}">{esc(it["title"])}</a>'
            f'<span class="m">{esc(it["metric"])} · <a href="{esc(it["url"])}" rel="noopener nofollow" target="_blank">{esc(it["source"])}</a>'
            f'{" · " + esc(it["date"]) if it["date"] else ""}</span></li>')


def render(data):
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
    seo = ('<section class="seo-sec"><h2>Most viral right now</h2><ol>' + "".join(item_li(it, it["ind"]) for it in top) + "</ol></section>" +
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
    page = fill(open("site/index.html").read()).replace("{{SEO_LISTS}}", seo).replace("{{DATA}}", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
    open("dist/index.html", "w").write(page)
    sub = open("site/_industry.html").read()
    urls = [SITE_URL + "/", SITE_URL + "/sources/"]
    nav = "".join(f'<a href="/industry/{i["key"]}/">{i["emoji"]} {esc(i["label"])}</a>' for i in data["industries"])
    for i in data["industries"]:
        os.makedirs(f"dist/industry/{i['key']}", exist_ok=True)
        p = (fill(sub).replace("{{LABEL}}", esc(i["label"])).replace("{{EMOJI}}", i["emoji"]).replace("{{BLURB}}", esc(i["blurb"])).replace("{{KEY}}", i["key"])
             .replace("{{ITEMS}}", "".join(item_li(it, i["key"]) for it in i["items"])).replace("{{NAV}}", nav))
        open(f"dist/industry/{i['key']}/index.html", "w").write(p)
        urls.append(f"{SITE_URL}/industry/{i['key']}/")
    rows = "".join(f'<tr><td>{esc(s["name"])}</td><td>{"✅ live" if s["ok"] else "⏸ skipped this run"}</td><td>{s["items"]}</td></tr>' for s in data["sources"])
    open("dist/sources/index.html", "w").write(fill(open("site/sources/index.html").read()).replace("{{SRC_ROWS}}", rows))
    day = upd.strftime("%Y-%m-%d")
    open("dist/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                        "".join(f"<url><loc>{u}</loc><lastmod>{day}</lastmod></url>" for u in urls) + "</urlset>\n")
    open("dist/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    open("dist/_redirects", "w").write("".join(f"/{o}/ /industry/{n}/ 301\n/{o} /industry/{n}/ 301\n" for o, n in I.OLD.items()))
    print("built", len(allitems), "unique stories,", sum(len(i["items"]) for i in data["industries"]), "industry slots,", len(urls), "pages,", nsrc, "live sources")


if __name__ == "__main__":
    main()

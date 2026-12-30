#!/usr/bin/env python3
"""Builds Viral Post Ideas: the most viral stories of the moment across 22 industries, from free, keyless public sources.

Sources live in sources.py, industries in industries.py. Every source is free to call without an API key. Only titles,
names, numbers, dates and links are kept; all summary lines, scores and post drafts are written by this site. If a source
fails, the rest still build. If an industry comes up thin, it is topped up from a matching Hacker News search and then from
the last published build, so no industry is ever empty.
"""
import concurrent.futures as cf, csv, datetime as dt, glob, hashlib, html, json, os, re, shutil, sys, time, unicodedata, urllib.parse
import industries as I
import sources as S
import enrich as E
import phase2 as P

SITE_NAME = os.environ.get("SITE_NAME", "Viral Post Ideas")
SITE_URL = os.environ.get("SITE_URL", "https://viralpostideas.com").rstrip("/")
HOME_TITLE = "Trending Topics Today: Viral Post Ideas for X & LinkedIn"
HOME_DESC = "What's going viral right now across 22 industries, scored for viral potential, with ready-to-post X, LinkedIn and newsletter drafts. Free, no sign-up."
INDEXNOW_KEY = "f9c9d9b49007066ea1850418ec16c85d"   # public by design: IndexNow verifies it by fetching SITE_URL/<key>.txt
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
# Persistent SEO archive: every story that ever got a /story/<slug>/ page stays published permanently.
# Cloudflare Pages allows 20,000 files; each story costs 2 (page + PNG card), so the cap is kept well below that.
PERSIST_MAX = 5000
PERSIST_FILE = "data/story-archive.json"   # committed back to main by refresh.yml after every build


def load_persistent():
    """{slug: story} from the committed archive, merged with the archive published by the previous build."""
    out = {}
    try:
        d = json.load(open(PERSIST_FILE))
        for st in d.get("stories", []):
            if st.get("slug"):
                out[st["slug"]] = st
    except Exception:
        pass
    for a in prev_archive().values():
        if a.get("slug") and a["slug"] not in out:
            out[a["slug"]] = a
    return out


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


def assign_slugs(out_ind, archive, extra=()):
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
    for it in extra:  # homepage-only stories (major-publisher headlines) get a permalink too
        if it["id"] not in by_id:
            by_id[it["id"]] = it.get("slug") or make(it)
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


PREV_RAW = {}


def previous():
    for base in (SITE_URL, "https://trendpulse-studio.pages.dev"):
        try:
            d = S.getjson(base + "/data/trends.json")
            PREV_RAW.clear()
            PREV_RAW.update(d)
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



# ---- /sources/: every active publisher feed, generated from sources.PUB_FEEDS so future feeds appear automatically
SRC_HOME = {
    "People": "https://people.com/", "Fox Business": "https://www.foxbusiness.com/",
    "USA Today": "https://www.usatoday.com/", "Associated Press": "https://apnews.com/", "Reuters": "https://www.reuters.com/",
    "BBC News": "https://www.bbc.com/news", "BBC Sport": "https://www.bbc.com/sport", "Breitbart": "https://www.breitbart.com/",
    "CoinDesk": "https://www.coindesk.com/", "ZeroHedge": "https://www.zerohedge.com/", "DW": "https://www.dw.com/en/",
    "MarketWatch": "https://www.marketwatch.com/", "The Wall Street Journal": "https://www.wsj.com/", "E! News": "https://www.eonline.com/",
    "The Free Press": "https://www.thefp.com/", "NewsNation": "https://www.newsnationnow.com/", "STAT": "https://www.statnews.com/",
    "Quartz": "https://qz.com/", "UPI": "https://www.upi.com/", "The Motley Fool": "https://www.fool.com/",
    "Tampa Bay Times": "https://www.tampabay.com/", "PBS NewsHour": "https://www.pbs.org/newshour/", "Financial Times": "https://www.ft.com/",
    "FDA Recalls": "https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts", "FTC Press Releases": "https://www.ftc.gov/", "Federal Reserve Press Releases": "https://www.federalreserve.gov/", "SEC Press Releases": "https://www.sec.gov/newsroom/press-releases",
    "U.S. Federal Register (presidential documents)": "https://www.federalregister.gov/", "U.S. Department of Justice": "https://www.justice.gov/",
}
OFFICIAL_SRC = ("SEC Press Releases", "U.S. Department of Justice", "The White House", "FDA Recalls", "U.S. Federal Register", "FTC Press Releases", "Federal Reserve Press Releases")
SRC_HOST_FIX = {"bbci.co.uk": "bbc.com", "eonline.com": "eonline.com", "statnews.com": "statnews.com"}
DATA_SOURCES = [  # non-publisher sources in sources.SOURCES / the story pages (name, homepage, group)
    ("Google Trends (U.S. and 5 large states)", "https://trends.google.com/trends/", "trend"),
    ("Wikimedia pageviews (breakout spikes, 30-day charts)", "https://wikimedia.org/api/rest_v1/", "trend"),
    ("Bluesky trending topics", "https://bsky.app/", "trend"),
    ("Mastodon trending links", "https://mastodon.social/", "trend"),
    ("Spaceflight News API", "https://spaceflightnewsapi.net/", "trend"),
    ("Launch Library 2 (The Space Devs)", "https://thespacedevs.com/", "trend"),
    ("Apple Music, Podcasts and App Store charts", "https://www.apple.com/apple-music/", "trend"),
    ("USGS earthquakes", "https://earthquake.usgs.gov/", "official"),
    ("NOAA National Weather Service alerts", "https://www.weather.gov/", "official"),
    ("FAA airport status", "https://www.fly.faa.gov/", "official"),
    ("CPSC recalls", "https://www.cpsc.gov/Recalls", "official"),
    ("openFDA Class I food and drug recalls", "https://open.fda.gov/", "official"),
    ("BLS jobs data", "https://www.bls.gov/", "official"),
    ("FRED (Freddie Mac mortgage rate, 10-year Treasury yield)", "https://fred.stlouisfed.org/", "official"),
]


def src_home(name, url):
    if name in SRC_HOME:
        return SRC_HOME[name]
    host = urllib.parse.urlparse(url).netloc.lower()
    parts = host.split(".")
    if len(parts) > 2 and parts[0] in ("feeds", "rss", "feed", "api", "moxie", "search", "www"):
        parts = parts[1:]
    if parts and parts[0] == "www":
        parts = parts[1:]
    return "https://www." + ".".join(parts) + "/" if len(parts) == 2 else "https://" + ".".join(parts) + "/"


def sources_directory(industries):
    labels = {i["key"]: (i["emoji"], i["label"]) for i in industries}
    pubs = {}
    for name, url, sec, hint in S.PUB_FEEDS:
        if S.BANNED_PUB.search(name):
            continue
        if name.startswith(S.DROPPED_SRC) and not name.startswith("U.S. Federal Register"):
            continue
        p = pubs.setdefault(name, {"url": url, "hints": [], "secs": set()})
        p["secs"].add(sec)
        if hint and hint not in p["hints"]:
            p["hints"].append(hint)
    wire, niche, official = [], {}, []
    for name, p in pubs.items():
        if name.startswith(OFFICIAL_SRC):
            official.append((name, p))
        elif p["hints"] and not (p["secs"] & {"top", "breaking"} and any(h is None for h in [f[3] for f in S.PUB_FEEDS if f[0] == name and f[2] in ("top", "breaking")])):
            # a publisher that also has a general top/breaking feed (e.g. NPR) is general news, not a niche outlet
            niche.setdefault(p["hints"][0], []).append((name, p))
        else:
            wire.append((name, p))
    def li(name, p, extra=""):
        return f'<li><a href="{esc(src_home(name, p["url"]))}" rel="noopener nofollow" target="_blank">{esc(name)}</a>{extra}</li>'
    out = [f'<h2 id="all-sources">Every active source ({len(pubs) + len(DATA_SOURCES)})</h2>',
           '<p>Generated from the feed list the build uses, so newly added sources appear here automatically. We keep the headline, publisher, time and a link to the original only.</p>',
           f'<h3>Wire services and news outlets ({len(wire)})</h3><ul class="src-list">' + "".join(li(n, p) for n, p in sorted(wire, key=lambda x: x[0].lower())) + "</ul>",
           f'<h3>Niche outlets by industry ({sum(len(v) for v in niche.values())})</h3>']
    for key in [i["key"] for i in industries] + [k for k in niche if k not in labels]:
        if key in niche:
            em, lab = labels.get(key, ("", key))
            out.append(f'<h4><a href="/industry/{key}/">{em} {esc(lab)}</a></h4><ul class="src-list">' + "".join(li(n, p) for n, p in sorted(niche[key], key=lambda x: x[0].lower())) + "</ul>")
    off_data = [d for d in DATA_SOURCES if d[2] == "official"]
    out.append(f'<h3>Official and government sources ({len(official) + len(off_data)})</h3><ul class="src-list">' + "".join(li(n, p) for n, p in sorted(official, key=lambda x: x[0].lower()))
               + "".join(f'<li><a href="{u}" rel="noopener nofollow" target="_blank">{esc(n)}</a></li>' for n, u, _ in off_data) + "</ul>")
    tr = [d for d in DATA_SOURCES if d[2] == "trend"]
    out.append(f'<h3>Trend, attention and chart data ({len(tr)})</h3><ul class="src-list">' + "".join(f'<li><a href="{u}" rel="noopener nofollow" target="_blank">{esc(n)}</a></li>' for n, u, _ in tr) + "</ul>")
    # source registry (upgrade brief): owner, feed URL, terms, permitted use, attribution, last successful update, enabled
    st_ok = {}
    for x in S.PUB_STATUS:
        st_ok[x["publisher"]] = st_ok.get(x["publisher"], False) or bool(x["ok"])
    built = S.NOW.strftime("%Y-%m-%d %H:%M UTC")
    rows_r = []
    feed_by = {}
    for name, url, sec, hint in S.PUB_FEEDS:
        feed_by.setdefault(name, []).append(url)
    for name in sorted(feed_by, key=str.lower):
        if S.BANNED_PUB.search(name) or name not in pubs:
            continue
        official = name.startswith(OFFICIAL_SRC)
        rows_r.append(f'<tr><td>{esc(name)}</td><td>{"U.S. government" if official else "Publisher"}</td><td>' + "<br>".join(f'<a href="{esc(u)}" rel="noopener nofollow" target="_blank">feed</a>' for u in feed_by[name]) +
                      f'</td><td>Not reviewed yet</td><td>{"Primary-source material: headline + link to the original" if official else "Headline, publisher, time and link to the original; no article text"}</td>'
                      f'<td>Named and linked to the original</td><td>{built if st_ok.get(name) else "not in the latest build"}</td><td>{"enabled" if st_ok.get(name) else "enabled (no items this build)"}</td></tr>')
    for n, u, g in DATA_SOURCES:
        rows_r.append(f'<tr><td>{esc(n)}</td><td>{"U.S. government" if g == "official" else "Platform / open data"}</td><td><a href="{u}" rel="noopener nofollow" target="_blank">source</a></td><td>Not reviewed yet</td>'
                      f'<td>Names, counts and links only</td><td>Named and linked</td><td>{built}</td><td>enabled</td></tr>')
    out.append('<h2 id="registry">Source registry</h2><p>Every configured source with its feed, permitted use and status. "Terms" is marked <i>Not reviewed yet</i> until the publisher\'s terms for commercial display have been checked. '
               'Syndicated copies of one report are clustered into one story.</p>'
               '<div style="overflow-x:auto"><table class="src"><tr><th>Source</th><th>Owner</th><th>Feed</th><th>Terms</th><th>Permitted use</th><th>Attribution</th><th>Last successful update</th><th>Status</th></tr>' + "".join(rows_r) + "</table></div>")
    return "\n".join(out), len(pubs) + len(DATA_SOURCES)


def main():
    results, status = run_sources()
    live = sum(1 for s in status if s["ok"])
    prev = previous()
    prev_ids = {i["id"] for items in prev.values() for i in items}
    for name, rows in results.items():  # recency decay + novelty before ranking/dedupe; drop stale items
        rows[:] = [freshen(c, prev_ids) for c in rows if age_of(c) <= MAX_AGE_DAYS or c.get("kind") == "data"]
    pool, seen, sigs = [], set(), []
    stop = {"that", "this", "with", "from", "after", "over", "into", "about", "their", "they", "have", "what", "will", "your", "says", "said", "just", "more"}
    # Google Trends topics / Wikipedia spikes without news: match headlines from the major-publisher feeds (replaces Google News RSS lookups)
    tn = S.SOURCES[0][0]
    gt_name = next(n for n, _ in S.SOURCES if n.startswith("Google Trends"))
    for row in S.MEM_NONEWS:
        news = S.publisher_context(row["term"])
        if news and not any(norm(x["topic"]) == norm(row["term"]) for x in results.get(gt_name, [])):
            lead = news[0]
            c = S.cand(f'"{row["term"]}" is surging on Google. Latest news: ' + lead["h"], "https://trends.google.com/trends/explore?geo=" + row["geo"] + "&date=now%201-d&q=" + urllib.parse.quote(row["term"]),
                       "Google Trends", "https://trends.google.com/trending?geo=US", row["when"], f"{row['traffic']:,}+ searches{row['local']}", f"{lead['h']} ({lead['s']})", row["score"], "search",
                       weak=" ".join(x["h"] for x in news), topic=row["term"])
            c["title"] = S.clean(c["title"], 170)
            c["news"] = news
            results.setdefault(gt_name, []).append(c)
    S.attach_publisher_news(results.get("Wikipedia breakout spikes", []))
    allc = [c for name, _ in S.SOURCES for c in results.get(name, []) if not S.dropped(c) and not S.banned(c)]
    allc = [c for c in allc if not re.search(r"https?://([^/]*\.)?(github\.com|news\.ycombinator\.com|arxiv\.org|biorxiv\.org|npmjs\.com|pypi\.org)", c.get("url") or "")]
    for c in allc:
        if c.get("news"):
            c["news"] = [n for n in c["news"] if not S.BANNED_PUB.search(n.get("s") or "") and "aljazeera" not in (n.get("u") or "").lower() and not S.REMOVED_URL.search(n.get("u") or "")]
    E.cross_source(allc)                      # "Confirmed across N sources"
    for c in allc:                            # Weighted Acceleration Viral Score (30/25/20/15/10)
        E.compose(c, prev_ids)
    allc.sort(key=lambda c: -c["score"])
    for c in allc:
        k = norm(c["topic"])[:60]
        if not c["title"]:
            continue
        free_text = c["kind"] in ("community", "social", "news", "filing", "paper", "headline")  # headlines, not our templated titles
        words = {w for w in norm(c["title"]).split() if len(w) > 3 and w not in stop} if free_text else set()
        dup = next((o for o, ow in sigs if len(words) >= 3 and len(words & ow) / len(words | ow) >= 0.45), None) if len(words) >= 3 else None
        if dup is None and k in seen:
            dup = next((o for o in pool if norm(o["topic"])[:60] == k), None)
        if dup is not None or k in seen:
            if dup is not None and c.get("kind") == "headline" and dup.get("kind") != "headline":
                # the major-publisher version of this story replaces the niche version and keeps its corroboration
                c.setdefault("corrob", [])
                for f in [dup["source"].split(" · ")[0]] + dup.get("corrob", []):
                    if f not in c["corrob"]:
                        c["corrob"].append(f)
                if dup in pool:
                    pool[pool.index(dup)] = c
                    c["inds"], c["sec"], c["id"] = dup.get("inds"), dup.get("sec", []), dup.get("id")
                    if not c["inds"]:
                        ranked = I.classify(c["topic"], c["ctx"], c.get("hint"), c.get("weak", ""))
                        c["inds"] = [kk for kk, _ in ranked] or ["ai-tech"]
                sigs = [(c if o is dup else o, ow) for o, ow in sigs]
            elif dup is not None:
                f = c["source"].split(" · ")[0]
                if f != dup["source"].split(" · ")[0] and f not in dup.setdefault("corrob", []) and f not in dup.get("pubs", []):
                    dup["corrob"].append(f)
            continue  # same story from another outlet or source
        seen.add(k)
        if words:
            sigs.append((c, words))
        if True:
            ranked = I.classify(c["topic"], c["ctx"], c.get("hint"), c.get("weak", ""))
            if not ranked:
                continue
            c["inds"] = [k for k, _ in ranked]
            c["sec"] = [k for k, v in ranked[1:3] if v >= 2]  # secondary homes need real keyword evidence
            c["id"] = hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
            pool.append(c)
    pool.sort(key=lambda c: -c["score"])
    # Rank velocity: stories climbing the global board since the last 4-hour snapshot get up to +15 velocity (falling: down to -10)
    hist = E.RankHistory(E.carry("rank_history.json", SITE_URL))
    hist.seed_from_previous(PREV_RAW)
    prior = hist.snaps[-1]["r"] if hist.snaps and not hist.snaps[-1].get("seed") else {}
    prov = E.ranks_of(pool)
    for c in pool:
        k = E.key_of(c)
        boost = max(-10, min(15, prior[k] - prov[k])) if k in prior and k in prov else 0
        E.compose(c, prev_ids, boost)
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
    # Dec 14 2026: secondary matches no longer fill other industries (c['sec'] stays as tags only), so a story has exactly one primary category
    for k in []:  # Hacker News fill removed: developer-sourced content is dropped
        strong = lambda: sum(1 for x in buckets[k] if x["score"] >= 55)
        if strong() < 5:
            for c in S.hn_search(k, I.FILL[k], I.RX[k]):
                if age_of(c) > MAX_AGE_DAYS:
                    continue
                c["sec"] = []
                freshen(c, prev_ids)
                c["xs"] = 1
                E.compose(c, prev_ids)
                words = {w for w in norm(c["title"]).split() if len(w) > 3 and w not in stop}
                if norm(c["topic"])[:60] in seen or (len(words) >= 3 and any(len(words & ow) / len(words | ow) >= 0.45 for _, ow in sigs)):
                    continue
                seen.add(norm(c["topic"])[:60])
                sigs.append((c, words))
                c["inds"] = [k]
                c["id"] = hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
                buckets[k].append(c)
                if strong() >= 6 or len(buckets[k]) >= 10:
                    break
            time.sleep(0.5)
    # ---- context layers on every story that will be shown: Wikipedia 30-day attention + Wikidata facts, rank history
    shown = {}
    for k in I.KEYS:
        for c in sorted(buckets[k], key=lambda c: -c["score"])[:PER]:
            shown.setdefault(id(c), c)
    shown = list(shown.values())
    cache = E.carry("enrich_cache.json", SITE_URL)
    try:
        E.wiki_enrich(shown, cache)
    except Exception as e:  # context is a bonus; never fail the build over it
        print("wiki enrich failed:", repr(e)[:160])
    when = S.NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    hist.add(when, shown)
    for c in shown:
        mv = hist.movement(when, E.key_of(c))
        if mv:
            c["rk"] = mv["now"]
            c["mv"] = {k: v for k, v in mv.items() if k in ("txt", "long", "d", "from", "span", "new", "peak", "peaktxt")}
        c["stat"] = stat_line(c)
    MEM["hist"], MEM["cache"] = hist, cache
    # Phase 2 layers: On This Day (never fail the build over it)
    try:
        MEM["otd"] = P.on_this_day()
    except Exception as e:
        print("on this day failed:", repr(e)[:160])
        MEM["otd"] = {"date": "", "events": []}
    out_ind = []
    SEEN_PRIMARY = set()
    for key, label, emoji, blurb, *_ in I.IND:
        items = sorted(buckets[key], key=lambda c: -c["score"])[:PER]
        state = "live"
        if len(items) < 3 and prev.get(key):
            have = {i["id"] for i in items}
            items += [p for p in prev[key] if p["id"] not in have and not S.dropped(p) and not S.banned(p)][: 6 - len(items)]
            state = "topped up from last update"
        for c in items:
            c.setdefault("ind", c.get("inds", [key])[0])
        items = [c for c in items if c["id"] not in SEEN_PRIMARY and not SEEN_PRIMARY.add(c["id"])]
        out_ind.append({"key": key, "label": label, "emoji": emoji, "blurb": blurb, "status": state, "items": [slim(c, key) for c in items]})
        print(f"{key:28s} {len(items):2d}  {state}")
    home = curate_home(pool)
    archive = seed_archive(prev_archive())
    archive = {k: a for k, a in archive.items() if not S.dropped(a)}   # old GitHub / dev / academic / filing permalinks are retired
    archive = {k: a for k, a in archive.items() if not S.banned(a)}   # Dec 22 2026: Investing.com / RedState story pages are retired
    for a in archive.values():
        S.scrub_removed(a)
    empty = [i["key"] for i in out_ind if not i["items"]]
    if empty or live < MIN_SOURCES:
        sys.exit(f"Build stopped: empty industries {empty}, {live} live sources. Site keeps its last published data.")
    breaking = sorted([c for c in pool if c.get("brk") and c.get("kind") == "headline"], key=lambda c: (c.get("brk_age_h") or 0, -c["score"]))
    per_b, brk_list = {}, []
    for c in breaking:  # newest first, max 5 per service so no single feed floods the Breaking tab
        b = c.get("pubs", [_fam_of(c)])[0]
        if per_b.get(b, 0) < 5:
            per_b[b] = per_b.get(b, 0) + 1
            brk_list.append(c)
    brk_list = brk_list[:30]
    # Dec 25 2026: keep the newest story from each requested Breaking News outlet in the built list, and show those first
    # (Reuters and Associated Press first) so the studio Breaking News tab and the server-rendered fallback include them.
    _show_first = ["Reuters", "Associated Press", "UPI", "Business Insider", "Financial Times", "Page Six", "CBS News", "ABC News", "NBC News", "Entertainment Weekly", "CNBC", "Engadget", "HuffPost", "PBS NewsHour", "Fortune", "Fox News", "New York Post", "CNN", "MSNBC", "The New York Times", "MSN", "Yahoo News", "Daily Mail", "The Wall Street Journal", "USA Today", "BBC News", "NPR", "The Washington Post", "The Guardian", "The Hill", "Politico", "Axios", "Bloomberg", "Los Angeles Times", "NewsNation", "Time", "The Independent", "Forbes", "Newsmax", "Breitbart", "Just the News", "National Review", "RealClearPolitics", "TechCrunch"]
    def _outlet_names(c):
        names = [str(c.get("source") or "").split(" · ")[0].strip()]
        names += [str(x) for x in (c.get("pubs") or [])]
        return names
    _have = {id(c) for c in brk_list}
    for _name in _show_first:
        if any(_name in _outlet_names(c) and (str(c.get("source") or "").startswith(_name) or _name in (c.get("pubs") or [])) for c in brk_list):
            continue
        _cand = next((c for c in breaking if id(c) not in _have and (_name == str(c.get("source") or "").split(" · ")[0].strip() or _name in (c.get("pubs") or []))), None)
        if _cand is None:
            _cand = next((c for c in pool if c.get("kind") == "headline" and id(c) not in _have and (_name == str(c.get("source") or "").split(" · ")[0].strip() or _name in (c.get("pubs") or [])) and (c.get("pub_age_h") is None or c.get("pub_age_h") <= 12)), None)
        if _cand is not None:
            if not _cand.get("brk"):
                _cand["brk"] = 1
                _cand["brk_age_h"] = round(float(_cand.get("pub_age_h") or 0), 1)
            if len(brk_list) >= 30:
                # replace the last story that is not itself a requested outlet
                for _i in range(len(brk_list) - 1, -1, -1):
                    _src = str(brk_list[_i].get("source") or "").split(" · ")[0].strip()
                    if _src not in _show_first and not any(n in (brk_list[_i].get("pubs") or []) for n in _show_first):
                        _have.discard(id(brk_list[_i]))
                        brk_list[_i] = _cand
                        break
            else:
                brk_list.append(_cand)
            _have.add(id(_cand))
    _front, _used = [], set()
    for _name in _show_first:
        _hit = next((c for c in brk_list if id(c) not in _used and str(c.get("source") or "").split(" · ")[0].strip() == _name), None)
        if _hit is None:
            _hit = next((c for c in brk_list if id(c) not in _used and _name in (c.get("pubs") or [])), None)
        if _hit is not None:
            _front.append(_hit); _used.add(id(_hit))
    brk_list = _front + [c for c in brk_list if id(c) not in _used]
    # Dec 26 2026 (Daniel: "Remove buzz feed from breaking news"): keep BuzzFeed off the built Breaking News list,
    # including the server-rendered fallback and "Stories from the latest site build". The Sources page still lists it.
    def _is_buzzfeed(c):
        src = str(c.get("source") or "").split(" · ")[0].strip()
        return bool(re.search(r"buzz\s*feed", src, re.I) or re.search(r"buzzfeed\.com", str(c.get("url") or ""), re.I))
    brk_list = [c for c in brk_list if not _is_buzzfeed(c)]
    assign_slugs(out_ind, archive, home + brk_list)
    data = {"site": SITE_NAME, "updated": S.NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "sources": status, "industries": out_ind,
            "home": [slim(c, (c.get("inds") or ["ai-tech"])[0]) for c in home],
            "breaking": [slim(c, (c.get("inds") or ["ai-tech"])[0]) for c in brk_list]}
    print(f"breaking news tab: {len(brk_list)} stories (" + ", ".join(sorted({(c.get('pubs') or [_fam_of(c)])[0] for c in brk_list})) + ")")
    print("homepage (curated): " + " | ".join(f"{h['title'][:50]} [{h['source']}]" for h in data["home"][:10]))
    if os.environ.get("TP_DRY"):
        json.dump(data, open("/tmp/tp_data.json", "w"), indent=1)
        return
    render(data, archive)


# ---------------------------------------------------------------- Google-News-style homepage curation
NICHE_SRC = ("Federal Register", "OpenAlex", "arXiv", "SEC EDGAR", "U.S. Treasury", "Apple Books", "GitHub", "CoinGecko", "CoinPaprika")
CORROB_SRC = ("Hacker News", "Wikipedia pageviews", "Google Trends", "Bluesky trending", "Mastodon trending", "Apple Music", "Apple Podcasts", "App Store")
MEDICAL_RX = re.compile(r"\b(disease|syndrome|disorder|deficiency|infection|virus|bacteria|symptoms?|gene|protein|enzyme|cancer|tumou?r|"
                        r"medicine|medical|drug|patients?|diagnos\w*|anatom\w*|pathology)\b", re.I)


def _fam_of(c):
    return c["source"].split(" · ")[0].strip()


def home_niche(c):
    """Dry / niche filler that must stay off the main homepage feed (it can still live in industry tabs and hubs)."""
    f = _fam_of(c)
    if f.startswith(NICHE_SRC) or c.get("kind") in ("repo", "filing", "paper", "market"):
        return True
    if c.get("kind") == "chart" and "Books" in c.get("source", ""):
        return True
    if c.get("kind") == "spike":  # Wikipedia spikes only count when a major publisher is covering the subject
        pubs = [n for n in c.get("news") or [] if n.get("pub")]
        if not pubs or MEDICAL_RX.search(c.get("topic", "")):
            return True
    return False


def _corrob(c):
    out = []
    for f in list(c.get("corrob") or []) + list(c.get("xsrc") or []):
        f = f.split(" · ")[0].strip()
        if f and f not in out and f != _fam_of(c) and f not in (c.get("pubs") or []):
            out.append(f)
    return out


def curate_home(pool, limit=40):
    """Homepage order: major-publisher stories first (2+ publishers, then corroborated by HN / Wikipedia / Trends / social),
    then other fresh publisher headlines, then corroborated non-niche trend signals. Niche filler is excluded."""
    heads = [c for c in pool if c.get("kind") == "headline"]
    others = [c for c in pool if c.get("kind") != "headline" and not home_niche(c)]

    def hkey(c):
        n = c.get("npubs") or 1
        cor = len([f for f in _corrob(c) if f.startswith(CORROB_SRC)])
        tier = 0 if n >= 2 else 1 if cor else 2
        return (tier, -n, -cor, c.get("pub_age_h") or 0, -c["score"])
    heads.sort(key=hkey)
    home, per_pub = [], {}
    for c in heads:
        b = c.get("pubs", [_fam_of(c)])[0]
        cap = 6 if (c.get("npubs") or 1) >= 2 else 4
        if per_pub.get(b, 0) >= cap:
            continue
        per_pub[b] = per_pub.get(b, 0) + 1
        home.append(c)
        if len(home) >= 30:
            break
    for c in sorted([o for o in others if _corrob(o)], key=lambda c: -c["score"]):
        if len(home) >= limit:
            break
        home.append(c)
    for c in home:
        n = c.get("npubs") or 1
        cor = [f for f in _corrob(c) if f.startswith(CORROB_SRC)]
        if c.get("kind") == "headline":
            bits = []
            if n >= 2:
                bits.append(f"📰 Covered by {n} major publishers: " + ", ".join(c["pubs"]))
            if cor:
                bits.append("also trending on " + ", ".join(cor[:3]))
            if bits:
                c["stat"] = " · ".join(bits)
    return home[:limit]



# ---------------------------------------------------------------- share preview cards (Open Graph / Twitter) as real 1200x630 PNGs
OG_FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
OG_FONTS_R = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]


def og_image_tags(path, alt):
    u = SITE_URL + path
    return (f'<meta property="og:image" content="{u}"><meta property="og:image:secure_url" content="{u}">'
            f'<meta property="og:image:type" content="image/png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta property="og:image:alt" content="{esc(alt)}">'
            f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{u}"><meta name="twitter:image:alt" content="{esc(alt)}">')


def trim_desc(t, n=155):
    t = re.sub(r"\s+", " ", t or "").strip()
    if len(t) <= n:
        return t
    return t[:n - 1].rsplit(" ", 1)[0].rstrip(",;:—- ") + "…"


def fmt_day(d):
    try:
        return dt.datetime.strptime(d, "%Y-%m-%d").strftime("%b %-d, %Y")
    except Exception:
        return d


def ld_script(*objs):
    return "".join('<script type="application/ld+json">' + json.dumps(o, ensure_ascii=False).replace("</", "<\\/") + "</script>" for o in objs)


def ld_breadcrumb(crumbs):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": SITE_URL + pth} for i, (n, pth) in enumerate(crumbs)]}


def ld_itemlist(name, links):
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "numberOfItems": len(links),
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t, "url": SITE_URL + pth} for i, (t, pth) in enumerate(links)]}


def body_story_links(body, n=25):
    out, seen = [], set()
    for href, t in re.findall(r'<a class="t" href="(/story/[^"]+)">([^<]+)</a>', body):
        if href not in seen:
            seen.add(href)
            out.append((html.unescape(t), href))
    return out[:n]


def pub_of(st):
    src = (st.get("source") or "").split(" · ")
    return (src[1].strip() if src[0] == "Mastodon trending" and len(src) > 1 else src[0]).replace(" trending", "").replace(" pageviews", "").strip()


def cov_of(st):
    c = re.sub(r"^📰 ", "", st.get("stat") or "")
    return c.split(" · also")[0] if c.startswith("Covered by") else ""


def clean_metric(st):
    """The story's signal text without stale relative times ("34h ago") or the publisher prefix."""
    pub = pub_of(st)
    parts = [x.strip() for x in (st.get("metric") or "").split(" · ")]
    parts = [x for x in parts if x and x != pub and not re.match(r"^(just now|\d+ ?[hdm]\w* ago)$", x) and x != st.get("title")]
    return " · ".join(parts)


def post_angles(st, ind, rel=None):
    """Three post angles written from the story's real data only (headline, publisher, date, coverage, signal, related story)."""
    pub, h = pub_of(st), st["title"]
    link = f"{SITE_URL}/story/{st['slug']}/"
    num = cov_of(st) or clean_metric(st) or f"Viral Score {st['score']}/100 in {ind['label']}"
    nw = st.get("news")
    if rel:
        ctx = f"Also trending in {ind['label']}: {rel[0]['title']}"
    elif nw:
        ctx = f"Latest coverage: {nw[0]['h']} ({nw[0]['s']})"
    else:
        ctx = f"Listed under {ind['label']} with a Viral Score of {st['score']}/100"
    return [("Facts-first post", f"{h}\n\nSource: {pub}" + (f" ({st['date']})" if st.get("date") else "") + f"\n\n{link}"),
            ("Numbers angle", f"{h}\n\n{num}\n\n{link}"),
            ("Context angle", f"{h}\n\n{ctx}\n\n{link}")]


def why_para(st, ind):
    bits = [f'<b>{esc(st["title"])}</b> is on the Viral Post Ideas board with a Viral Score of {st["score"]}/100 in {esc(ind["label"])}.']
    nw = st.get("news")
    if nw:
        bits.append(f'Google News ties the attention to “{esc(nw[0]["h"])}” ({esc(nw[0]["s"])}).')
    if cov_of(st):
        bits.append(esc(cov_of(st)) + ".")
    m = clean_metric(st)
    if m:
        bits.append(f"Signal: {esc(m)}.")
    mv = (st.get("mv") or {}).get("txt")
    if mv:
        bits.append(f"Board movement: {esc(mv)}.")
    sb = st.get("sb")
    if sb and len(sb) == 5:
        top2 = sorted(zip(WLAB, sb, WPCT), key=lambda x: -x[1] * x[2])[:2]
        bits.append("Biggest score drivers: " + " and ".join(f"{lab.lower()} ({v}/100)" for lab, v, _ in top2) + f'. <a href="/methodology/">How the score works</a>.')
    return '<h2>Why this story is trending</h2><p>' + " ".join(bits) + "</p>"


def timeline_html(st, live):
    ev = []
    if st.get("date"):
        ev.append((st["date"], f"Published by {esc(pub_of(st))}"))
    fs = st.get("first_seen")
    if fs:
        ev.append((fs, "First tracked on Viral Post Ideas"))
    if st.get("seen") and st.get("seen") != fs:
        ev.append((st["seen"], "Still on the board at the latest refresh" if live else "Last seen on the board"))
    ev = sorted(set(ev))
    if len(ev) < 2:
        return ""
    return '<h2>Timeline</h2><ol class="timeline">' + "".join(f"<li><b>{esc(d)}</b> {t}</li>" for d, t in ev) + "</ol>"


PLATFORMS = [("x", "X"), ("linkedin", "LinkedIn"), ("facebook", "Facebook"), ("threads", "Threads"), ("tiktok", "TikTok")]
ENT = {}   # entity slug -> {"topic": str, "stories": [..]}, filled in main()


def ent_slug(st):
    """Entity pages cover Google Trends searches and Wikipedia traffic spikes: short topics people ask about ("Why is X trending?")."""
    if st.get("kind") not in ("search", "spike"):
        return ""
    t = re.sub(r"^the ", "", (st.get("topic") or "").strip(), flags=re.I)
    if not t or len(t) > 60:
        return ""
    sl = re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()).strip("-")[:60].strip("-")
    return sl if len(sl) >= 3 else ""


def explore_links(st, ind, ind_by=None):
    es = ent_slug(st)
    bits = []
    if es and es in ENT:
        bits.append(f'<a href="/trending/{es}/">Why is {esc(ENT[es]["topic"])} trending?</a>')
    bits.append(f'<a href="/industry/{ind["key"]}/">{esc(ind["label"])} trends</a>')
    pf = " · ".join(f'<a href="/ideas/{k}/{ind["key"]}/">{lab}</a>' for k, lab in PLATFORMS)
    tags = [k for k in (st.get("sec") or []) if k != ind["key"] and ind_by and k in ind_by]
    tg = (" Also relevant to: " + ", ".join(f'<a href="/industry/{k}/">{esc(ind_by[k]["label"])}</a>' for k in tags) + ".") if tags else ""
    return f'<p class="muted explore"><b>Explore:</b> {" · ".join(bits)} · Post ideas for {esc(ind["label"])}: {pf}.{tg}</p>'


def peak_html(st):
    mv = st.get("mv") or {}
    bits = []
    if st.get("first_seen"):
        bits.append(f'<span class="bdg">🆕 First seen {esc(st["first_seen"])}</span>')
    if mv.get("peaktxt"):
        bits.append(f'<span class="bdg">⛰ {esc(mv["peaktxt"])}</span>')
    if mv.get("txt"):
        bits.append(f'<span class="bdg mv">{esc(mv["txt"])}</span>')
    return ('<p class="badges">' + " ".join(bits) + "</p>") if bits else ""


PRIMARY_PUBS = ("SEC Press Releases", "U.S. Department of Justice", "The White House", "FDA Recalls", "U.S. Federal Register", "FTC Press Releases", "Federal Reserve Press Releases",
                "USGS", "NOAA", "CPSC", "openFDA", "FAA", "BLS", "FRED")
OPINION_RX = re.compile(r"\b(opinion|op-ed|editorial|analysis|commentary|column)\b|^\s*(opinion|analysis)\s*[:|]|\bwhy .{3,80}\b(should|must|is wrong|is right)\b", re.I)
RUMOR_RX = re.compile(r"\b(rumou?r(ed|s)?|reportedly|allegedly|unconfirmed|speculation|speculated|sources say|said to be)\b", re.I)
SENSITIVE_RX = re.compile(r"\b(shooting|shot dead|killed|dead|death toll|deaths|dies|died|murder\w*|massacre|stabbing|crash|hostage\w*|suicid\w*|missing (child|girl|boy)|amber alert|abuse[sd]?|assault\w*|rape[sd]?)\b", re.I)


def story_labels(st):
    """Labels the upgrade brief asks for: single-source stories, primary-source material, and a caution on opinion, rumor or sensitive coverage."""
    pub = pub_of(st)
    out = []
    if pub.startswith(PRIMARY_PUBS):
        out.append('<p class="muted lbl-primary"><b>Primary source material.</b> This is an official release or record from ' + esc(pub) + ', not independent news coverage, and it is not by itself a sign of virality.</p>')
    elif st.get("kind") == "headline":
        cov = (st.get("metric") or "") + " " + (st.get("stat") or "")
        multi = "Covered by" in cov or (st.get("xs") or 0) >= 2
        if not multi:
            out.append('<p class="muted lbl-single"><b>Single-source story:</b> reported by ' + esc(pub) + ' only in our feeds so far; no second publisher or platform signal has confirmed it yet.</p>')
    t = st.get("title") or ""
    flags = [n for n, rx in (("opinion or analysis", OPINION_RX), ("a rumor or unconfirmed report", RUMOR_RX), ("sensitive breaking coverage", SENSITIVE_RX)) if rx.search(t)]
    if flags:
        out.append('<p class="muted lbl-caution"><b>Check before posting:</b> this headline looks like ' + esc(", ".join(flags)) + '. The drafts below are templates built from the headline; verify the facts at the original source first.</p>')
    return "".join(out)


def story_extra(st, ind, rel, live, ind_by=None):
    ang = "".join(f'<div class="angle"><b>{esc(n)}</b><pre class="draft">{esc(t)}</pre></div>' for n, t in post_angles(st, ind, rel))
    labels = story_labels(st)
    gt = '<p class="muted">Data source: <a href="https://www.google.com/trends" rel="noopener nofollow" target="_blank">Google Trends</a> (https://www.google.com/trends).</p>' if (st.get("source") or "").startswith("Google Trends") else ""
    return (why_para(st, ind) + peak_html(st) + labels + gt + explore_links(st, ind, ind_by) + '<h2>3 post angles</h2><p class="muted">Built from this story\'s real data. Edit before posting; the link points back to this page.</p>'
            f'<div class="angles">{ang}</div>' + timeline_html(st, live))


def pick_html(st):
    meta = " · ".join(esc(x) for x in (pub_of(st), clean_metric(st).split(" · ")[0] if clean_metric(st) else "", f"Score {st['score']}") if x)
    return f'<b class="pk-title">{esc(st["title"])}</b><span class="m pk-meta">{meta}</span>'


def seo_li(st, extra=""):
    return (f'<li><span class="vs {badge(st["score"])}">{st["score"]}</span> <a class="t" href="/story/{st["slug"]}/">{esc(st["title"])}</a>'
            f'<span class="m">{esc(pub_of(st))}{" · " + esc(st["date"]) if st.get("date") else ""}</span>{extra}</li>')


def x_text(st):
    why = cov_of(st) or clean_metric(st)
    t = st["title"] + (f"\n\nWhy it's spreading: {why}" if why else "")
    if len(t) > 245:
        t = st["title"] if len(st["title"]) <= 245 else st["title"][:244].rsplit(" ", 1)[0] + "…"
    return t + f"\n\n{SITE_URL}/story/{st['slug']}/"


def li_text(st):
    bits = [st["title"], "", f"Source: {pub_of(st)}" + (f" ({st['date']})" if st.get("date") else "")]
    if cov_of(st):
        bits.append(cov_of(st))
    m = clean_metric(st)
    if m:
        bits.append(m)
    bits += ["", f"{SITE_URL}/story/{st['slug']}/"]
    return "\n".join(bits)


def draft_li(st, kind):
    q = urllib.parse.quote
    if kind == "x":
        t = x_text(st)
        a = f'<a class="x sm op" href="https://x.com/intent/post?text={q(t)}" target="_blank" rel="noopener noreferrer">Post on X</a>'
    else:
        t = li_text(st)
        a = f'<a class="x sm op" href="https://www.linkedin.com/feed/?shareActive=true&text={q(t)}" target="_blank" rel="noopener noreferrer">Open in LinkedIn</a>'
    return seo_li(st, f'<pre class="draft">{esc(t)}</pre><p>{a}</p>')


_REL_STOP = set("that this with from after over into their they have what will your says said just more about than then when were been also them these those could would should while where which there here only most some such very much many make made like back down off out for and the are was has had not but you all can its our new now how why who".split())


def _kw(title):
    return {w for w in re.findall(r"[a-z0-9]{4,}", (title or "").lower()) if w not in _REL_STOP}


def story_desc(st, ind):
    """Meta description for a story page: the factual lead line without stale relative times ("34h ago") or repeated publisher names,
    then the Viral Score and what the page offers. Never repeats the same fact twice."""
    pub = (st.get("source") or "").split(" · ")[0].strip()
    nw = st.get("news")
    if nw:
        lead = why_text(st)
    else:
        lead = (st.get("note") or "").strip()
        lead = re.sub(r",? ?(published|updated) (just now|\d+ ?[hdm]\w* ago)", "", lead)
        lead = re.sub(r"\b(just now|\d+ ?[hdm] ago)\b", "", lead)
        lead = re.sub(r"\s*·\s*(from )?" + re.escape(pub) + r"\b", "", lead) if pub else lead
        lead = re.sub(r"\s+([.,])", r"\1", re.sub(r"\s{2,}", " ", lead)).strip(" ·")
    if st.get("date") and re.match(r"\d{4}-\d{2}-\d{2}$", st["date"]) and st["date"] not in lead:
        lead = lead.rstrip(".") + f" ({st['date']})."
    if lead and not lead.endswith((".", "!", "?", ")")):
        lead += "."
    tail = f" Viral Score {st['score']}/100 in {ind['label']}. Ready-to-post X, LinkedIn and newsletter drafts."
    room = 155 - len(tail)
    if len(lead) > room:
        lead = lead[:room].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return (lead + tail).strip()


def og_desc(st):
    """Clean factual preview line: publisher + coverage / trend stat."""
    src = (st.get("source") or "").split(" · ")
    pub = src[1].strip() if src[0] == "Mastodon trending" and len(src) > 1 else src[0]
    bits = [f"Reported by {pub}" if st.get("kind") == "headline" else f"Source: {pub.replace(' trending', '').replace(' pageviews', '')}"]
    cov = re.sub(r"^📰 ", "", st.get("stat") or "")
    m = re.match(r"Covered by \d+ major publishers", st.get("metric") or "")
    if cov.startswith("Covered by"):
        bits.append(cov.split(" · also")[0])
    elif m:
        bits.append(m.group(0))
    elif cov and not cov.startswith("New on the board") and cov != st.get("title"):
        bits.append(cov[0].upper() + cov[1:])
    elif st.get("metric") and st.get("metric") != st.get("title"):
        mt = st["metric"]
        if pub and mt.startswith(pub + " · "):
            mt = mt[len(pub) + 3:]
            mt = ("Published " + mt) if re.match(r"(just now|\d+[hd] ago)", mt) else mt
        bits.append(mt)
    bits.append("Ready-to-post drafts on viralpostideas.com")
    out = []
    for b in (b.strip() for b in bits if b):
        if any(b in o for o in out):
            continue
        out = [o for o in out if o not in b] + [b]
    return " · ".join(out)


def _og_font(paths, size):
    from PIL import ImageFont
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _og_wrap(draw, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def og_card(path, st):
    """1200x630 PNG share card: dark editorial background, headline, publisher badge, viralpostideas.com footer."""
    from PIL import Image, ImageDraw
    W, H = 1200, 630
    img = Image.new("RGB", (W, H), (11, 17, 32))
    d = ImageDraw.Draw(img)
    for y in range(H):  # subtle vertical gradient
        k = y / H
        d.line([(0, y), (W, y)], fill=(int(11 + 10 * k), int(17 + 12 * k), int(32 + 22 * k)))
    d.rectangle([0, 0, 16, H], fill=(34, 211, 238))
    brand = _og_font(OG_FONTS, 34)
    d.text((72, 52), "Viral Post Ideas", font=brand, fill=(34, 211, 238))
    if st is None:
        head, badge = "What's going viral right now", "Mainstream news · ready-to-post drafts"
    else:
        head = st["title"]
        src = (st.get("source") or "").split(" · ")
        pub = src[1].strip() if src[0] == "Mastodon trending" and len(src) > 1 else src[0].replace(" trending", "")
        cov = re.sub(r"^📰 ", "", st.get("stat") or "")
        badge = pub + ("  ·  " + cov.split(":")[0].split(" · also")[0] if cov.startswith("Covered by") else "")
    # publisher badge
    bf = _og_font(OG_FONTS, 28)
    bw = d.textlength(badge, font=bf)
    d.rounded_rectangle([72, 124, 72 + bw + 40, 176], radius=26, fill=(30, 41, 59), outline=(51, 65, 85), width=2)
    d.text((92, 133), badge, font=bf, fill=(226, 232, 240))
    # headline: shrink until it fits in <= 4 lines inside the area between the badge and the footer
    top, bottom = 212, H - 116
    size = 72
    while True:
        hf = _og_font(OG_FONTS, size)
        lines = _og_wrap(d, head, hf, W - 150)
        lh = int(size * 1.2)
        if (len(lines) <= 4 and len(lines) * lh <= bottom - top) or size <= 36:
            break
        size -= 4
    while len(lines) * lh > bottom - top and len(lines) > 1:
        lines = lines[:-1]; lines[-1] = lines[-1].rstrip(" .,") + "…"
    y = top + max(0, (bottom - top - len(lines) * lh) // 2)
    for ln in lines:
        d.text((72, y), ln, font=hf, fill=(248, 250, 252))
        y += lh
    d.line([(72, H - 92), (W - 72, H - 92)], fill=(51, 65, 85), width=2)
    ff = _og_font(OG_FONTS_R, 28)
    d.text((72, H - 70), "viralpostideas.com", font=ff, fill=(148, 163, 184))
    tag = "Story + ready-to-post drafts"
    d.text((W - 72 - d.textlength(tag, font=ff), H - 70), tag, font=ff, fill=(148, 163, 184))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.convert("P", palette=Image.ADAPTIVE, colors=128).save(path, "PNG", compress_level=3)


def summary_html(st):
    """Dec 22 2026 (Daniel: summarize each article if possible): the publisher's own short feed excerpt, quoted as published and credited.
    Nothing is generated or rewritten; stories without a feed excerpt simply show no summary."""
    x = (st.get("sum") or "").strip()
    if not x:
        return ""
    pub = (st.get("source") or "").split(" · ")[0]
    link = f' <a href="{esc(st["url"])}" rel="noopener nofollow" target="_blank">Read the full article at {esc(pub)} ↗</a>' if st.get("url") else ""
    return (f'<div class="why story-summary"><b>Summary:</b> {esc(x)}'
            f'<br><small class="muted">Excerpt from {esc(pub)}&#39;s own feed, quoted as published.{link}</small></div>')


def story_facts(st, ind):
    """Short factual summary (headline, publisher, date, coverage) so every story page, archived ones included, has real context."""
    pub = (st.get("source") or "").split(" · ")[0]
    bits = [f'<b>{esc(st["title"])}</b> was published by {esc(pub)}' + (f' on {esc(st["date"])}' if st.get("date") else "") + "."]
    if st.get("metric"):
        bits.append(f'Viral Post Ideas tracked it with: {esc(st["metric"])}.')
    cov = re.sub(r"^📰 ", "", st.get("stat") or "")
    if cov.startswith("Covered by"):
        bits.append(esc(cov.split(" · also")[0]) + ".")
    bits.append(f'Listed under {esc(ind["label"])}; first seen on Viral Post Ideas on {esc(st.get("first_seen") or st.get("seen", ""))}.')
    if st.get("url"):
        bits.append(f'<a href="{esc(st["url"])}" rel="noopener nofollow" target="_blank">Read the original at {esc(pub)} ↗</a>')
    rows = [("Headline", esc(st["title"])), ("Publisher", esc(pub)), ("Published", esc(st.get("date") or st.get("seen", ""))),
            ("Category", esc(ind["label"])), ("Signal", esc(st.get("metric") or ""))]
    return ('<div class="why"><b>About this story:</b> ' + " ".join(bits) + "<ul>" +
            "".join(f"<li><b>{k}:</b> {v}</li>" for k, v in rows if v) + "</ul></div>")


def write_archive_pages(stories, data, day, tpl, fill):
    """/archive/ and /archive/YYYY-MM-DD/ index pages so every story page (live or archived) is reachable by crawlers."""
    by_day = {}
    for st in stories:
        by_day.setdefault(st.get("seen") or day, []).append(st)
    days = sorted(by_day, reverse=True)
    ind_label = {i["key"]: (i["emoji"], i["label"]) for i in data["industries"]}

    def li(st):
        e, lab = ind_label.get(st.get("ind"), ("", ""))
        return (f'<li><a class="t" href="/story/{st["slug"]}/">{esc(st["title"])}</a>'
                f'<span class="m">{esc(st.get("source", ""))}{" · " + esc(e + " " + lab) if lab else ""}</span></li>')

    def page(path, title, desc, h1, intro, body):
        ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "Story archive", "item": SITE_URL + "/archive/"}]}
        if path != "/archive/":
            ld["itemListElement"].append({"@type": "ListItem", "position": 3, "name": path.strip("/").split("/")[-1], "item": SITE_URL + path})
        write_page(fill, path.strip("/"), title, desc, h1, intro, body, "index, follow")

    nav_days = " · ".join(f'<a href="/archive/{d}/">{d}</a>' for d in days)
    body = ""
    for d in days:
        items = sorted(by_day[d], key=lambda x: -x.get("score", 0))
        body += f'<section class="seo-sec"><h2><a href="/archive/{d}/">{d}</a> <small>({len(items)})</small></h2><ol>' + "".join(li(x) for x in items[:15]) + "</ol>" + (f'<p><a href="/archive/{d}/">All {len(items)} stories from {d} →</a></p>' if len(items) > 15 else "") + "</section>"
    page("/archive/", "Story Archive: Past Viral & Trending Stories | Viral Post Ideas", "Browse every story that has trended on Viral Post Ideas, organized by day.",
         "Story archive", f'Every story that has appeared on Viral Post Ideas, kept permanently. {len(stories)} stories across {len(days)} days. <a href="/">See today\'s trending stories →</a>',
         f'<p class="arch-days">{nav_days}</p>' + body)
    out = [SITE_URL + "/archive/"]
    for i, d in enumerate(days):
        items = sorted(by_day[d], key=lambda x: -x.get("score", 0))
        links = []
        if i + 1 < len(days):
            links.append(f'<a href="/archive/{days[i + 1]}/">← {days[i + 1]}</a>')
        links.append('<a href="/archive/">All days</a>')
        if i > 0:
            links.append(f'<a href="/archive/{days[i - 1]}/">{days[i - 1]} →</a>')
        b2 = ('<section class="seo-sec"><ol>' + "".join(li(x) for x in items) +
             '</ol></section><p>' + " · ".join(links) + "</p>")
        page(f"/archive/{d}/", f"Stories from {d} | Viral Post Ideas Archive", f"Stories that were trending on Viral Post Ideas on {d}.",
             f"Stories from {d}", f'{len(items)} stories. <a href="/">See today\'s trending stories →</a>',
             f'<p class="muted"><a href="/">Home</a> › <a href="/archive/">Story archive</a> › {d}</p>' + b2)
        out.append(f"{SITE_URL}/archive/{d}/")
    print(f"archive pages: /archive/ + {len(days)} daily pages, {len(stories)} stories")
    return out


def share_row(text, label_prefix="Share on"):
    """Compact native share links for a ready-to-post hook (hub pages)."""
    q = urllib.parse.quote
    links = [("X", "https://x.com/intent/post?text=" + q(text)),]
    return "".join(f'<a class="x sm op" href="{esc(u)}" target="_blank" rel="noopener noreferrer">{label_prefix} {n}</a>' for n, u in links)


MEM = {}
EXTRA = ("sec", "brk", "brk_age_h", "stat", "mv", "rk", "xs", "xsrc", "sb", "wt", "wq", "sp", "sps", "wd", "ratio", "sum")


def stat_line(c):
    """The one concrete number a post should open with: rank climb, view surge, star count, chart rank or search volume."""
    mv = c.get("mv") or {}
    if (mv.get("d") or 0) >= 3:
        return mv["long"]
    if c.get("kind") in ("repo", "chart", "spike"):
        if c.get("stat"):
            return c["stat"]
    sps = c.get("sps") or {}
    if (sps.get("surge7") or 0) >= 40:
        return f"Wikipedia views {sps.get('s7') or '+' + str(sps['surge7']) + '%'} this week ({S.fmt(sps['total'])} in 30 days)"
    if c.get("kind") == "search":
        return f"{c['metric']} on Google"
    if mv.get("new") and c.get("rk"):
        return f"New on the board at #{c['rk']} of today's most viral stories"
    return c.get("stat") or ""


def slim(c, key):
    return {k: c[k] for k in ("id", "title", "topic", "url", "source", "source_url", "date", "metric", "note", "score", "kind")} | {k: c[k] for k in EXTRA if c.get(k) not in (None, "", [], {})} | ({"news": c["news"]} if c.get("news") else {}) | ({"pv": c["pv"]} if c.get("pv") else {}) | {"ind": c.get("ind") or key} | ({"slug": c["slug"]} if c.get("slug") else {})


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


# ---------------------------------------------------------------- context blocks (sparkline, quick facts, movement, score math)
WLAB = ("Velocity", "Cross-source", "Attention growth", "Freshness", "Outlier")
WPCT = (30, 25, 20, 15, 10)


def breakdown(st):
    sb = st.get("sb")
    if not sb or len(sb) != 5:
        return ""
    return " + ".join(f"{lab} {v}×{p}%" for lab, v, p in zip(WLAB, sb, WPCT)) + f" = {st['score']}"


def enriched(st):
    """Story pages worth indexing: real context (news behind it) and/or a 30-day attention chart / Wikidata facts."""
    return bool(st.get("news") or st.get("sp") or st.get("wd"))


def spark_svg(v, w=320, h=64, cls="spark"):
    if not v or max(v) <= 0:
        return ""
    mx, n = max(v), len(v)
    pts = [(round(i * (w - 4) / (n - 1) + 2, 1), round(h - 4 - (x / mx) * (h - 10), 1)) for i, x in enumerate(v)]
    line = " ".join(f"{x},{y}" for x, y in pts)
    area = f"2,{h - 2} " + line + f" {w - 2},{h - 2}"
    pk = max(range(n), key=lambda i: v[i])
    return (f'<svg class="{cls}" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="30-day Wikipedia pageviews">'
            f'<polygon points="{area}" fill="rgba(34,211,238,.15)"/><polyline points="{line}" fill="none" stroke="#22d3ee" stroke-width="2" stroke-linejoin="round"/>'
            f'<circle cx="{pts[pk][0]}" cy="{pts[pk][1]}" r="3.5" fill="#f59e0b"/></svg>')


def badges_html(st):
    b = []
    if st.get("brk"):
        b.append(BRK_BADGE)
    if st.get("rk"):
        b.append(f'<span class="bdg rk">#{st["rk"]} most viral now</span>')
    mv = st.get("mv") or {}
    if mv.get("txt"):
        cls = "up" if (mv.get("d") or 0) > 0 or mv.get("new") else "dn" if (mv.get("d") or 0) < 0 else ""
        b.append(f'<span class="bdg mv {cls}" title="{esc(mv.get("long", ""))}">{esc(mv["txt"])}</span>')
    if mv.get("peaktxt"):
        b.append(f'<span class="bdg">{esc(mv["peaktxt"])}</span>')
    if (st.get("xs") or 1) >= 2:
        b.append(f'<span class="bdg xs" title="{esc(", ".join(st.get("xsrc", [])))}">✓ Confirmed across {st["xs"]} sources</span>')
    if (st.get("sps") or {}).get("surge7") not in (None,) and st["sps"]["surge7"] >= 25:
        b.append(f'<span class="bdg up">Wikipedia views {st["sps"].get("s7") or str(st["sps"]["surge7"]) + "%"} this week</span>')
    return f'<div class="bdgs">{"".join(b)}</div>' if b else ""


def context_html(st):
    out = ""
    sps = st.get("sps")
    if st.get("sp") and sps:
        surge = sps.get("surge7")
        surge_t = sps.get("s7") or (f'{"+" if surge >= 0 else ""}{surge}%' if surge is not None else "n/a")
        out += (f'<section class="ctx card-lite"><h2>30-day attention</h2>{spark_svg(st["sp"])}'
                f'<div class="ctx-stats"><span><b>{S.fmt(sps["total"])}</b> Wikipedia views in 30 days</span><span>Peak day <b>{S.fmt(sps["peak"])}</b> on {esc(sps["peak_day"])}</span>'
                f'<span>7-day surge <b>{surge_t}</b></span></div>'
                f'<p class="fine">Daily pageviews of the <a href="https://en.wikipedia.org/wiki/{urllib.parse.quote(st["wt"].replace(" ", "_"))}" rel="noopener" target="_blank">{esc(st["wt"])}</a> Wikipedia article to {esc(sps["end"])}. Data: Wikimedia Pageviews API (CC0).</p></section>')
    wd = st.get("wd")
    if wd:
        rows = (f'<div><dt>What it is</dt><dd>{esc(wd["d"])}</dd></div>' if wd.get("d") else "") + "".join(
            f'<div><dt>{esc(k)}</dt><dd>{(f"<a href=" + chr(34) + esc(v) + chr(34) + " rel=" + chr(34) + "noopener nofollow" + chr(34) + " target=" + chr(34) + "_blank" + chr(34) + ">" + esc(re.sub(r"^https?://(www\.)?", "", v).rstrip("/")) + "</a>") if k == "Official website" else esc(v)}</dd></div>'
            for k, v in wd.get("f", []))
        if rows:
            out += (f'<section class="ctx card-lite"><h2>Quick facts</h2><dl class="facts">{rows}</dl>'
                    f'<p class="fine">Source: <a href="https://www.wikidata.org/wiki/{esc(st.get("wq", ""))}" rel="noopener" target="_blank">Wikidata</a> (CC0).</p></section>')
    return f'<div class="ctx-wrap">{out}</div>' if out else ""



BRK_BADGE = '<span class="bdg brk" title="Reported by a major news service in the last few hours">🚨 Breaking</span>'


def brk_block(data, upd, limit, fill_note=""):
    """Prominent LIVE Breaking News section (server-rendered from the build, then hydrated from /api/breaking-news every 5 minutes)."""
    brk = [h for h in data.get("breaking", []) if h.get("slug")]
    brk = sorted(brk, key=lambda h: (h.get("brk_age_h") or 0, -h["score"]))
    if limit:
        brk = brk[:limit]
        # Dec 22 2026 (Daniel: Reuters in the Breaking News section): homepage fallback list shows the newest 6; if none is a
        # Reuters story, put the newest Reuters story from the build's Breaking list in the last slot (same as breaking-live.js).
        def _is_reu(h):
            return "Reuters" in str(h.get("source") or "") or "Reuters" in (h.get("also") or h.get("pubs") or [])
        if len(brk) == limit and not any(_is_reu(h) for h in brk):
            _all = sorted([h for h in data.get("breaking", []) if h.get("slug")], key=lambda h: (h.get("brk_age_h") or 0, -h["score"]))
            _reu = next((h for h in _all if _is_reu(h)), None)
            if _reu:
                brk = brk[:limit - 1] + [_reu]
    q = urllib.parse.quote
    lis = ""
    for h in brk:
        pub_ts = (upd - dt.timedelta(hours=h.get("brk_age_h") or 0)).strftime("%Y-%m-%dT%H:%M:%SZ")
        src = (h.get("source") or "").split(" · ")[0]
        link = f"{SITE_URL}/story/{h['slug']}/"
        post = f"🚨 {h['title']}\n\nReported by {src}.\n\n{link}"
        li = f"🚨 Breaking: {h['title']}\n\nReported by {src}.\n\nLive breaking news: {link}"
        lis += (f'<li class="brk-item"><div class="brk-main"><a class="brk-t" href="/story/{h["slug"]}/">{esc(h["title"])}</a>'
                f'<span class="brk-m"><b>{esc(src)}</b> · <time data-ts="{pub_ts}">published {esc((upd - dt.timedelta(hours=h.get("brk_age_h") or 0)).strftime("%b %d %H:%M UTC"))}</time></span></div>'
                f'<div class="brk-act"><a class="brk-x" href="https://x.com/intent/post?text={q(post)}" target="_blank" rel="noopener noreferrer">Post on X</a>'
                f'<a class="brk-copy brk-fb" href="https://www.facebook.com/sharer/sharer.php?u={q(link)}" target="_blank" rel="noopener noreferrer">Facebook</a>'
                f'<a class="brk-copy brk-li" href="https://www.linkedin.com/sharing/share-offsite/?url={q(link)}" target="_blank" rel="noopener noreferrer">LinkedIn</a>'
                f'<button type="button" class="brk-copy" data-copy="{esc(post)}">Copy post</button></div></li>')
    if not lis:
        lis = '<li class="brk-item"><div class="brk-main"><span class="brk-m">Loading the latest breaking news…</span></div></li>'
    ts = upd.strftime("%Y-%m-%dT%H:%M:%SZ")
    cta = '<a class="brk-cta" href="/breaking-news/">View All Breaking News →</a>' if limit else '<a class="brk-cta" href="/">← Back to the studio</a>'
    return (f'<section class="brk-live{" brk-full" if not limit else ""} wrap" id="brkLive" data-limit="{limit}" data-ts="{ts}" aria-label="Live breaking news">'
            f'<div class="brk-head"><span class="live-pill"><i class="live-dot"></i>LIVE</span><span class="live-sub">Updates every 5 min</span>'
            f'<h2>🚨 Breaking News</h2><span class="brk-upd" id="brkUpd">Updated {esc(upd.strftime("%b %d, %H:%M UTC"))}</span>'
            f'<button type="button" class="brk-refresh" id="brkRefresh">↻ Refresh</button></div>'
            f'<ol class="brk-list" id="brkList">{lis}</ol>'
            f'<div class="brk-foot">{cta}<span class="brk-src muted" id="brkSrc">National news services: BBC, ABC, CBS, NBC, CNN, TMZ, Fox, NPR, Guardian, NYT, WaPo, Sky, PBS, WSJ, New York Post, Washington Examiner, Washington Times, National Review, Daily Wire, The Hill, Politico, CNBC, Axios and more</span></div></section>')


def item_li(it, key):
    mvt = (it.get("mv") or {}).get("txt")
    return (f'<li><span class="vs {badge(it["score"])}">{it["score"]}</span> <a class="t" href="/story/{it["slug"]}/">{esc(it["title"])}</a>'
            f'{" " + BRK_BADGE if it.get("brk") else ""}'
            f'{" <span class=" + chr(34) + "bdg mv" + chr(34) + ">" + esc(mvt) + "</span>" if mvt else ""}'
            f'<span class="m">{esc(it["metric"])} · <a href="{esc(it["url"])}" rel="noopener nofollow" target="_blank">{esc(it["source"])}</a>'
            f'{" · " + esc(it["date"]) if it["date"] else ""}</span></li>')



def movers_page(data, allitems, fill, upd_txt):
    """/biggest-movers/: rank climbers (from the 4-hourly history), new breakouts, attention surges and velocity spikes."""
    items = list(allitems.values())
    have = {i["id"] for i in items}
    items += [h for h in data.get("home", []) if h["id"] not in have]  # homepage-only major-publisher headlines
    news_movers = [h for h in data.get("home", []) if h.get("kind") == "headline"][:15]
    items = [i for i in items if not home_niche(i)]  # no obscure Wikipedia / dev / filing filler in the mover lists
    li = lambda it, extra: (f'<li><span class="vs {badge(it["score"])}">{it["score"]}</span> <a class="t" href="/story/{it["slug"]}/">{esc(it["title"])}</a>'
                            f'<span class="m"><b class="mvb">{esc(extra)}</b> · {esc(it["metric"])} · {esc(it["source"])}</span></li>')
    climb = sorted([i for i in items if ((i.get("mv") or {}).get("d") or 0) > 0], key=lambda i: (-i["mv"]["d"], -i["score"]))[:15]
    new = sorted([i for i in items if (i.get("mv") or {}).get("new")], key=lambda i: -i["score"])[:15]
    surge = sorted([i for i in items if (i.get("sps") or {}).get("surge7") is not None and i["sps"]["surge7"] > 0],
                   key=lambda i: -i["sps"]["surge7"])[:12]
    spikes = sorted([i for i in items if i.get("ratio") or i.get("kind") in ("spike", "search")], key=lambda i: -(i.get("sb") or [0, 0, 0])[2])[:12]
    if not new and not climb:  # very first build: everything is new, so lead with the highest-velocity stories
        new = sorted(items, key=lambda i: -(i.get("sb") or [i["score"]])[0])[:15]
    sec = []
    if news_movers:
        sec.append(("📰 Breaking news movers", "Mainstream stories from major publishers (NPR, BBC, CBS, CNBC, TechCrunch, The Verge, ESPN, Variety, The Hollywood Reporter and more). Stories covered by several publishers, or also trending on Google, Wikipedia or social, come first.",
                    "".join(li(i, i.get("stat") or i["metric"]) for i in news_movers)))
    if climb:
        sec.append(("🚀 Biggest rank climbers", "Stories that gained the most spots on our global Viral Score board (snapshots every 2 hours).",
                    "".join(li(i, i["mv"].get("long") or i["mv"]["txt"]) for i in climb)))
    if new:
        sec.append(("✨ New breakouts", "Stories that just entered the board since the last 2-hour snapshot.",
                    "".join(li(i, f'New at #{i["rk"]}' if i.get("rk") else "New") for i in new)))
    if surge:
        sec.append(("📈 Biggest attention surges", "Week-over-week change in daily Wikipedia pageviews for the subject (last 7 days vs the 7 before).",
                    "".join(li(i, f'Wikipedia views {i["sps"].get("s7") or "+" + str(i["sps"]["surge7"]) + "%"} in 7 days') for i in surge)))
    if spikes:
        sec.append(("⚡ Highest-velocity spikes", "Breakout Google searches and overnight Wikipedia traffic jumps with the fastest attention growth right now.",
                    "".join(li(i, i.get("stat") or i["metric"]) for i in spikes)))
    body = "".join(f'<section class="mv-sec"><h2>{h}</h2><p class="muted">{d}</p><ol class="trend-list static">{rows}</ol></section>' for h, d, rows in sec)
    hist = MEM.get("hist")
    nsn = len(hist.snaps) if hist else 1
    first = hist.snaps[0]["t"][:10] if hist and hist.snaps else ""
    note = (f"Built from {nsn} rank snapshot{'s' if nsn != 1 else ''} taken every 2 hours since {first}; the history grows with every refresh (rolling 30 days)."
            if nsn > 1 else "Rank history starts today; climbers appear as 2-hour snapshots accumulate.")
    p = (fill(open("site/_movers.html").read()).replace("{{BODY}}", body).replace("{{NOTE}}", esc(note)).replace("<!--ALERTS-->", ALERTS_HTML))
    os.makedirs("dist/biggest-movers", exist_ok=True)
    open("dist/biggest-movers/index.html", "w").write(p)



# ---------------------------------------------------------------- Phase 2: hubs, viral posts, On This Day, RSS feeds, alerts box
HUBNAV = ('<a class="nav-brk" href="/breaking-news/">🔴 Breaking News</a><a href="/biggest-movers/">📈 Biggest Movers</a><a href="/today/">📅 Viral Post Ideas Today</a>'
          '<a href="/trending-topics-today/">Trending Topics Today</a><a href="/what-to-post-on-linkedin-today/">What to Post on LinkedIn Today</a><a href="/trending-on-x-today/">Trending on X Today</a>'
          '<a href="/ideas/">Post Ideas by Platform</a><a href="/trending/">Why Is It Trending?</a><a href="/reports/">Weekly Reports</a><a href="/methodology/">Methodology</a><a href="/embed/">Embed the Widget</a>' +
          "".join(f'<a href="/{k}/">{esc(lab)}</a>' for k, lab, *_ in P.HUBS) + '<a href="/archive/">🗄️ Story archive</a>')
TOPNAV = '<a href="/">Open the studio</a><a class="nav-brk" href="/breaking-news/"><i class="live-dot"></i>Breaking News</a><a href="/biggest-movers/">📈 Biggest Movers</a><a href="/methodology/">Methodology</a><a href="/sources/">Sources</a><a class="nav-price" href="/pricing/">Pricing</a><a href="/pro/">Pro</a><a href="/account/">Account</a>'
ALERTS_HTML = (
    '<section class="wrap alerts-box" id="alerts"><div class="card-lite">'
    '<h2>🔔 Viral Trend Alerts</h2><p class="muted">Pick what you care about and get new viral stories as they break. Free, no account.</p>'
    '<form id="alertForm" class="alert-form" onsubmit="return false">'
    '<fieldset><legend>Topics</legend>' +
    "".join(f'<label class="chk"><input type="checkbox" name="topic" value="{k}"{" checked" if k in ("business", "ai") else ""}> {esc(lab)}</label>' for k, lab, _ in P.TOPICS) +
    '</fieldset><fieldset><legend>Minimum Viral Score</legend><label class="chk"><input type="radio" name="min" value="70" checked> 70+</label>'
    '<label class="chk"><input type="radio" name="min" value="80"> 80+</label></fieldset>'
    '<fieldset><legend>Frequency</legend><label class="chk"><input type="radio" name="freq" value="breaking" checked> Breaking (every refresh)</label>'
    '<label class="chk"><input type="radio" name="freq" value="daily"> Daily digest</label></fieldset>'
    '<button type="button" id="alertSave">Save my alert preferences</button></form>'
    '<div id="alertOut" class="alert-out"></div>'
    '<p class="fine">Alerts are delivered by RSS today: paste your feed link into any RSS reader or RSS-to-email service. '
    'Email delivery from this site is not switched on yet; your choices are saved only in this browser. '
    'All stories: <a href="/feed.xml">/feed.xml</a></p></div></section>')


def hub_li(it):
    extra = it.get("stat") or ""
    mvt = (it.get("mv") or {}).get("txt")
    xs = it.get("xs") or 1
    tags = (" " + BRK_BADGE if it.get("brk") else "") + (f' <span class="bdg mv">{esc(mvt)}</span>' if mvt else "") + (f' <span class="bdg xs">✓ {xs} sources</span>' if xs >= 2 else "")
    return (f'<li><span class="vs {badge(it["score"])}">{it["score"]}</span> <a class="t" href="/story/{it["slug"]}/">{esc(it["title"])}</a>{tags}'
            f'<span class="m">{("📈 " + esc(extra) + " · ") if extra else ""}{esc(it["metric"])} · <a href="{esc(it["url"])}" rel="noopener nofollow" target="_blank">{esc(it["source"])}</a>'
            f'{" · " + esc(it["date"]) if it.get("date") else ""}</span></li>')


def write_page(fill, path, title, desc, h1, intro, body, robots, footnote="", scripts="", crumbs=None):
    p = (fill(open("site/_hub.html").read()).replace("{{TITLE}}", esc(title)).replace("{{DESC}}", esc(desc)).replace("{{PATH}}", path)
         .replace("{{H1}}", h1).replace("{{INTRO}}", intro).replace("{{BODY}}", body).replace("{{ROBOTS}}", robots)
         .replace("{{FOOTNOTE}}", footnote).replace("{{SCRIPTS}}", scripts))
    segs = path.strip("/").split("/")
    mids = {"archive": "Story archive", "today": "Viral Post Ideas Today", "content-ideas": "Content ideas", "embed": "Embeddable widget"}
    name = html.unescape(re.sub(r"<[^>]+>", "", h1)).strip()
    mids.update({"ideas": "Post ideas", "x": "X", "linkedin": "LinkedIn", "facebook": "Facebook", "threads": "Threads", "tiktok": "TikTok", "trending": "Trending", "reports": "Weekly reports"})
    crumbs = crumbs or ([("Home", "/")] + [(mids.get(sg, sg.replace("-", " ").title()), "/" + "/".join(segs[:i + 1]) + "/") for i, sg in enumerate(segs[:-1])] + [(name, "/" + path.strip("/") + "/")])
    links = body_story_links(body)
    objs = [ld_breadcrumb(crumbs)] + ([ld_itemlist(name, links)] if len(links) >= 3 else [])
    p = p.replace("</body>", ld_script(*objs) + "\n</body>", 1)
    os.makedirs(f"dist/{path}", exist_ok=True)
    open(f"dist/{path}/index.html", "w").write(p)


HUB_TITLES = {"ai-tech": "Trending AI & Tech News Today & Post Ideas | Viral Post Ideas",
              "business-startups": "Trending Startup & Business News & LinkedIn Post Ideas"}


LEGAL_EMAIL = "daniel@drvstaffing.com"
LEGAL_LINKS = (f'<a href="/privacy/">Privacy Policy</a> \u00b7 <a href="/terms/">Terms of Service</a> \u00b7 '
               f'<a href="/support/">Support</a> \u00b7 <a href="mailto:{LEGAL_EMAIL}">{LEGAL_EMAIL}</a>')

def legal_footer_pass():
    """Every page footer links Privacy Policy, Terms of Service and Support (with the support email)."""
    block = f'<p class="muted legal-links">{LEGAL_LINKS}</p>'
    n = 0
    for fp in glob.glob("dist/**/*.html", recursive=True):
        s = open(fp).read()
        if 'class="muted legal-links"' in s or 'class="legal-foot"' in s:
            continue
        if "</footer>" in s:
            i = s.rfind("</footer>")
            j = s.rfind("</div>", 0, i)
            s = (s[:j] + block + s[j:i] + s[i:]) if j != -1 and "</div>" in s[max(0, i-4000):i] else s[:i] + block + s[i:]
        elif "</body>" in s:
            s = s.replace("</body>", f'<footer class="legal-foot" style="margin-top:36px;padding-top:14px;border-top:1px solid #e2e8f0;font-size:14px;color:#64748b">{LEGAL_LINKS}</footer>\n</body>', 1)
        else:
            continue
        open(fp, "w").write(s); n += 1
    print("legal footer links added to", n, "pages")

def fit_meta_pass():
    """Keep <title> near 60 characters (drop the ' | Viral Post Ideas' suffix only when needed) and meta descriptions near 155. Story titles are the headlines and stay as is."""
    SUF = " | Viral Post Ideas"
    for fp in glob.glob("dist/**/*.html", recursive=True):
        if fp.startswith("dist/story/") or fp.startswith("dist/embed/widget"):
            continue
        s = open(fp).read()
        o = s
        m = re.search(r"<title>([^<]*)</title>", s)
        if m:
            t = html.unescape(m.group(1))
            if len(t) > 62 and t.endswith(SUF):
                n = html.escape(t[:-len(SUF)], quote=False)
                s = s.replace(f"<title>{m.group(1)}</title>", f"<title>{n}</title>", 1).replace(f'content="{m.group(1)}"', f'content="{n}"')
        m = re.search(r'<meta name="description" content="([^"]*)">', s)
        if m and len(html.unescape(m.group(1))) > 160:
            n = html.escape(trim_desc(html.unescape(m.group(1))), quote=True)
            s = s.replace(f'content="{m.group(1)}"', f'content="{n}"')
        if s != o:
            open(fp, "w").write(s)


def seo_pages(story_meta, data, allitems, day, fill, upd_txt, nsrc):
    """Daily evergreen pages, intent landing pages, content-idea pages, methodology and the embeddable widget. Returns the new URLs for the sitemap."""
    out = []
    ind_by = {i["key"]: i for i in data["industries"]}
    live = sorted((x for x in allitems.values() if x.get("slug")), key=lambda x: -x["score"])

    def add(path, title, desc, h1, intro, body, robots="index, follow", foot="", crumbs=None):
        write_page(fill, path, title, desc, h1, intro, body, robots, foot, crumbs=crumbs)
        if robots.startswith("index"):
            out.append(f"{SITE_URL}/{path}/")

    # ---- daily pages: one sitewide page per day and one page per industry per day (kept as long as the story archive is kept)
    by_day = {}
    for st in story_meta:
        for d in {st.get("first_seen"), st.get("seen")} - {None, ""}:
            by_day.setdefault(d, {})[st["slug"]] = st
    days = sorted((d for d in by_day if len(by_day[d]) >= 5), reverse=True)
    for n, d in enumerate(days):
        sts = sorted(by_day[d].values(), key=lambda x: -x["score"])
        inds = {}
        for st in sts:
            inds.setdefault(st.get("ind"), []).append(st)
        ik = [k for k in ind_by if len(inds.get(k, [])) >= 3]
        nav = " · ".join(f'<a href="/industry/{k}/{d}/">{ind_by[k]["emoji"]} {esc(ind_by[k]["label"])} ({len(inds[k])})</a>' for k in ik)
        pn = []
        if n + 1 < len(days):
            pn.append(f'<a href="/{days[n + 1]}/">← {fmt_day(days[n + 1])}</a>')
        if n > 0:
            pn.append(f'<a href="/{days[n - 1]}/">{fmt_day(days[n - 1])} →</a>')
        body = ('<section class="seo-sec"><h2>Top stories by Viral Score</h2><ol class="trend-list static">' + "".join(draft_li(x, "x") if i < 8 else seo_li(x) for i, x in enumerate(sts[:30])) + "</ol></section>"
                + (f'<h2>By industry</h2><p class="arch-days">{nav}</p>' if nav else "") + f'<p>{" · ".join(pn)}{" · " if pn else ""}<a href="/today/">All days</a> · <a href="/archive/{d}/">Full archive for {d}</a></p>')
        add(f"{d}", f"Viral Post Ideas Today ({fmt_day(d)}): Trending Stories", f"What went viral on {fmt_day(d)}: {len(sts)} trending stories across {len(inds)} industries, ranked by Viral Score with ready-to-post X drafts.",
            f"Viral Post Ideas Today ({fmt_day(d)})", f"{len(sts)} stories tracked on {fmt_day(d)} across {len(inds)} industries. Each one links to its original source and a page with post angles.", body)
        for k in ik:
            lab = ind_by[k]
            body = ('<section class="seo-sec"><ol class="trend-list static">' + "".join(draft_li(x, "x") if i < 5 else seo_li(x) for i, x in enumerate(inds[k][:20])) + "</ol></section>"
                    f'<p><a href="/{d}/">All industries on {fmt_day(d)}</a> · <a href="/industry/{k}/">{esc(lab["label"])} right now</a> · <a href="/ideas/x/{k}/">Post ideas for {esc(lab["label"])}</a></p>')
            add(f"industry/{k}/{d}", f"{lab['label']}: Trending Today ({fmt_day(d)}) | Viral Post Ideas", f"{len(inds[k])} {lab['label']} stories trending on {fmt_day(d)}, ranked by Viral Score, with ready-to-post X drafts for the top ones.",
                f"{lab['emoji']} {lab['label']} trending on {fmt_day(d)}", f"{len(inds[k])} stories in {esc(lab['label'])} on {fmt_day(d)}, each linking to its original source.", body,
                crumbs=[("Home", "/"), (lab["label"], f"/industry/{k}/"), (fmt_day(d), f"/industry/{k}/{d}/")])
    dl = "".join(f'<li><a class="t" href="/{d}/">Viral Post Ideas Today ({fmt_day(d)})</a><span class="m">{len(by_day[d])} stories</span></li>' for d in days)
    latest = (sorted(by_day[days[0]].values(), key=lambda x: -x["score"])[:10] if days else [])
    add("today", "Viral Post Ideas Today: Daily Trending Stories", "A dated page for every day of trending stories, plus one per industry: what went viral, ranked by Viral Score, with ready-to-post X drafts.",
        "Viral Post Ideas Today", "One page per day, and one per industry per day, kept in the archive. Open a day to see what went viral and copy a post idea.",
        '<section class="seo-sec"><h2>Latest day</h2><ol class="trend-list static">' + "".join(seo_li(x) for x in latest) + f'</ol></section><h2>All days</h2><ol class="trend-list static">{dl}</ol>')

    # ---- intent landing pages (live data)
    add("trending-topics-today", "Trending Topics Today: What's Going Viral Right Now", "The trending topics today across 22 industries, ranked by Viral Score from live public sources, each linking to its original story.",
        "Trending Topics Today", f"The {min(30, len(live))} highest-scoring stories right now, refreshed every 2 hours from {nsrc} live sources.",
        '<section class="seo-sec"><ol class="trend-list static">' + "".join(seo_li(x) for x in live[:30]) + "</ol></section>")
    add("what-to-post-on-linkedin-today", "What to Post on LinkedIn Today: Trending Story Ideas", "What to post on LinkedIn today: the most viral stories right now, each with a ready-to-edit LinkedIn draft and an Open in LinkedIn button.",
        "What to Post on LinkedIn Today", "Fifteen stories getting attention right now, each with a LinkedIn draft built from its real headline, source and coverage. Edit it, add your own view, then post.",
        '<section class="seo-sec"><ol class="trend-list static">' + "".join(draft_li(x, "li") for x in live[:15]) + "</ol></section>")
    add("trending-on-x-today", "Trending on X Today: Viral Stories and Post Ideas", "What's trending on X today: the most viral stories right now, each with a ready-to-edit X post under 280 characters and a Post on X button.",
        "Trending on X Today", "Twenty stories getting attention right now, each with an X post draft built from its real headline and coverage. The viralpostideas.com link is included.",
        '<section class="seo-sec"><ol class="trend-list static">' + "".join(draft_li(x, "x") for x in live[:20]) + "</ol></section>")
    # ---- /ideas/<platform>/<industry>/: ready-to-edit drafts for X, LinkedIn, Facebook, Threads and TikTok, built from each industry's live top stories
    def pf_draft(st, ind, pf):
        pub, link, cov, m = pub_of(st), f"{SITE_URL}/story/{st['slug']}/", cov_of(st), clean_metric(st)
        facts = cov or m
        if pf == "x":
            return x_text(st)
        if pf == "linkedin":
            return li_text(st)
        if pf == "facebook":
            return "\n".join([st["title"], "", f"Source: {pub}" + (f" ({st['date']})" if st.get("date") else "")] + ([facts] if facts else []) + ["", link])
        if pf == "threads":
            return (st["title"] + (f"\n\n{facts}" if facts else f"\n\nSource: {pub}"))[:470].rstrip() + f"\n\n{link}"
        return f"[HOOK, 0-3s] {st['title']}\n\n[BODY, 3-35s] Source: {pub}." + (f" {facts}." if facts else "") + f"\n\n[END] More at viralpostideas.com"
    plat_name = dict(PLATFORMS)
    for pf, pfl in PLATFORMS:
        for i in data["industries"]:
            items = sorted(i["items"], key=lambda x: -x["score"])[:8]
            blocks = "".join(f'<section class="seo-sec"><h2><a class="t" href="/story/{x["slug"]}/">{esc(x["title"])}</a></h2><p class="muted">{esc(pub_of(x))} · Viral Score {x["score"]}</p><pre class="draft">{esc(pf_draft(x, i, pf))}</pre></section>' for x in items)
            other = " · ".join(f'<a href="/ideas/{k}/{i["key"]}/">{lab}</a>' for k, lab in PLATFORMS if k != pf)
            blocks += f'<p>Other platforms: {other} · <a href="/industry/{i["key"]}/">{esc(i["label"])} trends</a> · <a href="/ideas/{pf}/">{pfl} ideas for all industries</a></p>'
            add(f"ideas/{pf}/{i['key']}", f"{pfl} Post Ideas for {i['label']}: Trending Today", f"{pfl} post ideas for {i['label']}: today's top trending stories with a ready-to-edit {pfl} draft each, linked to the original source.",
                f"{i['emoji']} {pfl} post ideas for {i['label']}", f"{len(items)} stories trending in {esc(i['label'])} right now, each with a {pfl} draft built from its real headline, source and coverage. Refreshed every build.", blocks)
        add(f"ideas/{pf}", f"{pfl} Post Ideas by Industry: What to Post Today", f"{pfl} post ideas for 22 industries, built from live trending stories and refreshed daily.",
            f"{pfl} post ideas by industry", f"Pick an industry for {pfl} drafts based on what is trending in it right now.",
            '<ol class="trend-list static">' + "".join(f'<li><a class="t" href="/ideas/{pf}/{i["key"]}/">{i["emoji"]} {pfl} post ideas for {esc(i["label"])}</a><span class="m">{esc(i["blurb"])}</span></li>' for i in data["industries"]) + "</ol>")
    add("ideas", "Post Ideas by Platform and Industry: X, LinkedIn, TikTok", "Post ideas for X, LinkedIn, Facebook, Threads and TikTok across 22 industries, built from live trending stories and refreshed daily.",
        "Post ideas by platform and industry", "Choose a platform, then an industry. Every draft is built from a real story and links to its original source.",
        "".join(f'<h2><a href="/ideas/{pf}/">{pfl} post ideas</a></h2><p class="arch-days">' + " · ".join(f'<a href="/ideas/{pf}/{i["key"]}/">{esc(i["label"])}</a>' for i in data["industries"]) + "</p>" for pf, pfl in PLATFORMS))

    # ---- /trending/<slug>/ entity pages: "Why is X trending?" for every Google Trends search and Wikipedia spike we have tracked (permanent, updated while active)
    for es, e in ENT.items():
        sts = sorted(e["stories"], key=lambda x: (x.get("first_seen") or x.get("seen") or "", x.get("seen") or ""))
        last = max(sts, key=lambda x: (x.get("seen") or "", x["score"]))
        peak = max(sts, key=lambda x: x["score"])
        ind = ind_by.get(last.get("ind")) or data["industries"][0]
        first_d = sts[0].get("first_seen") or sts[0].get("seen")
        topic = e["topic"]
        nw = last.get("news") or []
        lead = why_text(last) if nw else (last.get("note") or last["title"])
        tl = "".join(f'<li><b>{esc(x.get("first_seen") or x.get("seen"))}</b> <a href="/story/{x["slug"]}/">{esc(x["title"])}</a> <span class="muted">Viral Score {x["score"]}</span></li>' for x in sts[-12:])
        mv = last.get("mv") or {}
        sig = [f"Viral Score now {last['score']}/100 (peak {peak['score']}/100 on {esc(peak.get('seen') or '')})."]
        if clean_metric(last):
            sig.append(f"Signal: {esc(clean_metric(last))}.")
        if mv.get("long") or mv.get("txt"):
            sig.append("Rank history: " + esc(mv.get("long") or mv.get("txt")) + (f" · {esc(mv['peaktxt'])}" if mv.get("peaktxt") else "") + ".")
        if last.get("sb") and len(last["sb"]) == 5:
            sig.append("Score math: " + esc(breakdown(last)) + ".")
        srcs = "".join(f'<li><a href="{esc(n["u"])}" rel="noopener nofollow" target="_blank">{esc(n["h"])}</a> <span class="muted">({esc(n["s"])})</span></li>' for n in nw if n.get("u") and n.get("h"))
        if last.get("url"):
            srcs += f'<li><a href="{esc(last["url"])}" rel="noopener nofollow" target="_blank">Original: {esc(last["title"])}</a> <span class="muted">({esc(pub_of(last))})</span></li>'
        gt = '<p class="muted">Data source: <a href="https://www.google.com/trends" rel="noopener nofollow" target="_blank">Google Trends</a> (https://www.google.com/trends).</p>' if any((x.get("source") or "").startswith("Google Trends") for x in sts) else ""
        ang = "".join(f'<div class="angle"><b>{esc(n)}</b><pre class="draft">{esc(t)}</pre></div>' for n, t in post_angles(last, ind))
        body = (f'<h2>Why is {esc(topic)} trending?</h2><p>{esc(lead)} First seen on Viral Post Ideas {esc(first_d)}; last seen {esc(last.get("seen") or "")}. Category: <a href="/industry/{ind["key"]}/">{esc(ind["label"])}</a>.</p>'
                f'<h2>Timeline</h2><ol class="timeline">{tl}</ol><h2>Signals</h2><ul>' + "".join(f"<li>{x}</li>" for x in sig) + f"</ul><h2>Sources</h2><ul>{srcs}</ul>{gt}"
                f'<h2>Post ideas</h2><div class="angles">{ang}</div>'
                f'<p class="muted">Post ideas for {esc(ind["label"])}: ' + " · ".join(f'<a href="/ideas/{k}/{ind["key"]}/">{lab}</a>' for k, lab in PLATFORMS) + "</p>")
        add(f"trending/{es}", f"Why Is {topic} Trending?", trim_desc(f"Why {topic} is trending: {lead} First seen {first_d}, Viral Score peak {peak['score']}/100. Sources and post ideas."),
            f"Why is {topic} trending?", f"{len(sts)} tracked appearance{'s' if len(sts) != 1 else ''} since {esc(first_d)}.", body,
            crumbs=[("Home", "/"), (ind["label"], f"/industry/{ind['key']}/"), (f"Why is {topic} trending?", f"/trending/{es}/")])
    add("trending", "Why Is It Trending? Topics Tracked on Viral Post Ideas", "Every search and Wikipedia traffic spike we have tracked, with a timeline, signals, sources and post ideas for each. Updated while active, kept permanently.",
        "Why is it trending?", f"{len(ENT)} topics tracked, newest first. Each page keeps its timeline.",
        '<ol class="trend-list static">' + "".join(f'<li><a class="t" href="/trending/{es}/">Why is {esc(e["topic"])} trending?</a><span class="m">{max((x.get("seen") or "") for x in e["stories"])}</span></li>'
                                                   for es, e in sorted(ENT.items(), key=lambda kv: max((x.get("seen") or "") for x in kv[1]["stories"]), reverse=True)[:200]) + "</ol>")

    # ---- weekly reports /reports/YYYY-Www/ with an SVG chart and a CSV
    weeks = {}
    for st in story_meta:
        d0 = st.get("first_seen") or st.get("seen")
        try:
            iso = dt.datetime.strptime(d0, "%Y-%m-%d").isocalendar()
        except Exception:
            continue
        weeks.setdefault(f"{iso[0]}-W{iso[1]:02d}", []).append(st)
    wk_done = []
    for wk, sts in sorted(weeks.items(), reverse=True):
        if len(sts) < 20:
            continue
        top = sorted(sts, key=lambda x: -x["score"])[:15]
        cnt = {}
        for st in sts:
            cnt[st.get("ind")] = cnt.get(st.get("ind"), 0) + 1
        rows = sorted(((ind_by[k]["label"], n) for k, n in cnt.items() if k in ind_by), key=lambda x: -x[1])[:12]
        mx = max(n for _, n in rows) if rows else 1
        svg = (f'<svg viewBox="0 0 640 {len(rows) * 24 + 8}" role="img" aria-label="Stories tracked per industry, {wk}" width="100%">' +
               "".join(f'<text x="0" y="{18 + i * 24}" font-size="12" fill="#94a3b8">{esc(l)}</text><rect x="190" y="{6 + i * 24}" width="{int(430 * n / mx)}" height="16" rx="3" fill="#22d3ee"/>'
                       f'<text x="{196 + int(430 * n / mx)}" y="{18 + i * 24}" font-size="12" fill="#e2e8f0">{n}</text>' for i, (l, n) in enumerate(rows)) + "</svg>")
        days_in = sorted({x.get("first_seen") or x.get("seen") for x in sts})
        os.makedirs(f"dist/reports/{wk}", exist_ok=True)
        with open(f"dist/reports/{wk}/top-stories.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["rank", "first_seen", "title", "source", "industry", "viral_score", "page", "original_url"])
            for i, x in enumerate(sorted(sts, key=lambda x: -x["score"])[:200], 1):
                w.writerow([i, x.get("first_seen") or x.get("seen"), x["title"], pub_of(x), (ind_by.get(x.get("ind")) or {}).get("label", ""), x["score"], f"{SITE_URL}/story/{x['slug']}/", x.get("url", "")])
        body = (f'<h2>Stories tracked by industry</h2>{svg}<h2>Top 15 stories of the week</h2><ol class="trend-list static">' + "".join(seo_li(x) for x in top) + "</ol>"
                f'<p><a href="/reports/{wk}/top-stories.csv">Download the top 200 stories as CSV</a> · Days covered: {esc(", ".join(days_in))}.</p>')
        add(f"reports/{wk}", f"Weekly Viral Report {wk}: Top Trending Stories", f"The week's most viral stories ({wk}): {len(sts)} stories tracked across {len(cnt)} industries, with a chart and a downloadable CSV.",
            f"Weekly viral report {wk}", f"{len(sts)} stories first seen in ISO week {wk}.", body)
        wk_done.append(wk)
    add("reports", "Weekly Viral Reports: Trending Stories by Week", "Weekly reports on what went viral: top stories, a chart by industry and a CSV download for every week.", "Weekly viral reports",
        "One report per week with a chart and a CSV.", '<ol class="trend-list static">' + "".join(f'<li><a class="t" href="/reports/{w}/">Weekly viral report {w}</a></li>' for w in wk_done) + "</ol>")

    # ---- Google News sitemap (stories dated in the last 48 hours); the regular sitemap stays as is
    d0 = dt.datetime.strptime(day, "%Y-%m-%d").date()
    news = []
    for st in story_meta:
        pd = st.get("date") if re.match(r"\d{4}-\d{2}-\d{2}$", st.get("date") or "") else (st.get("first_seen") or st.get("seen"))
        try:
            age = (d0 - dt.datetime.strptime(pd, "%Y-%m-%d").date()).days
        except Exception:
            continue
        if 0 <= age <= 2:
            news.append((pd, st))
    news.sort(key=lambda x: (x[0], x[1].get("score") or 0), reverse=True)
    open("dist/news-sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">' +
        "".join(f'<url><loc>{SITE_URL}/story/{st["slug"]}/</loc><news:news><news:publication><news:name>Viral Post Ideas</news:name><news:language>en</news:language></news:publication>'
                f'<news:publication_date>{pd}</news:publication_date><news:title>{html.escape(st["title"], quote=False)}</news:title></news:news></url>' for pd, st in news[:1000]) + "</urlset>\n")

    # ---- methodology
    wl = "".join(f"<li><b>{lab}</b>: {p}% of the score</li>" for lab, p in zip(WLAB, WPCT))
    meth = (f'<h2>What the Viral Score is</h2><p>The Viral Score runs from 0 to 100 and estimates how likely a story is to keep spreading. It is a Weighted Acceleration Score computed by plain, deterministic code, not a guess by a language model and not a guarantee of results.</p>'
            f'<h2>What goes into it</h2><ul>{wl}</ul>'
            '<p>Velocity looks at engagement and how fast a story is climbing our 2-hour rank snapshots. Cross-source counts how many independent publishers or platforms carry the same story. Attention growth uses search and traffic spikes such as Google Trends and Wikipedia pageviews. Freshness rewards recent stories. Outlier flags unusually large jumps compared with a source\'s normal range.</p>'
            f'<h2>Where the stories come from</h2><p>Viral Post Ideas rebuilds every 2 hours from free public data: official public RSS feeds from major publishers, Google Trends, Wikipedia pageviews, Bluesky, Mastodon, government feeds and app charts ({nsrc} sources answered in the latest build). The Breaking News page also refreshes live every 5 minutes.</p>'
            '<h2>What we keep and what we write</h2><p>We keep only the factual headline, the publisher name, the publication time and a link to the publisher\'s own article. Post drafts and angles are written by our own templates from those facts; nothing is copied from the articles. Always read the source before posting and add your own view.</p>'
            '<h2>Categories</h2><p>Each story has exactly one primary category, chosen by keyword rules on the headline plus the source’s natural home (for example, a sports outlet’s story goes to Sports). Other matching industries are shown only as tags. Stories never appear twice across industries.</p><h2>Google Trends</h2><p>Search-spike stories use Google’s public Trends RSS feed. Data source: <a href="https://www.google.com/trends" rel="noopener nofollow" target="_blank">Google Trends</a> (https://www.google.com/trends). Google allows use of Trends information subject to its Terms of Service with attribution.</p><h2>Archive policy</h2><p>Every story page stays live and in the sitemap, so you can still find what trended last week. Each page shows when we first and last saw the story.</p>'
            '<h2>Limits</h2><p>Scores describe attention we can measure from public data. They do not judge whether a story is true, important or right for your audience.</p>'
            '<p><a href="/sources/">See each source and how it did on the latest run →</a></p>')
    add("methodology", "Methodology: How the Viral Score Works | Viral Post Ideas", "How Viral Post Ideas scores stories from 0 to 100: the five weighted signals, the public sources we use, what we store and how often it refreshes.",
        "Methodology: how the Viral Score works", "What the score measures, where the data comes from and what we do and do not do with it.", meth)

    # ---- embeddable widget
    wid = "".join(f'<li><a href="{SITE_URL}/story/{x["slug"]}/" target="_blank" rel="noopener">{esc(x["title"])}</a><span>{esc(pub_of(x))} · {x["score"]}</span></li>' for x in live[:8])
    os.makedirs("dist/embed/widget", exist_ok=True)
    open("dist/embed/widget/index.html", "w").write(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex, follow">'
        f'<link rel="canonical" href="{SITE_URL}/embed/"><title>Trending now | Viral Post Ideas</title><style>body{{margin:0;font:14px/1.4 system-ui,sans-serif;background:#fff;color:#0f172a}}h1{{font-size:15px;margin:0;padding:10px 12px;background:#0f172a;color:#22d3ee}}'
        'ol{{margin:0;padding:6px 12px 0 30px}}li{{padding:6px 0;border-bottom:1px solid #e2e8f0}}a{{color:#0f172a;text-decoration:none;font-weight:600}}a:hover{{text-decoration:underline}}span{{display:block;color:#64748b;font-size:12px}}'
        'p{{margin:0;padding:8px 12px;font-size:12px;color:#475569}}p a{{color:#0e7490}}</style></head><body>'
        f'<h1>🔥 Trending now</h1><ol>{wid}</ol><p>Powered by <a href="{SITE_URL}/" target="_blank" rel="noopener">Viral Post Ideas</a> · updated {esc(upd_txt)}</p></body></html>'.replace("{{", "{").replace("}}", "}"))
    open("dist/embed/widget.js", "w").write(
        '(function(){var s=document.currentScript;if(!s)return;var f=document.createElement("iframe");f.src="' + SITE_URL + '/embed/widget/";'
        'f.width=s.getAttribute("data-width")||"340";f.height=s.getAttribute("data-height")||"460";f.loading="lazy";f.title="Trending now from Viral Post Ideas";'
        'f.style.cssText="border:1px solid #e2e8f0;border-radius:12px;max-width:100%";s.parentNode.insertBefore(f,s);})();\n')
    snip_if = f'<iframe src="{SITE_URL}/embed/widget/" width="340" height="460" loading="lazy" title="Trending now from Viral Post Ideas" style="border:1px solid #e2e8f0;border-radius:12px;max-width:100%"></iframe>'
    snip_js = f'<script async src="{SITE_URL}/embed/widget.js" data-width="340" data-height="460"></script>'
    add("embed", "Embed a Trending Now Widget on Your Site | Viral Post Ideas", "Free embeddable Trending now widget: the top viral stories, refreshed every 2 hours. Paste one snippet; it links back to viralpostideas.com.",
        "Embed the Trending Now widget", "Show the eight most viral stories on your own site, free. Please keep the attribution link in the widget.",
        '<h2>Option 1: script snippet</h2><pre class="draft">' + esc(snip_js) + '</pre><h2>Option 2: iframe</h2><pre class="draft">' + esc(snip_if) + '</pre><h2>Preview</h2>' + snip_if +
        '<p class="muted">The widget updates itself with every site rebuild. Story links open on viralpostideas.com in a new tab.</p>')
    return out


def phase2_pages(data, allitems, fill, upd):
    """Discovery hubs, /on-this-day/, RSS feeds. Returns the URLs that are indexable (>= 3 live entries)."""
    items = list(allitems.values())
    ind_lab = {i["key"]: (i["emoji"] + " " + i["label"]) for i in data["industries"]}
    upd_txt = upd.strftime("%b %d, %Y %H:%M UTC")
    out, counts = [], {}
    scripts = f'<script src="/hubs.js?v={upd.strftime("%Y%m%d%H%M")}"></script>'
    for key, label, sub, intro, _, _ in P.HUBS:
        if key == "on-this-day":
            otd = MEM.get("otd") or {"events": []}
            evs = otd.get("events", [])
            body = "".join(
                f'<li class="otd"><b class="yr">{ev["year"]}</b> <span>{esc(ev["text"])}</span> <a href="{esc(ev["url"])}" rel="noopener" target="_blank">Wikipedia ↗</a>'
                f'<div class="hooks">' + "".join(f'<div class="hook"><span>{esc(h)}</span><button type="button" class="ghost sm" data-copy="{esc(h + chr(10) + chr(10) + SITE_URL + "/on-this-day/")}">Copy</button>{share_row(h + chr(10) + chr(10) + SITE_URL + "/on-this-day/")}</div>' for h in P.otd_hooks(ev, otd["date"])) +
                "</div></li>" for ev in evs)
            body = f'<ol class="trend-list static otd-list">{body}</ol>' if evs else "<p>No events loaded this refresh. Check back soon.</p>"
            n = len(evs)
            intro_t = (f"{n} notable events that happened on {esc(otd.get('date', 'this day'))} in history, each with three ready-to-post hooks. "
                       "History posts are evergreen engagement: anniversaries give your audience a reason to reply with what they remember.")
            foot = '<p class="muted">Event summaries are from Wikipedia\'s "Selected anniversaries" via the Wikimedia Feed API, licensed <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener" target="_blank">CC BY-SA 4.0</a>; each links to its Wikipedia article. Hooks are written by Viral Post Ideas.</p>'
            title = f"On This Day ({otd.get('date', '')}): Historical Events + Ready-to-Post Hooks | Viral Post Ideas"
            desc = f"What happened on {otd.get('date', 'this day')} in history: {n} notable events with copy-ready social media hooks. Refreshed daily."
        else:
            hits = P.hub_items(key, items)
            if key == "breaking-trends":  # lead with mainstream major-publisher breaking news (multi-publisher first)
                news = [h for h in data.get("home", []) if h.get("kind") == "headline"]
                ids = {h["id"] for h in news}
                hits = (news + [h for h in hits if h["id"] not in ids and not home_niche(h)])[:30]
            n = len(hits)
            movers = [it for it in hits if ((it.get("mv") or {}).get("d") or 0) > 0 or (it.get("mv") or {}).get("new")][:5]
            srcs = {}
            for it in hits:
                srcs[it["source"].split(" · ")[0]] = srcs.get(it["source"].split(" · ")[0], 0) + 1
            mix = ", ".join(f"{k} ({v})" for k, v in sorted(srcs.items(), key=lambda kv: -kv[1])[:4])
            inds = sorted({it.get("ind") for it in hits if it.get("ind") in ind_lab})
            top = hits[0] if hits else None
            intro_t = esc(intro) + (f" Right now: <b>{n}</b> live stories from {esc(mix)}." if n else " Nothing qualifies this refresh; check back after the next update.")
            if top:
                intro_t += f' Leading the list: <a href="/story/{top["slug"]}/">{esc(top["title"])}</a> (Viral Score {top["score"]}).'
            body = ""
            if movers:
                body += '<section class="mv-sec"><h2>Top movers</h2><ol class="trend-list static">' + "".join(hub_li(it) for it in movers) + "</ol></section>"
            if hits:
                body += f'<section class="mv-sec"><h2>{esc(sub)}</h2><ol class="trend-list static">' + "".join(hub_li(it) for it in hits) + "</ol></section>"
            if inds:
                body += '<h2>Related industries</h2><div class="ind-nav">' + "".join(f'<a href="/industry/{k}/">{esc(ind_lab[k])}</a>' for k in inds) + "</div>"
            foot = ""
            title = f"{label.split(' ', 1)[1]}: {sub} | Viral Post Ideas"
            desc = f"{intro} Refreshed every 2 hours with Viral Scores, rank movement and ready-to-post drafts."[:300]
        idx = n >= P.HUB_MIN
        counts[key] = n
        write_page(fill, key, title, desc, label, intro_t, body, "index, follow" if idx else "noindex, follow", foot, scripts if key == "on-this-day" else "")
        if idx:
            out.append(f"{SITE_URL}/{key}/")
    # ---- /breaking-news/: fresh stories from breaking-news services, newest first
    brk = sorted([h for h in data.get("breaking", []) if h.get("slug")], key=lambda h: (h.get("brk_age_h") or 0, -h["score"]))
    bn = len(brk)
    bsrc = sorted({(h.get("source") or "").split(" · ")[0] for h in brk})
    body = brk_block(data, upd, 0) + ((f'<section class="mv-sec brk-archive"><h2>Stories from the latest site build</h2><ol class="trend-list static">' + "".join(hub_li(h) for h in brk) + "</ol></section>") if brk else "")
    intro_b = ("Fresh hard-news headlines from national news services (BBC, ABC, CBS, NBC, CNN, TMZ, Fox, NPR, The Guardian, The New York Times, The Washington Post, Sky News, New York Post, Washington Examiner, The Washington Times, National Review, The Daily Wire, The Hill, Politico, CNBC, Axios, PBS NewsHour and The Wall Street Journal), "
               "newest first. A story wears the 🚨 Breaking badge while its latest report is under 8 hours old." +
               (f" Right now: <b>{bn}</b> live stories from {esc(', '.join(bsrc[:6]))}." if bn else " Nothing qualifies this refresh; check back after the next update."))
    write_page(fill, "breaking-news", "Breaking News Today: Latest Headlines from Major News Services | Viral Post Ideas",
               "Breaking news from BBC, ABC, CBS, NBC, CNN, TMZ, Fox, NPR, The Guardian and more, with ready-to-post drafts. LIVE: updates every 5 minutes.", "🚨 Breaking News", intro_b, body,
               "index, follow" if bn >= P.HUB_MIN else "noindex, follow", "", f'<script src="/breaking-live.js?v={upd.strftime("%Y%m%d%H%M")}"></script>')
    counts["breaking-news"] = bn
    if bn >= P.HUB_MIN:
        out.append(f"{SITE_URL}/breaking-news/")
    # ---- RSS: all stories, daily digest, per topic x minimum score
    live = sorted(items, key=lambda x: -x["score"])
    open("dist/feed.xml", "w").write(P.rss("Viral Post Ideas: most viral stories right now", f"{SITE_URL}/feed.xml",
                                           "The most viral stories across 22 industries, refreshed every 2 hours.", live[:30], SITE_URL, why_text, upd))
    os.makedirs("dist/feeds", exist_ok=True)
    daily = P.rss("Viral Post Ideas: daily viral digest", f"{SITE_URL}/feeds/daily.xml", "Today's 10 most viral stories, one batch per day.", live[:10], SITE_URL, why_text, upd)
    day = upd.strftime("%Y-%m-%d")
    daily = re.sub(r'<guid isPermaLink="true">([^<]+)</guid>', lambda m: f'<guid isPermaLink="false">{m.group(1)}#{day}</guid>', daily)
    open("dist/feeds/daily.xml", "w").write(daily)
    nfeeds = 2
    for k, lab, _ in P.TOPICS:
        for mn in (70, 80):
            sel = [it for it in live if P.topic_of(it, k) and it["score"] >= mn][:25]
            open(f"dist/feeds/{k}-{mn}.xml", "w").write(P.rss(f"Viral Post Ideas alerts: {lab}, Viral Score {mn}+", f"{SITE_URL}/feeds/{k}-{mn}.xml",
                                                              f"New {lab} stories scoring {mn}+ on Viral Post Ideas' Viral Score.", sel, SITE_URL, why_text, upd))
            counts[f"feed:{k}-{mn}"] = len(sel)
            nfeeds += 1
    MEM["phase2_counts"] = counts
    print("phase2:", counts)
    return out


def render(data, archive=None):
    archive = archive or {}
    if os.path.exists("dist"):
        shutil.rmtree("dist")
    shutil.copytree("site", "dist")
    os.remove("dist/_industry.html")
    os.remove("dist/_movers.html")
    os.remove("dist/_hub.html")
    os.makedirs("dist/data", exist_ok=True)
    with open("dist/data/trends.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    upd = dt.datetime.strptime(data["updated"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    upd_txt = upd.strftime("%b %d, %Y %H:%M UTC")
    allitems = {}
    for ind in data["industries"]:
        for it in ind["items"]:
            allitems.setdefault(it["id"], it)
    for it in (data.get("home") or []) + (data.get("breaking") or []):  # homepage-only stories (major-publisher headlines) need their own /story/<slug>/ page too
        if it.get("slug"):
            allitems.setdefault(it["id"], it)
    top = sorted(allitems.values(), key=lambda x: -x["score"])[:10]
    seo = ('<h2>Trending now by industry</h2><section class="seo-sec"><h2>Most viral right now</h2><ol>' + "".join(item_li(it, it["ind"]) for it in top) + "</ol></section>" +
           "".join(f'<section class="seo-sec"><h2><a href="/industry/{i["key"]}/">{i["emoji"]} {esc(i["label"])}</a></h2><ol>' +
                   "".join(item_li(it, i["key"]) for it in i["items"][:3]) + "</ol></section>" for i in data["industries"]))
    nsrc = sum(1 for s in data["sources"] if s["ok"])
    rep = {"{{UPDATED}}": esc(upd_txt), "{{SITE_URL}}": SITE_URL, "{{NIND}}": str(len(data["industries"])), "{{NSRC}}": str(nsrc),
           "{{HUBNAV}}": HUBNAV, "{{TOPNAV}}": TOPNAV, "{{ALERTS}}": ""}

    BUILD_ID = upd.strftime("%Y%m%d%H%M") + "i"

    def fill(t):
        t = t.replace("{{OGIMAGE}}", og_image_tags("/og-default.png", "Viral Post Ideas"))
        for a, b in rep.items():
            t = t.replace(a, b)
        for a in ("/styles.css", "/templates.js", "/app.js", "/alerts.js", "/breaking-live.js"):
            t = t.replace(f'"{a}"', f'"{a}?v={BUILD_ID}"')
        return t
    tpl = fill(open("site/index.html").read())
    ds = lambda d: json.dumps(d, separators=(",", ":")).replace("</", "<\\/")
    home_hero = (f'<section class="hero wrap">\n  <h1>See what\'s going viral right now. Post about it before everyone else does.</h1>\n'
                 f'  <p>Live breakout searches, traffic spikes, trending debates and market moves from {nsrc} free public sources, sorted into {len(data["industries"])} industries and scored for viral potential. '
                 f'Pick a story and get Twitter/X, Facebook, and LinkedIn posts, hot takes, threads, polls, and newsletter blurbs written for you.</p>\n'
                 f'  <div class="stats"><span><b id="statStories">{len(allitems)}</b> stories</span><span><b>{len(data["industries"])}</b> industries</span><span><b>{nsrc}</b> live sources</span><span>Trend scores refreshed {esc(upd_txt)}</span><span>Breaking news refreshes every 5 min</span></div>\n'
                 f'  <p class="movers-link"><a class="x" href="/biggest-movers/">📈 Today\'s Biggest Movers: rank climbers, new breakouts, attention surges →</a></p>\n  <p class="try-tally" data-loading="1" aria-live="polite">0 people have tried this tool</p>\n</section>')
    _top10 = [x for x in (data.get("home") or top) if x.get("slug")][:10]
    home = {"{{TITLE}}": esc(HOME_TITLE), "{{PICKED}}": pick_html(_top10[0]) if _top10 else "Pick any story to generate posts.",
            "{{DESC}}": esc(HOME_DESC),
            "{{CANON}}": SITE_URL + "/", "{{OGTITLE}}": esc(HOME_TITLE),
            "{{OGDESC}}": "Breakout stories in 22 industries, scored for viral potential, with scroll-stopping post drafts ready to go.", "{{OGTYPE}}": "website",
            "{{STORY_JSON}}": "", "{{ROBOTS}}": "index, follow", "{{EXTRA_META}}": og_image_tags("/og-default.png", "Viral Post Ideas: what's going viral right now") +
            ld_script({"@context": "https://schema.org", "@type": "WebSite", "name": "Viral Post Ideas", "url": SITE_URL + "/", "description": HOME_DESC, "inLanguage": "en"},
                      ld_itemlist("Trending now on Viral Post Ideas", [(x["title"], f"/story/{x['slug']}/") for x in _top10]))}
    og_card("dist/og-default.png", None)
    page_alerts = ALERTS_HTML
    page = tpl
    for a, b in home.items():
        page = page.replace(a, b)
    page = page.replace("<!--ALERTS-->", page_alerts).replace("{{BREAKING}}", brk_block(data, upd, 6)).replace("{{HERO}}", home_hero).replace("{{SEO_LISTS}}", seo).replace("{{DATA}}", ds(data))
    h0 = (data.get("home") or top)[0]
    open("dist/index.html", "w").write(page)
    sub = open("site/_industry.html").read()
    urls = [SITE_URL + "/", SITE_URL + "/biggest-movers/", SITE_URL + "/sources/"]
    movers_page(data, allitems, fill, upd_txt)
    urls += phase2_pages(data, allitems, fill, upd)
    nav = "".join(f'<a href="/industry/{i["key"]}/">{i["emoji"]} {esc(i["label"])}</a>' for i in data["industries"])
    for i in data["industries"]:
        os.makedirs(f"dist/industry/{i['key']}", exist_ok=True)
        p = (fill(sub).replace("{{LABEL}}", esc(i["label"])).replace("{{EMOJI}}", i["emoji"]).replace("{{BLURB}}", esc(i["blurb"])).replace("{{KEY}}", i["key"])
             .replace("{{ITEMS}}", "".join(item_li(it, i["key"]) for it in i["items"])).replace("{{NAV}}", nav)
             .replace("{{FIRST}}", "/story/" + sorted(i["items"], key=lambda c: -c["score"])[0]["slug"] + "/"))
        p = p.replace("</body>", ld_script(ld_breadcrumb([("Home", "/"), (i["label"], f"/industry/{i['key']}/")]),
                      ld_itemlist(i["label"] + " trending now", [(x["title"], f"/story/{x['slug']}/") for x in i["items"][:25]])) + "\n</body>", 1)
        open(f"dist/industry/{i['key']}/index.html", "w").write(p)
        urls.append(f"{SITE_URL}/industry/{i['key']}/")
    rows = "".join(f'<tr><td>{esc(s["name"])}</td><td>{"✅ live" if s["ok"] else "⏸ skipped this run"}</td><td>{s["items"]}</td></tr>' for s in data["sources"])
    _dir, _nsrc_listed = sources_directory(data["industries"])
    print(f"Sources page: {_nsrc_listed} sources listed")
    open("dist/sources/index.html", "w").write(fill(open("site/sources/index.html").read()).replace("{{SRC_ROWS}}", rows).replace("<!--DIRECTORY-->", _dir))
    day = upd.strftime("%Y-%m-%d")

    # ---- story pages: /story/<slug>/ for every current story plus recently seen ones (the archive)
    live_ids = set(allitems)
    persist = load_persistent()
    stories = {}
    for slug, a in persist.items():
        if not S.dropped(a) and not S.banned(a):
            stories[a["id"]] = S.scrub_removed(dict(a))
    for a in archive.values():
        if not S.banned(a):
            stories.setdefault(a["id"], S.scrub_removed(dict(a)))
    for it in allitems.values():
        prev = stories.get(it["id"], {})
        stories[it["id"]] = dict(it) | {"seen": day, "first_seen": prev.get("first_seen") or prev.get("seen") or day}
        if not stories[it["id"]].get("sum") and prev.get("sum"):
            stories[it["id"]]["sum"] = prev["sum"]   # keep a stored publisher excerpt when this run's feed item has none
    ranked = sorted(stories.values(), key=lambda x: (x["id"] in live_ids, x.get("seen", ""), x["score"]), reverse=True)[:PERSIST_MAX]  # oldest pruned only if the cap is ever reached
    keep, slug_seen = [], set()
    for st in ranked:  # one page per slug (a story that came back with a new title keeps its URL; newest wins)
        if st["slug"] not in slug_seen:
            slug_seen.add(st["slug"])
            keep.append(st)
    # Dec 14 2026: archived stories keep the category they were given when first seen; re-check the ones filed under Consumer Products & Recalls
    # only because of the memory verb "recalls" (e.g. "star recalls heartbreaking moment"). URLs do not change.
    _fixed = 0
    for st in keep:
        if st.get("ind") == "consumer-products-recalls" and I.MEMORY_RECALL.search(st.get("title") or ""):
            ranked_i = [k for k, _ in I.classify(st.get("topic") or st["title"], st.get("ctx", ""), st.get("hint"), st.get("weak", "")) if k != "consumer-products-recalls"]
            if not ranked_i and (st.get("source") or "").startswith(("Page Six", "TMZ", "E! News", "People", "Variety", "Deadline", "New York Post", "Entertainment")):
                ranked_i = ["entertainment-pop-culture"]   # celebrity memory stories with no other keyword
            if not ranked_i and re.search(r"\b(house|senate|congress\w*|court|judge|hearing|testimony|intel)\b", st["title"], re.I):
                ranked_i = ["legal-policy"]
            if not ranked_i:
                ranked_i = ["media-creator-economy"]   # no keyword at all: not a product recall
            if ranked_i:
                st["ind"] = ranked_i[0]
                _fixed += 1
    print(f"Archive categories corrected (memory-verb recalls): {_fixed}")
    ind_by_key = {i["key"]: i for i in data["industries"]}
    ENT.clear()
    for _st in keep:
        _es = ent_slug(_st)
        if _es:
            ENT.setdefault(_es, {"topics": {}, "stories": []})
            ENT[_es]["stories"].append(_st)
            ENT[_es]["topics"][_st["topic"]] = ENT[_es]["topics"].get(_st["topic"], 0) + 1
    for _es, _e in ENT.items():
        _e["topic"] = re.sub(r"^the ", "", max(_e["topics"], key=_e["topics"].get).strip(), flags=re.I)
    story_urls, thin = [], []
    story_meta = []
    rel_buckets = {}
    for _st in keep:
        rel_buckets.setdefault(_st.get("ind") or data["industries"][0]["key"], []).append((_st, _kw(_st["title"])))

    def related_stories(st, key, skip, n=6):
        """Same-industry stories (live + archived) ranked by shared title keywords, then recency; skips ones the page already links to."""
        mine = _kw(st["title"])
        cands = [(len(mine & kw), o) for o, kw in rel_buckets.get(key, []) if o["slug"] != st["slug"] and o["slug"] not in skip]
        cands.sort(key=lambda c: (-c[0], -(c[1].get("score") or 0)))
        pick = [o for sc, o in cands if sc > 0][:n]
        if len(pick) < n:
            pick += [o for sc, o in sorted(cands, key=lambda c: (c[1].get("seen", ""), c[1].get("score") or 0), reverse=True) if o not in pick][:n - len(pick)]
        return pick
    og_jobs = []
    for st in keep:
        ind = ind_by_key.get(st.get("ind")) or data["industries"][0]
        url = f"{SITE_URL}/story/{st['slug']}/"
        title = st["title"]   # the story headline itself (share previews and browser tabs show the headline)
        desc = story_desc(st, ind) if st.get("note") else st["title"]
        old = "" if st["id"] in live_ids else f'<p class="muted arch-badge">🗄️ Archived from <a href="/archive/{esc(st.get("seen", ""))}/">{esc(st.get("seen", ""))}</a> · <a href="/">See today\'s trending stories</a> · <a href="/archive/">Story archive</a></p>'
        hero = (f'<section class="hero wrap">\n  <p class="muted"><a href="/">Viral Post Ideas</a> › <a href="/industry/{ind["key"]}/">{ind["emoji"]} {esc(ind["label"])}</a></p>\n'
                f'  <h1>{esc(st["title"])}</h1>\n  {why_html(st)}{summary_html(st)}{story_facts(st, ind)}<p>Pick a draft style below and post about it.</p>{old}\n'
                f'  <div class="stats"><span><b>{st["score"]}</b> viral score</span><span><b id="statStories">{len(allitems)}</b> stories tracked</span><span>{esc(st["metric"])}</span><span>Source: <a href="{esc(st["url"])}" rel="noopener nofollow" target="_blank">{esc(st["source"])}</a></span>'
                f'{"<span>" + esc(st["date"]) + "</span>" if st.get("date") else ""}</div>\n'
                f'  {badges_html(st)}{("<p class=" + chr(34) + "sbx" + chr(34) + "><b>Viral Score math:</b> " + esc(breakdown(st)) + "</p>") if st.get("sb") else ""}'
                f'{("<p class=" + chr(34) + "statline" + chr(34) + ">📈 " + esc(st["stat"]) + "</p>") if st.get("stat") else ""}\n'
                f'  {context_html(st)}\n</section>')
        rel = [x for x in ind["items"] if x["id"] != st["id"]][:8]
        rel_skip = {x["slug"] for x in ind["items"][:8]} | {x["slug"] for x in (data.get("home") or [])[:7] if x.get("slug")}
        relx = related_stories(st, st.get("ind") or ind["key"], rel_skip)
        related = ('<h2>Related stories</h2><section class="seo-sec"><ol>' + "".join(
            f'<li><a class="t" href="/story/{o["slug"]}/">{esc(o["title"])}</a><span class="m">{esc((o.get("source") or "").split(" · ")[0])}{" · " + esc(o.get("seen", "")) if o.get("seen") else ""}</span></li>' for o in relx) +
            '</ol></section>') if relx else ""
        more = (f'<h2>More {esc(ind["label"])} stories trending now</h2><section class="seo-sec"><ol>' + "".join(item_li(x, ind["key"]) for x in rel) +
                f'</ol></section><p><a href="/industry/{ind["key"]}/">All {esc(ind["label"])} trends →</a></p>') if rel else ""
        top_now = [x for x in (data.get("home") or []) if x.get("slug") and x["id"] != st["id"]][:6]
        more += ((f'<h2>Trending on Viral Post Ideas today</h2><section class="seo-sec"><ol>' + "".join(item_li(x, x.get("ind", "")) for x in top_now) + "</ol></section>") if top_now else "")
        more = story_extra(st, ind, relx, st["id"] in live_ids, ind_by_key) + related + more
        more += (f'<p><a href="/">Today\'s trending stories →</a> · <a href="/archive/">Story archive</a> · '
                 f'<a href="/archive/{esc(st.get("seen", day))}/">Stories from {esc(st.get("seen", day))}</a></p>')
        slice_ = {"site": data["site"], "updated": data["updated"], "sources": data["sources"],
                  "industries": [{k: v for k, v in ind.items() if k != "items"} | {"items": [x for x in ind["items"] if x["id"] != st["id"]][:11] + [{k: st[k] for k in st if k not in ("seen",)}]}]}
        pg = tpl
        for a, b in {"{{TITLE}}": esc(title), "{{DESC}}": esc(desc), "{{CANON}}": url, "{{OGTITLE}}": esc(st["title"]),
                     "{{OGDESC}}": esc(og_desc(st)), "{{OGTYPE}}": "article",
                     "{{STORY_JSON}}": '<script id="story-id" type="application/json">' + ds(st["id"]) + "</script>", "{{PICKED}}": pick_html(st),
                     "{{ROBOTS}}": "index, follow",
                     "{{EXTRA_META}}": f'<meta property="article:modified_time" content="{esc(data["updated"] if st["id"] in live_ids else st.get("seen", day))}">' + og_image_tags(f"/og/story/{st['slug']}.png", st["title"])}.items():
            pg = pg.replace(a, b)
        pg = pg.replace("</head>", ld_script(
            ld_breadcrumb([("Home", "/"), (ind["label"], f"/industry/{ind['key']}/"), (st["title"], f"/story/{st['slug']}/")]),
            *([ld_itemlist("Related stories", [(o["title"], f"/story/{o['slug']}/") for o in relx])] if relx else [])) + "\n</head>", 1)
        pg = pg.replace("{{BREAKING}}", "").replace("{{HERO}}", hero).replace("{{SEO_LISTS}}", more).replace("{{DATA}}", ds(slice_))
        og_jobs.append((f"dist/og/story/{st['slug']}.png", st))
        os.makedirs(f"dist/story/{st['slug']}", exist_ok=True)
        open(f"dist/story/{st['slug']}/index.html", "w").write(pg)
        story_urls.append((url, st.get("seen", day)))
        if not enriched(st):
            thin.append(url)
        story_meta.append(st)
    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(lambda j: og_card(*j), og_jobs))
    print(f"og cards: {len(og_jobs)} story PNGs in {time.time() - t0:.1f}s")
    idmap = {st["id"]: st["slug"] for st in ranked if st["slug"] in slug_seen}  # every id ever issued for a live permalink
    json.dump(idmap, open("dist/data/idmap.json", "w"), separators=(",", ":"))
    json.dump({"updated": data["updated"], "stories": [st for st in ranked if st["slug"] in slug_seen]}, open("dist/data/archive.json", "w"), separators=(",", ":"))
    # Compact url/title -> slug index of every archived story page, used by /api/breaking-news so live Breaking News
    # cards (incl. the new conservative and general outlets) link to their permanent archived /story/ page whenever one exists.
    _idx = {"u": {}, "t": {}}
    for st in ranked:
        if st.get("slug") and st["slug"] in slug_seen:
            if st.get("url"):
                _idx["u"].setdefault(st["url"].split("#")[0], st["slug"])
            for n in st.get("news") or []:
                if isinstance(n, dict) and n.get("u"):
                    _idx["u"].setdefault(n["u"].split("#")[0], st["slug"])
            if st.get("title"):
                _idx["t"].setdefault(st["title"].lower().strip(), st["slug"])
    json.dump(_idx, open("dist/data/story-index.json", "w"), separators=(",", ":"), ensure_ascii=False)
    shutil.copy("worker/_worker.js", "dist/_worker.js")
    # Keep a recent MSN snapshot for the live Breaking News worker. Google News often returns 503
    # to the live worker, and MSN has no public RSS of its own. Refresh the snapshot when this build got MSN.
    try:
        _msn = [r for r in S.PUB_ROWS if r.get("pub") == "MSN" and r.get("when")]
        if _msn:
            _msn.sort(key=lambda r: r["when"], reverse=True)
            _payload = {"at": int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000), "items": [
                {"title": r["t"], "url": r["u"], "source": "MSN", "t": int(r["when"].replace(tzinfo=dt.timezone.utc).timestamp() * 1000), "x": ""}
                for r in _msn[:60]
            ]}
            os.makedirs("dist/data", exist_ok=True)
            json.dump(_payload, open("dist/data/msn-fallback.json", "w"), ensure_ascii=False)
    except Exception as _e:
        print("MSN fallback snapshot skipped:", _e)
    for _pub, _file in (("Newsmax", "newsmax-fallback.json"), ("Just the News", "jtn-fallback.json")):
        try:
            _rows = [r for r in S.PUB_ROWS if r.get("pub") == _pub and r.get("when") and "news.google.com" in (r.get("u") or "")]
            if _rows:
                _rows.sort(key=lambda r: r["when"], reverse=True)
                _payload = {"at": int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000), "items": [
                    {"title": r["t"], "url": r["u"], "source": _pub, "t": int(r["when"].replace(tzinfo=dt.timezone.utc).timestamp() * 1000), "x": ""}
                    for r in _rows[:60]
                ]}
                os.makedirs("dist/data", exist_ok=True)
                json.dump(_payload, open("dist/data/" + _file, "w"), ensure_ascii=False)
        except Exception as _e:
            print(_pub, "fallback snapshot skipped:", _e)
    open("dist/_routes.json", "w").write('{"version":1,"include":["/","/api/*","/story/*","/og/story/*","/sitemap.xml","/news-sitemap.xml","/redeem","/redeem/","/redeem/index.html"],"exclude":[]}\n')
    persist_out = {}
    for st in story_meta:
        persist_out[st["slug"]] = st
    os.makedirs("data", exist_ok=True)
    blob = json.dumps({"updated": data["updated"], "stories": sorted(persist_out.values(), key=lambda x: (x.get("seen", ""), x.get("slug", "")), reverse=True)}, ensure_ascii=False, separators=(",", ":"))
    open(PERSIST_FILE, "w").write(blob)
    open("dist/data/story-archive.json", "w").write(blob)
    archive_urls = write_archive_pages(story_meta, data, day, tpl, fill)
    urls += archive_urls
    urls += seo_pages(story_meta, data, allitems, day, fill, upd_txt, nsrc)
    open("dist/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
                                        "".join(f"<url><loc>{u}</loc><lastmod>{day}</lastmod></url>" for u in urls) +
                                        "".join(f"<url><loc>{u}</loc><lastmod>{d}</lastmod></url>" for u, d in story_urls) + "</urlset>\n")
    urls += [u for u, _ in story_urls]
    hist, cache = MEM.get("hist"), MEM.get("cache")
    if hist:
        json.dump(hist.dump(), open("dist/data/rank_history.json", "w"), separators=(",", ":"))
    if cache is not None:
        json.dump(cache, open("dist/data/enrich_cache.json", "w"), separators=(",", ":"))
    n_sp = sum(1 for st in allitems.values() if st.get("sp"))
    n_wd = sum(1 for st in allitems.values() if st.get("wd"))
    n_en = sum(1 for st in allitems.values() if enriched(st))
    stats = {"updated": data["updated"], "live_stories": len(allitems), "live_enriched": n_en, "live_sparklines": n_sp, "live_wikidata": n_wd,
             "story_pages": len(keep), "indexed_story_pages": len(story_urls), "noindex_story_pages": len(thin),
             "confirmed_2plus": sum(1 for st in allitems.values() if (st.get("xs") or 1) >= 2), "snapshots": len(hist.snaps) if hist else 0, "phase2": MEM.get("phase2_counts", {}),
             "new_sources": {x["name"]: x["items"] for x in data["sources"] if x["name"] in ("OpenAlex new research", "SEC EDGAR major 8-K events", "Apple Music / Podcasts / Books / App Store charts", "Federal Register (significant only)", "U.S. Treasury debt", "SEC EDGAR IPO filings")}}
    json.dump(stats, open("dist/data/build_stats.json", "w"), indent=1)
    print("context:", stats)
    # industry hubs: deep links into the newest archived stories of each industry (live ones are already listed above them)
    by_ind = {}
    for st in sorted(story_meta, key=lambda x: (x.get("seen", ""), x.get("score") or 0), reverse=True):
        by_ind.setdefault(st.get("ind"), []).append(st)
    for i in data["industries"]:
        fp = f"dist/industry/{i['key']}/index.html"
        live_slugs = {x["slug"] for x in i["items"]}
        more_arch = [x for x in by_ind.get(i["key"], []) if x["slug"] not in live_slugs][:30]
        blk = ('<h2>Recent ' + esc(i["label"]) + ' stories from the archive</h2><ol class="trend-list static">' + "".join(
            f'<li><a class="t" href="/story/{x["slug"]}/">{esc(x["title"])}</a><span class="m">{esc((x.get("source") or "").split(" · ")[0])} · {esc(x.get("seen", ""))}</span></li>' for x in more_arch) +
            '</ol><p><a href="/archive/">Browse the full story archive →</a></p>') if more_arch else ""
        _dl = " · ".join(f'<a href="/industry/{i["key"]}/{d}/">{fmt_day(d)}</a>' for d in sorted({x.get("first_seen") or x.get("seen") for x in by_ind.get(i["key"], [])} - {None, ""}, reverse=True)[:7])
        _top = sorted(i["items"], key=lambda x: -x["score"])[:1]
        if _top:
            _t = _top[0]
            blk = (f'<h2>Example draft: {esc(i["label"])}</h2><p>Built from today\'s top {esc(i["label"])} story, <a href="/story/{_t["slug"]}/">{esc(_t["title"])}</a> ({esc(pub_of(_t))}). '
                   f'<a href="/?id={urllib.parse.quote(_t["id"])}">Open it in the studio to edit, remix and copy the draft →</a></p><pre class="draft">{esc(x_text(_t))}</pre>'
                   f'<h3>LinkedIn version</h3><pre class="draft">{esc(li_text(_t))}</pre>') + blk
        blk += f'<h2>{esc(i["label"])} by day</h2><p class="arch-days">{_dl}</p><p class="muted">Post ideas: ' + " · ".join(f'<a href="/ideas/{k}/{i["key"]}/">{lab}</a>' for k, lab in PLATFORMS) + "</p>"
        pg_i = open(fp).read().replace("<!--ARCHIVE-->", blk)
        if i["key"] in HUB_TITLES:
            pg_i = re.sub(r"<title>[^<]*</title>", "<title>" + esc(HUB_TITLES[i["key"]]) + "</title>", pg_i, count=1)
            pg_i = re.sub(r'(<meta property="og:title" content=")[^"]*(")', lambda m: m.group(1) + esc(HUB_TITLES[i["key"]]) + m.group(2), pg_i, count=1)
        open(fp, "w").write(pg_i)
    open(f"dist/{INDEXNOW_KEY}.txt", "w").write(INDEXNOW_KEY)   # IndexNow ownership key: a real static file, so Pages serves it before any fallback
    open("dist/404.html", "w").write(fill(open("site/404.html").read()))   # real 404s instead of the homepage being served for unknown URLs
    for _sub in ("pricing", "pro", "account", "privacy", "terms", "support"):
        if os.path.isdir(f"site/{_sub}"):
            shutil.copytree(f"site/{_sub}", f"dist/{_sub}", dirs_exist_ok=True)
    fit_meta_pass()
    open("dist/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\nSitemap: {SITE_URL}/news-sitemap.xml\n")
    open("dist/_redirects", "w").write("".join(f"/{o}/ /industry/{n}/ 301\n/{o} /industry/{n}/ 301\n" for o, n in I.OLD.items()))
    with open("dist/_redirects", "a") as _rf:
        _rf.write("/privacy /privacy/ 301\n/terms /terms/ 301\n/support /support/ 301\n/contact /support/ 301\n/contact/ /support/ 301\n")
    legal_footer_pass()
    adsense_pass()
    print("built", len(allitems), "unique stories,", sum(len(i["items"]) for i in data["industries"]), "industry slots,", len(urls), "pages,", nsrc, "live sources")


def adsense_pass():
    """Add AdSense to every built HTML page, including generated and archived pages."""
    tag = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7183370548251120" crossorigin="anonymous"></script>'
    for base, _, files in os.walk("dist"):
        for name in files:
            if not name.lower().endswith((".html", ".htm")):
                continue
            path = os.path.join(base, name)
            with open(path, "rb") as f:
                text = f.read().decode("utf-8", errors="surrogateescape")
            head = re.search(r"<head(?:\s[^>]*)?>.*?</head>", text, re.I | re.S)
            if not head:
                continue
            h = head.group(0)
            if tag in h:
                continue
            h = re.sub(r"</head>", lambda m: tag + m.group(0), h, count=1, flags=re.I)
            text = text[:head.start()] + h + text[head.end():]
            with open(path, "wb") as f:
                f.write(text.encode("utf-8", errors="surrogateescape"))
    shutil.copyfile("site/ads.txt", "dist/ads.txt")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""IndexNow helper for viralpostideas.com.
  indexnow.py urls  -> compares dist/sitemap.xml with the sitemap currently live and writes indexnow-urls.json
                       (new + changed story/archive URLs, plus the core hub pages that change every build).
  indexnow.py ping  -> waits until the live site serves the same build (data/build_stats.json "updated"), then POSTs the list
                       to https://api.indexnow.org/indexnow (shared with Bing, Yandex and others). 200 or 202 = accepted.
The key is public by design (it is served at https://viralpostideas.com/<key>.txt and checked by the IndexNow endpoint)."""
import json, re, sys, time, urllib.request, urllib.error

SITE = "https://viralpostideas.com"
KEY = "f9c9d9b49007066ea1850418ec16c85d"
OUT = "indexnow-urls.json"
HUBS = ["/", "/breaking-news/", "/biggest-movers/", "/archive/", "/breaking-trends/", "/about-to-go-viral/", "/viral-business-stories/", "/technology-trends/", "/today/", "/trending-topics-today/", "/what-to-post-on-linkedin-today/", "/trending-on-x-today/"]


def get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "ViralPostIdeas-IndexNow/1.0 (+https://viralpostideas.com)", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def pairs(xml):
    return dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", xml))


def make_list():
    new = pairs(open("dist/sitemap.xml").read())
    try:
        old = pairs(get(SITE + "/sitemap.xml"))
    except Exception as e:
        print("live sitemap unavailable, treating every URL as new:", e)
        old = {}
    changed = [u for u, lm in new.items() if old.get(u) != lm]
    stats = json.load(open("dist/data/build_stats.json"))
    urls = list(dict.fromkeys([SITE + h for h in HUBS] + changed))[:10000]
    json.dump({"updated": stats["updated"], "urls": urls}, open(OUT, "w"))
    print(f"IndexNow list: {len(urls)} URLs ({len(changed)} new/changed in the sitemap), build {stats['updated']}")


def wait_live(updated, minutes=28):
    end = time.time() + minutes * 60
    while time.time() < end:
        try:
            if json.loads(get(SITE + "/data/build_stats.json")).get("updated", "") >= updated:
                return True
        except Exception:
            pass
        time.sleep(60)
    return False


def ping():
    d = json.load(open(OUT))
    if not wait_live(d["updated"]):
        print("The live site did not pick up this build in time; skipping IndexNow (the next build pings its own list).")
        return 0
    body = json.dumps({"host": "viralpostideas.com", "key": KEY, "keyLocation": f"{SITE}/{KEY}.txt", "urlList": d["urls"]}).encode()
    for attempt in range(3):
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST", headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                print("IndexNow HTTP", r.status, "for", len(d["urls"]), "URLs")
                return 0 if r.status in (200, 202) else 1
        except urllib.error.HTTPError as e:
            print("IndexNow HTTP", e.code, e.read()[:200])
            if e.code in (200, 202):
                return 0
            if e.code != 429:
                return 1
        time.sleep(30)
    return 1


if __name__ == "__main__":
    if sys.argv[1:] == ["ping"]:
        sys.exit(ping())
    make_list()

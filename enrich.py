"""Context layers for TrendPulse Studio story pages, all free and keyless:

* cross_source(): the same topic showing up in 2+ independent sources at once ("Confirmed across N sources") + a score boost.
* RankHistory: a rolling 30-day file of 4-hourly global rank snapshots (data/rank_history.json). Carried forward between
  scheduled builds through the GitHub release asset (then the live site, then a local copy), so it grows on its own.
* wiki_enrich(): 30-day daily Wikipedia pageviews (Wikimedia REST API, CC0) + Wikidata quick facts (CC0) for stories that
  have a clean, exact Wikipedia article match. Lookups are cached between builds (data/enrich_cache.json).
"""
import concurrent.futures as cf, datetime as dt, json, os, re, time, urllib.parse
import sources as S

RELEASE = "https://github.com/markbabyname123/trendpulse-studio/releases/download/current/"
HIST_DAYS = 30
HIST_TOP = 200  # ranks kept per snapshot


def norm(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def key_of(it):
    return norm(it.get("topic") or it.get("title"))[:60]


def carry(name, site_url):
    """Load a carried-forward data file: release asset first (written by the last build), then the live site, then local."""
    for url in (RELEASE + name, site_url + "/data/" + name):
        try:
            d = S.getjson(url, tries=2, timeout=25)
            if isinstance(d, dict):
                print(f"carry-forward {name}: loaded from {url}")
                return d
        except Exception:
            continue
    for p in ("data/" + name, "dist/data/" + name):
        try:
            return json.load(open(p))
        except Exception:
            continue
    print(f"carry-forward {name}: starting fresh")
    return {}


# ------------------------------------------------------------------ cross-source confirmation
_GENERIC = set("""today news update live video watch weather police world first year week years people million billion state states new best
free report breaking trump biden google apple amazon microsoft china india game games music movie movies show season episode
stock stocks market price bitcoin crypto election president court open release launch""".split())


def cross_source(cands, boost_per=4, boost_max=10):
    """Mark candidates whose topic is also in another source family (exact topic phrase in its title/topic, or near-identical titles)."""
    def fam(c):
        f = c["source"].split(" · ")[0].strip()
        return "Apple charts" if f.startswith(("Apple ", "App Store")) else f
    rows = []
    for c in cands:
        t = norm(c.get("topic"))
        txt = " " + norm(c.get("title")) + " " + t + " "
        words = {w for w in norm(c.get("title")).split() if len(w) > 3}
        ws = t.split()
        strong = (len(ws) >= 2 and not all(w in _GENERIC for w in ws) and len(t) >= 6) or (len(ws) == 1 and len(t) >= 7 and t not in _GENERIC)
        rows.append((c, fam(c), t, txt, words, strong))
    for c, f, t, txt, words, strong in rows:
        hit = {f}
        for d, g, t2, txt2, w2, strong2 in rows:
            if g in hit:
                continue
            if (strong and f" {t} " in txt2) or (strong2 and f" {t2} " in txt) or (len(words) >= 4 and len(words & w2) / max(1, len(words | w2)) >= 0.5):
                hit.add(g)
        others = sorted(hit - {f})
        c["xs"] = len(hit)
        if others:
            c["xsrc"] = [f] + others[:4]

    n = sum(1 for c in cands if c.get("xs", 1) >= 2)
    print(f"cross-source: {n} candidates confirmed in 2+ source families")


# ------------------------------------------------------------------ rank history
def _ts(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def ranks_of(items):
    """Global rank (1 = highest Viral Score) for a list of unique items."""
    out = {}
    for it in sorted(items, key=lambda x: -x["score"]):
        k = key_of(it)
        if k and k not in out:
            out[k] = len(out) + 1
        if len(out) >= HIST_TOP:
            break
    return out


class RankHistory:
    def __init__(self, data):
        self.snaps = sorted([s for s in (data or {}).get("snaps", []) if s.get("t") and isinstance(s.get("r"), dict)], key=lambda s: s["t"])

    def seed_from_previous(self, prev_trends):
        """Day 1: no history yet, so the last published feed becomes the first snapshot (a real ~4h-old ranking)."""
        if self.snaps or not prev_trends or not prev_trends.get("updated"):
            return
        seen = {}
        for ind in prev_trends.get("industries", []):
            for it in ind.get("items", []):
                seen.setdefault(it["id"], it)
        if seen:
            # scored by the previous build's formula, so it is used to spot new entries only, never for rank deltas
            self.snaps.append({"t": prev_trends["updated"], "r": ranks_of(seen.values()), "seed": 1})
            print(f"rank history: seeded from the last published feed ({prev_trends['updated']}, {len(seen)} stories)")

    def add(self, when, items):
        r = ranks_of(items)
        self.snaps = [s for s in self.snaps if s["t"] != when] + [{"t": when, "r": r}]
        cutoff = (_ts(when) - dt.timedelta(days=HIST_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.snaps = sorted([s for s in self.snaps if s["t"] >= cutoff], key=lambda s: s["t"])
        return r

    def dump(self):
        return {"about": "TrendPulse Studio 4-hourly global rank snapshots (1 = highest Viral Score), rolling 30 days.", "snaps": self.snaps}

    def at(self, when, hours_back, tol=3.5):
        """Snapshot closest to `hours_back` hours before `when` (within tol hours), else None."""
        target = _ts(when) - dt.timedelta(hours=hours_back)
        best = None
        for s in self.snaps[:-1]:
            if s.get("seed"):
                continue
            gap = abs((_ts(s["t"]) - target).total_seconds()) / 3600
            if gap <= tol and (best is None or gap < best[0]):
                best = (gap, s)
        return best[1] if best else None

    def movement(self, when, k):
        """Rank movement for one story key, from the snapshots (the last one is the current build)."""
        cur = self.snaps[-1]["r"].get(k) if self.snaps else None
        if not cur:
            return None
        prior_all = self.snaps[:-1]
        mv = {"now": cur}
        if not prior_all:
            return mv
        if not any(k in s["r"] for s in prior_all):
            mv["new"] = True
            mv["txt"] = "New entry"
            return mv
        prior = [s for s in prior_all if not s.get("seed")]
        seen_in = [s for s in prior if k in s["r"]]
        if not seen_in:
            return mv
        mv["peak"] = min([cur] + [s["r"][k] for s in seen_in])
        mv["since"] = seen_in[0]["t"]
        s24 = self.at(when, 24) or None
        ref, span = None, None
        if s24 and k in s24["r"]:
            ref, span = s24, "24h"
        else:  # fall back to the oldest point inside the last 5 days, else the latest previous snapshot
            five = [s for s in seen_in if _ts(s["t"]) >= _ts(when) - dt.timedelta(days=5)]
            if five:
                ref = five[0]
                hrs = (_ts(when) - _ts(ref["t"])).total_seconds() / 3600
                span = f"{round(hrs / 24)} days" if hrs >= 36 else f"{max(1, round(hrs))}h"
        if ref:
            was = ref["r"][k]
            mv.update({"from": was, "span": span, "d": was - cur})
            if was - cur > 0:
                mv["txt"] = f"▲{was - cur} spots in {span}"
                mv["long"] = f"Climbed from #{was} to #{cur} in {span}"
            elif was - cur < 0:
                mv["txt"] = f"▼{cur - was} in {span}"
                mv["long"] = f"Slipped from #{was} to #{cur} in {span}"
            else:
                mv["txt"] = f"Holding #{cur}"
        else:
            mv["txt"] = "Back on the board"
        if mv.get("peak") and mv["peak"] < cur:
            mv["peaktxt"] = f"Peak #{mv['peak']}"
        return mv


# ------------------------------------------------------------------ Wikipedia pageviews + Wikidata quick facts
WIKI_KINDS = {"spike", "search", "social", "chart", "community", "news"}  # not crypto tickers ("Rain") or alerts
WD_PROPS = [("P31", "Type", "item"), ("P571", "Founded", "date"), ("P569", "Born", "date"), ("P577", "Released", "date"), ("P112", "Founder", "item"),
            ("P749", "Parent organization", "item"), ("P159", "Headquarters", "item"), ("P17", "Country", "item"), ("P27", "Citizenship", "item"),
            ("P106", "Occupation", "item"), ("P54", "Team", "item"), ("P178", "Developer", "item"), ("P175", "Performer", "item"), ("P136", "Genre", "item"),
            ("P856", "Official website", "url")]


def _title_variants(t):
    t = S.clean(t)
    out = [t]
    if t.islower() or t.isupper():
        out.append(t.title())
    return [x for x in dict.fromkeys(out) if x and len(x) <= 120]


def resolve_titles(terms):
    """Exact Wikipedia title (following redirects) -> (title, qid, description). Disambiguation pages and fuzzy matches are dropped."""
    found = {}
    terms = list(dict.fromkeys(terms))
    for i in range(0, len(terms), 45):
        chunk = terms[i:i + 45]
        q = urllib.parse.urlencode({"action": "query", "prop": "pageprops|description", "ppprop": "wikibase_item|disambiguation",
                                    "titles": "|".join(chunk), "format": "json", "redirects": 1})
        try:
            d = S.getjson("https://en.wikipedia.org/w/api.php?" + q, tries=2, timeout=25)["query"]
        except Exception as e:
            print("wiki resolve batch failed:", repr(e)[:100])
            continue
        back = {}
        for n in d.get("normalized", []) + d.get("redirects", []):
            back[n["to"]] = back.get(n["from"], n["from"])
        for p in d.get("pages", {}).values():
            if "missing" in p or "invalid" in p:
                continue
            pp = p.get("pageprops", {})
            if "disambiguation" in pp or not pp.get("wikibase_item"):
                continue
            desc = p.get("description", "")
            if re.search(r"disambiguation|wikimedia list|topics referred to", desc, re.I):
                continue
            t = p["title"]
            src = t
            while src in back:
                src = back[src]
            a, b = norm(src), norm(t)
            if a != b and not (a in b or b in a):
                continue  # redirect to a different subject (e.g. "Morbid" -> "Disease"): not a clean match
            found[src] = (t, pp["wikibase_item"], desc)
            found.setdefault(t, (t, pp["wikibase_item"], desc))
        time.sleep(0.3)
    return found


def pageviews(title, end):
    start = (end - dt.timedelta(days=29)).strftime("%Y%m%d")
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{urllib.parse.quote(title.replace(' ', '_'), safe='')}/daily/{start}/{end.strftime('%Y%m%d')}")
    d = S.getjson(url, tries=2, timeout=20)
    by = {x["timestamp"][:8]: x["views"] for x in d.get("items", [])}
    days = [(end - dt.timedelta(days=29 - i)).strftime("%Y%m%d") for i in range(30)]
    return [by.get(x, 0) for x in days]


def spark_stats(v, end):
    tot = sum(v)
    if not v or tot <= 0:
        return None
    pk = max(range(len(v)), key=lambda i: v[i])
    last7, prev7 = sum(v[-7:]), sum(v[-14:-7])
    surge = round((last7 / prev7 - 1) * 100) if prev7 > 0 else None
    s7 = None if surge is None else (f"{round(last7 / prev7)}x" if surge >= 1000 else f"{'+' if surge >= 0 else ''}{surge}%")
    return {"s7": s7, "total": tot, "peak": v[pk], "peak_day": (end - dt.timedelta(days=29 - pk)).strftime("%Y-%m-%d"), "surge7": surge,
            "end": end.strftime("%Y-%m-%d")}


def _wd_value(snak, kind):
    dv = (snak.get("mainsnak") or {}).get("datavalue") or {}
    v = dv.get("value")
    if v is None:
        return None
    if kind == "item":
        return v.get("id")
    if kind == "date":
        t = v.get("time", "")
        m = re.match(r"\+(\d{4})-(\d\d)-(\d\d)", t)
        if not m:
            return None
        y, mo, d = m.groups()
        prec = v.get("precision", 11)
        if prec >= 11 and mo != "00" and d != "00":
            return dt.date(int(y), int(mo), int(d)).strftime("%b %-d, %Y")
        if prec == 10 and mo != "00":
            return dt.date(int(y), int(mo), 1).strftime("%b %Y")
        return str(int(y))
    if kind == "url":
        return v if isinstance(v, str) and v.startswith("http") else None
    return None


def wikidata_facts(qids):
    """{qid: {"desc": ..., "facts": [[label, value], ...]}} from Wikidata (CC0)."""
    ents, refs = {}, set()
    qids = list(dict.fromkeys(qids))
    for i in range(0, len(qids), 45):
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(qids[i:i + 45]), "props": "claims|descriptions", "languages": "en", "format": "json"})
        try:
            d = S.getjson("https://www.wikidata.org/w/api.php?" + q, tries=2, timeout=30)
            ents.update(d.get("entities", {}))
        except Exception as e:
            print("wikidata batch failed:", repr(e)[:100])
        time.sleep(0.3)
    raw = {}
    for qid, e in ents.items():
        cl = e.get("claims", {})
        facts = []
        for p, label, kind in WD_PROPS:
            vals = [x for x in (_wd_value(s, kind) for s in cl.get(p, [])[:3] if s.get("rank") != "deprecated") if x]
            if not vals:
                continue
            if kind == "item":
                vals = vals[:2]
                refs.update(vals)
            facts.append([label, kind, vals[:1] if kind != "item" else vals])
        raw[qid] = {"desc": ((e.get("descriptions") or {}).get("en") or {}).get("value", ""), "facts": facts}
    labels = {}
    refs = list(refs)
    for i in range(0, len(refs), 45):
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(refs[i:i + 45]), "props": "labels", "languages": "en", "format": "json"})
        try:
            d = S.getjson("https://www.wikidata.org/w/api.php?" + q, tries=2, timeout=30)
            for k, e in d.get("entities", {}).items():
                lab = ((e.get("labels") or {}).get("en") or {}).get("value")
                if lab:
                    labels[k] = lab
        except Exception:
            pass
        time.sleep(0.3)
    out = {}
    for qid, r in raw.items():
        facts = []
        for label, kind, vals in r["facts"]:
            if kind == "item":
                vals = [labels[v] for v in vals if v in labels]
                if not vals:
                    continue
                if label == "Type" and any(v in ("human",) for v in vals):
                    continue  # "human" is not a useful fact
            facts.append([label, ", ".join(vals)])
        out[qid] = {"desc": S.clean(r["desc"], 140), "facts": facts[:6]}
    return out


def wiki_enrich(items, cache):
    """Attach wt (Wikipedia title), wq (Wikidata id), sp (30 daily pageviews), sps (stats), wd (quick facts) where a clean match exists."""
    today = S.NOW.strftime("%Y-%m-%d")
    end = (S.NOW - dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    mt = cache.setdefault("match", {})   # term -> [title, qid, desc] or "" (no clean match), with date
    pv = cache.setdefault("pv", {})      # title -> {"end": date, "v": [...]}
    wd = cache.setdefault("wd", {})      # qid -> {"at": date, "desc", "facts"}
    want = {}
    for it in items:
        if it.get("kind") not in WIKI_KINDS and not it.get("wt"):
            continue
        terms = [it["wt"]] if it.get("wt") else _title_variants(it.get("topic") or "") + ([it["wtc"]] if it.get("wtc") else [])
        want[it["id"]] = terms
    todo = [t for ts in want.values() for t in ts if t not in mt or (mt[t].get("at", "") < (S.NOW - dt.timedelta(days=7)).strftime("%Y-%m-%d"))]
    if todo:
        res = resolve_titles(todo)
        for t in todo:
            mt[t] = {"at": today, "m": list(res[t]) if t in res else ""}
    matched = {}
    for iid, terms in want.items():
        for t in terms:
            m = mt.get(t, {}).get("m")
            if m:
                matched[iid] = m
                break
    titles = sorted({m[0] for m in matched.values()})
    need_pv = [t for t in titles if pv.get(t, {}).get("end") != end.strftime("%Y-%m-%d")]

    def one(t):
        try:
            return t, pageviews(t, end)
        except Exception:
            return t, None
    with cf.ThreadPoolExecutor(max_workers=4) as ex:  # polite: 4 at a time, descriptive User-Agent (sources.UA)
        for t, v in ex.map(one, need_pv):
            if v is not None:
                pv[t] = {"end": end.strftime("%Y-%m-%d"), "v": v}
    qids = sorted({m[1] for m in matched.values()})
    need_wd = [q for q in qids if wd.get(q, {}).get("at", "") < (S.NOW - dt.timedelta(days=7)).strftime("%Y-%m-%d")]
    if need_wd:
        for q, f in wikidata_facts(need_wd).items():
            wd[q] = dict(f, at=today)
    n_sp = n_wd = 0
    for it in items:
        m = matched.get(it["id"])
        if not m:
            continue
        title, qid, desc = m
        it["wt"], it["wq"] = title, qid
        v = (pv.get(title) or {}).get("v")
        st = spark_stats(v, end) if v else None
        if st and st["total"] >= 300:
            it["sp"], it["sps"] = v, st
            n_sp += 1
        f = wd.get(qid)
        if f and (f.get("facts") or f.get("desc")):
            it["wd"] = {"d": f.get("desc") or desc, "f": f.get("facts", [])}
            n_wd += 1
    # prune the cache so it can't grow forever
    keep_t = set(titles)
    cache["pv"] = {t: x for t, x in pv.items() if t in keep_t or x.get("end", "") >= (S.NOW - dt.timedelta(days=3)).strftime("%Y-%m-%d")}
    cache["match"] = {t: x for t, x in mt.items() if x.get("at", "") >= (S.NOW - dt.timedelta(days=14)).strftime("%Y-%m-%d")}
    cache["wd"] = {q: x for q, x in wd.items() if x.get("at", "") >= (S.NOW - dt.timedelta(days=30)).strftime("%Y-%m-%d")}
    print(f"wiki enrich: {len(matched)} clean Wikipedia matches, {n_sp} with 30-day pageview charts, {n_wd} with Wikidata facts")
    return n_sp, n_wd


# ------------------------------------------------------------------ Weighted Acceleration Viral Score (30 / 25 / 20 / 15 / 10)
W = {"vel": 0.30, "xs": 0.25, "att": 0.20, "fresh": 0.15, "out": 0.10}
_NUM = re.compile(r"([\d,.]+)\s*([KMB])?")


def _num(s):
    m = _NUM.search(str(s or ""))
    if not m:
        return 0.0
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return 0.0
    return v * {"K": 1e3, "M": 1e6, "B": 1e9}.get(m.group(2) or "", 1)


def _c(x):
    return int(max(1, min(100, round(x))))


def attention(c):
    """Search / attention growth, 0-100: how fast attention is rising, from the strongest growth signal the source gives."""
    import math
    k = c.get("kind")
    if c.get("ratio"):
        return _c(40 + 15 * math.log2(max(c["ratio"], 1)))
    if k == "search":
        return _c(30 + 15 * math.log10(max(_num(c.get("metric")), 100) / 100))
    if k == "repo":
        per = _num((c.get("metric") or "").split("·")[-1])
        return _c(30 + 20 * math.log10(max(per, 1)))
    if k == "market":
        return _c(40 + 2 * _num(re.sub(r"^[^\d]*", "", c.get("metric") or "")))
    if k == "social":
        return 60
    return 45


def freshness(c, prev_ids):
    age = c.get("age", 0) or 0
    f = {0: 100, 1: 85, 2: 70, 3: 55}.get(age, max(10, 55 - 10 * (age - 3)))
    import hashlib
    cid = c.get("id") or hashlib.sha1((c["url"] + c["title"]).encode()).hexdigest()[:10]
    if prev_ids and cid in prev_ids:
        f -= 5
    return _c(f)


def outlier(c):
    u = 20 + 7 * (c.get("hb") or 0)
    if (c.get("ratio") or 0) >= 10:
        u += 30
    if (c.get("xs") or 1) >= 3:
        u += 20
    if c.get("kind") in ("recall", "alert", "event"):
        u += 15
    return _c(u)


def compose(c, prev_ids, rank_boost=0):
    """Deterministic, local: score = 30% velocity + 25% cross-source + 20% attention growth + 15% freshness + 10% outlier."""
    if "sig" not in c:
        c["sig"] = c["score"]   # the source's own engagement signal after recency decay (volume, upvotes, stars/day, views)
    vel = _c(c["sig"] + rank_boost)
    xs = {1: 35, 2: 70, 3: 90}.get(c.get("xs") or 1, 100)
    att, fr, out = attention(c), freshness(c, prev_ids), outlier(c)
    c["sb"] = [vel, xs, att, fr, out]
    c["score"] = S.clamp(W["vel"] * vel + W["xs"] * xs + W["att"] * att + W["fresh"] * fr + W["out"] * out)
    return c

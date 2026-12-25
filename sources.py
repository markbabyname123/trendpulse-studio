"""Free, keyless public sources for Viral Post Ideas. Each function returns candidate stories.

A candidate is a dict: title, url, source, source_url, date (YYYY-MM-DD), metric (short signal line), note
(fact line we write ourselves), score (0-100 viral potential), kind, ctx (extra text used only to classify, never shown),
hint (natural industry for the source). Third-party prose (news snippets, descriptions) is never shown or reused;
only titles, names, numbers, dates and links are kept (since Dec 22 2026 a publisher's own short feed excerpt may be shown on its story page as the summary).
"""
import datetime as dt, html, json, math, os, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (compatible; ViralPostIdeas/2.0; +https://viralpostideas.com)"
NOW = dt.datetime.now(dt.timezone.utc)
MEM_NONEWS = []  # Google Trends topics that had no attached news item
GH_TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def get(url, tries=3, timeout=40, headers=None):
    last = None
    for i in range(tries):
        try:
            h = {"User-Agent": UA, "Accept": "*/*"}
            h.update(headers or {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            if getattr(e, "code", 0) in (400, 401, 403, 404):
                break
            time.sleep(3 * (i + 1))
    raise last


def getjson(url, **kw):
    return json.loads(get(url, **kw).decode("utf-8"))


def clean(s, n=None):
    s = re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()
    if n and len(s) > n:
        s = s[: n - 1].rsplit(" ", 1)[0].rstrip(",;:.-") + "…"
    return s


def clamp(x, lo=1, hi=99):
    return int(max(lo, min(hi, round(x))))


def fmt(n):
    n = float(n)
    for div, suf in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= div:
            v = n / div
            return (f"{v:.1f}".rstrip("0").rstrip(".") if v < 100 else f"{v:.0f}") + suf
    return f"{n:.0f}"


HEAT = re.compile(r"\b(ban|banned|bans|lawsuit|sued|sues|record|crash|crashes|collapse|billion|trillion|million|layoffs?|fired|arrested|charged|"
                  r"dies|dead|death|killed|shock|leak|leaked|scandal|first ever|first-ever|breaks|surge|soars|plunges|plummets|outage|hack|"
                  r"breach|recall|warning|trump|musk|ai|openai|nvidia|apple|tesla|free|secret|exposed|exodus|war|strike)\b", re.I)


def heat(text):
    """Debate / broad-interest bonus: words that reliably drive replies and shares."""
    return min(10, 3 * len(set(m.group(0).lower() for m in HEAT.finditer(text or ""))))


def cand(title, url, source, source_url, date, metric, note, score, kind, ctx="", hint=None, topic=None, weak=""):
    return {"title": clean(title, 150), "topic": clean(topic or title, 90), "url": url, "source": source, "source_url": source_url,
            "date": (date or "")[:10], "metric": clean(metric, 60), "note": clean(note, 180),
            "score": clamp(score + heat(title)), "hb": heat(title), "kind": kind, "ctx": clean(ctx, 600), "weak": clean(weak, 900), "hint": hint}


def norm_t(t):
    return re.sub(r"[^a-z0-9]+", " ", str(t or "").lower()).strip()


def iso(d):
    try:
        return dt.datetime.fromisoformat(d.replace("Z", "+00:00")).strftime("%Y-%m-%d")
    except Exception:
        return (d or "")[:10]


# --------------------------------------------------------------- Wikipedia descriptions (for classifying names)
def wiki_descriptions(titles):
    """Short Wikidata-style descriptions for Wikipedia titles, e.g. 'Swiss ice hockey player'. Used to classify only."""
    out = {}
    titles = list(dict.fromkeys(titles))
    for i in range(0, len(titles), 45):
        chunk = titles[i:i + 45]
        q = urllib.parse.urlencode({"action": "query", "prop": "description", "titles": "|".join(chunk), "format": "json", "redirects": 1})
        try:
            d = getjson("https://en.wikipedia.org/w/api.php?" + q)["query"]
        except Exception:
            continue
        back = {}
        for n in d.get("normalized", []) + d.get("redirects", []):
            back[n["to"]] = back.get(n["from"], n["from"])
        for p in d.get("pages", {}).values():
            t = p.get("title", "")
            out[back.get(t, t)] = p.get("description", "")
            out[t] = p.get("description", "")
    return out


def wiki_search_desc(term):
    q = urllib.parse.urlencode({"action": "query", "generator": "search", "gsrsearch": term, "gsrlimit": 1, "prop": "description", "format": "json"})
    try:
        pages = getjson("https://en.wikipedia.org/w/api.php?" + q).get("query", {}).get("pages", {})
        for p in pages.values():
            return p.get("title", ""), p.get("description", "")
    except Exception:
        pass
    return "", ""


# --------------------------------------------------------------- 1. Google Trends (live US breakout searches)
_STOP = {"the", "a", "an", "of", "and", "vs", "to", "in", "on", "for", "at", "is", "s"}


def _tokens(term):
    return [w for w in re.findall(r"[a-z0-9]+", term.lower()) if w not in _STOP] or re.findall(r"[a-z0-9]+", term.lower())


def _headline(title, publisher=""):
    """Google News titles end with ' - Publisher'; drop that suffix so the headline stands alone."""
    t = clean(title)
    if publisher and t.endswith(" - " + publisher):
        t = t[: -len(publisher) - 3]
    return clean(t, 160)


def google_trends():
    ns = {"ht": "https://trends.google.com/trending/rss"}
    seen, out, nonews = {}, [], []
    geos = [("US", "U.S."), ("US-CA", "California"), ("US-NY", "New York"), ("US-TX", "Texas"), ("US-FL", "Florida"), ("US-IL", "Illinois")]
    for geo, place in geos:
        try:
            root = ET.fromstring(get(f"https://trends.google.com/trending/rss?geo={geo}"))
        except Exception:
            if geo == "US":
                raise
            continue
        for it in root.iter("item"):
            term = clean(it.findtext("title"))
            if not term or term.lower() in seen:
                continue
            seen[term.lower()] = 1
            traffic = int(re.sub(r"\D", "", it.findtext("ht:approx_traffic", "0", ns)) or 0)
            news = []  # the reporting Google itself attached to this spike: headline, publisher, direct article link
            for n in it.findall("ht:news_item", ns):
                src = clean(n.findtext("ht:news_item_source", "", ns))
                h = _headline(n.findtext("ht:news_item_title", "", ns), src)
                u = clean(n.findtext("ht:news_item_url", "", ns))
                if h and src and u.startswith("http") and h.lower() not in [x["h"].lower() for x in news]:
                    news.append({"h": h, "s": src, "u": u})
            try:
                when = dt.datetime.strptime(it.findtext("pubDate", ""), "%a, %d %b %Y %H:%M:%S %z").astimezone(dt.timezone.utc).strftime("%Y-%m-%d")
            except Exception:
                when = NOW.strftime("%Y-%m-%d")
            local = "" if geo == "US" else f" in {place}"
            score = 40 + 10 * math.log10(max(traffic, 100)) + (4 if geo == "US" else 0)
            row = dict(term=term, traffic=traffic, news=news[:2], when=when, geo=geo, local=local, score=score,
                       weak=" ".join(x["h"] for x in news))
            (out if news else nonews).append(row)
        time.sleep(1)
    MEM_NONEWS[:] = nonews  # topics without attached coverage: matched against the publisher feeds after all sources finish
    print(f"Google Trends: {len(out)} topics with news context ({len(nonews)} had no attached news item), "
          f"{sum(1 for r in nonews if not r['news'])} skipped: no real headline found")
    res, used = [], set()
    for r in sorted(out, key=lambda r: -r["score"]):
        term, news = r["term"], r["news"]
        if news[0]["h"].lower() in used:  # two searches ("CPI", "CPI Report") pointing at one story: keep the bigger one
            continue
        used.add(news[0]["h"].lower())
        m = re.search(r"\b" + re.escape(term) + r"\b", news[0]["h"], re.I)
        nice = m.group(0) if m else (term.title() if term.islower() else term)
        wt, wd = wiki_search_desc(term)
        lead = news[0]
        lead_in = f'"{nice}" is surging on Google. Latest news: ' if lead.get("fb") else f'Why "{nice}" is trending: '
        c = cand(lead_in + lead["h"], "https://trends.google.com/trends/explore?geo=" + r["geo"] + "&date=now%201-d&q=" + urllib.parse.quote(term),
                 "Google Trends", "https://trends.google.com/trending?geo=US", r["when"], f"{r['traffic']:,}+ searches{r['local']}",
                 f"{lead['h']} ({lead['s']})", r["score"], "search", ctx=f"{wt} {wd}", weak=r["weak"], topic=nice)
        c["title"] = clean(c["title"], 170)
        c["note"] = clean(f"{lead['h']} ({lead['s']})", 220)
        c["news"] = news
        if wt and (norm_t(wt) in norm_t(term) or norm_t(term) in norm_t(wt)):
            c["wtc"] = wt  # clean Wikipedia match for the 30-day attention chart + Wikidata facts
        res.append(c)
    return res


# --------------------------------------------------------------- 2. Bluesky trending topics
def bluesky_trends():
    d = getjson("https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrends?limit=25")
    out = []
    catmap = {"sports": "sports-athletics", "entertainment": "entertainment-pop-culture", "politics": "legal-policy", "video-games": "gaming-esports",
              "tech": "ai-tech", "science": "space-science", "news": None, "pop-culture": "entertainment-pop-culture", "other": None}
    for t in d.get("trends", []):
        name, pc = clean(t.get("displayName")), int(t.get("postCount") or 0)
        if not name or pc < 30:
            continue
        hot = (t.get("status") or "") == "hot"
        score = 38 + 13 * math.log10(max(pc, 10)) + (6 if hot else 0)
        out.append(cand(f"{name}", "https://bsky.app" + (t.get("link") or ""), "Bluesky trending", "https://bsky.app/", iso(t.get("startedAt") or NOW.isoformat()),
                        f"{pc:,} posts{' · hot' if hot else ''}", f"Trending on Bluesky with {pc:,} posts since it took off.", score, "social",
                        ctx=f"{name} {t.get('description','')} {t.get('category','')}", hint=catmap.get(t.get("category") or "")))
    return out


# --------------------------------------------------------------- 3. Wikipedia breakout spikes (Wikimedia pageviews, CC0)
WSKIP = re.compile(r"^(Main_Page|Special:|Wikipedia:|Portal:|File:|Help:|Talk:|Category:|Template:|User:|Deaths_in_|List_of_|\d{4}_in_|"
                   r"XXX|Pornhub|Xvideos|Xnxx|Bible|Google|YouTube|Facebook|Instagram|ChatGPT$|Cleopatra|Wiki$|Search$|Bing|Yandex|Undefined|"
                   r"United_States$|Donald_Trump$|India$|Cricket$|Sex|Porn|OnlyFans|Lesbian|Hentai|Kamasutra|.*_\(disambiguation\))", re.I)


def wiki_spikes():
    tops = []
    for back in (1, 2, 3):
        day = NOW - dt.timedelta(days=back)
        try:
            arts = getjson("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/" + day.strftime("%Y/%m/%d"))["items"][0]["articles"]
            tops.append((day, arts))
        except Exception:
            continue
        if len(tops) == 2:
            break
    if not tops:
        raise RuntimeError("no Wikimedia data")
    day, arts = tops[0]
    prev = {a["article"]: a["views"] for a in (tops[1][1] if len(tops) > 1 else [])}
    floor = min(prev.values()) if prev else 5000
    cands = [a for a in arts if not WSKIP.match(a["article"]) and a["views"] >= 25000][:90]
    rows = []
    for a in cands:
        name, v = a["article"], a["views"]
        before = prev.get(name)
        if before is None:  # outside yesterday's top 1,000: check its own week
            try:
                end = (day - dt.timedelta(days=1)).strftime("%Y%m%d")
                start = (day - dt.timedelta(days=7)).strftime("%Y%m%d")
                s = getjson(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{urllib.parse.quote(name, safe='')}/daily/{start}/{end}")
                vals = [x["views"] for x in s.get("items", [])]
                before = sum(vals) / len(vals) if vals else floor / 2
            except Exception:
                before = floor / 2
        ratio = v / max(before, 1)
        if ratio >= 15:  # sudden giant jumps: make sure real people (phones) drove it, not a crawler
            try:
                dd = day.strftime("%Y%m%d")
                mob = getjson(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/mobile-web/user/{urllib.parse.quote(name, safe='')}/daily/{dd}/{dd}")["items"][0]["views"]
                if mob < 0.2 * v:
                    continue
            except Exception:
                continue
        rows.append((name, v, ratio))
    # Keep pages that jumped (true breakouts) plus a few giants; drop flat evergreen pages.
    rows = [r for r in rows if r[2] >= 1.6 or r[1] >= 400000]
    desc = wiki_descriptions([r[0].replace("_", " ") for r in rows])
    out = []
    for name, v, ratio in rows:
        title = name.replace("_", " ")
        d = desc.get(title, "")
        if re.search(r"disambiguation|wikimedia list|topics referred to", d, re.I):
            continue
        jump = f"up {ratio:.0f}x" if ratio >= 2 else f"up {round((ratio - 1) * 100)}%"
        score = 33 + 7.5 * math.log10(v) + min(18, 7 * math.log2(max(ratio, 1)))
        out.append(cand(f"{title}: Wikipedia traffic {jump} overnight", "https://en.wikipedia.org/wiki/" + urllib.parse.quote(name), "Wikipedia pageviews",
                        "https://wikimedia.org/api/rest_v1/", day.strftime("%Y-%m-%d"), f"{fmt(v)} views · {jump}",
                        f"{v:,} people read the {title} page in a single day, {jump} versus its normal traffic.", score, "spike",
                        ctx=f"{title} {d}", topic=title))
        out[-1]["stat"] = f"Wikipedia views {jump} overnight ({fmt(v)} in one day)"
        out[-1]["wt"] = title
        out[-1]["ratio"] = round(ratio, 2)
    return out  # news context is attached later from the major-publisher feeds (attach_publisher_news)


# --------------------------------------------------------------- Wikipedia spikes: recent news context ("why is this page spiking?")
_DASH = re.compile(r"[\u2010-\u2015\u2212]")
_JUNK_NEWS = re.compile(r"\b(promo|episode promo|lyrics|horoscope|crossword|wordle|for sale|shopping spree|wrap a gift)\b", re.I)


def _wiki_news_tokens(term):
    t = _DASH.sub("-", re.sub(r"\([^)]*\)", " ", term))  # "(singer)", "(film)" are Wikipedia disambiguators, not part of the name
    return [w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in _STOP]


def hacker_news():
    ids = getjson("https://hacker-news.firebaseio.com/v0/topstories.json")[:60]
    out = []
    for i in ids:
        try:
            x = getjson(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", tries=2, timeout=15)
        except Exception:
            continue
        if not x or x.get("type") != "story" or not x.get("title") or (x.get("score") or 0) < 60:
            continue
        pts, com = x.get("score", 0), x.get("descendants", 0)
        title = re.sub(r"\s*\[(pdf|video)\]\s*$", "", x["title"], flags=re.I)
        score = 22 + 18 * math.log10(max(pts, 10)) + min(8, com / 60)
        url = x.get("url") or f"https://news.ycombinator.com/item?id={i}"
        out.append(cand(title, url, "Hacker News", f"https://news.ycombinator.com/item?id={i}", dt.datetime.fromtimestamp(x.get("time", 0), dt.timezone.utc).strftime("%Y-%m-%d"),
                        f"{pts:,} upvotes · {com:,} comments", f"On the Hacker News front page with {pts:,} upvotes and {com:,} comments.", score, "community",
                        ctx=title, hint="ai-tech"))
    return out


def hn_search(industry, words, rx, days=14, n=8):
    """Fill search: most-upvoted Hacker News stories this week that clearly match an industry."""
    ts = int((NOW - dt.timedelta(days=days)).timestamp())
    out = []
    for w in words:
        q = urllib.parse.urlencode({"query": w, "tags": "story", "numericFilters": f"created_at_i>{ts},points>8", "hitsPerPage": 20})
        try:
            hits = getjson("https://hn.algolia.com/api/v1/search?" + q).get("hits", [])
        except Exception:
            continue
        for h in hits:
            t = h.get("title") or ""
            if not rx.search(t.lower()):
                continue
            pts, com = h.get("points") or 0, h.get("num_comments") or 0
            score = 22 + 18 * math.log10(max(pts, 10)) + min(8, com / 60)
            out.append(cand(t, h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}", "Hacker News", f"https://news.ycombinator.com/item?id={h['objectID']}",
                            iso(h.get("created_at", "")), f"{pts:,} upvotes · {com:,} comments", f"Upvoted {pts:,} times on Hacker News this week.", score, "community",
                            ctx=t, hint=industry))
    out.sort(key=lambda c: -c["score"])
    return out[:n]


# --------------------------------------------------------------- 5. Mastodon trending links (most-shared news across the fediverse)
def mastodon_links():
    agg = {}
    for inst in ("mastodon.social", "mstdn.social", "mastodon.online", "mas.to", "techhub.social"):
        for off in (0, 20):
            try:
                links = getjson(f"https://{inst}/api/v1/trends/links?limit=20&offset={off}", tries=2, timeout=20)
            except Exception:
                break
            for l in links:
                u = (l.get("url") or "").split("?")[0]
                if not u or (l.get("language") or "en") != "en":
                    continue
                acc = sum(int(h.get("accounts") or 0) for h in (l.get("history") or [])[:3])
                uses = sum(int(h.get("uses") or 0) for h in (l.get("history") or [])[:3])
                a = agg.setdefault(u, {"l": l, "acc": 0, "uses": 0, "inst": set()})
                a["acc"] += acc
                a["uses"] += uses
                a["inst"].add(inst)
    out = []
    for u, a in agg.items():
        l = a["l"]
        if a["acc"] < 15:
            continue
        prov = clean(l.get("provider_name")) or urllib.parse.urlparse(u).netloc.replace("www.", "")
        score = 30 + 16 * math.log10(a["acc"]) + 2 * len(a["inst"])
        out.append(cand(clean(l.get("title")), u, f"Mastodon trending · {prov}", "https://joinmastodon.org/", iso(l.get("published_at") or NOW.isoformat()),
                        f"{a['acc']:,} people sharing", f"Shared by {a['acc']:,} people across {len(a['inst'])} Mastodon servers in the last 3 days (via {prov}).",
                        score, "social", ctx=clean(l.get("title"))))
    return out


# --------------------------------------------------------------- 6. GitHub breakout repos (created this week, by stars)
def github_breakouts():
    """New repos gaining stars fastest: last 7 days (stars > 150) plus a fast-rising pass over the last 48 hours (stars > 40)."""
    h = {"Accept": "application/vnd.github+json"}
    if GH_TOKEN:
        h["Authorization"] = "Bearer " + GH_TOKEN
    items, seen = [], set()
    for days, floor in ((7, 150), (2, 40)):
        since = (NOW - dt.timedelta(days=days)).strftime("%Y-%m-%d")
        try:
            d = getjson(f"https://api.github.com/search/repositories?q=created:%3E{since}+stars:%3E{floor}&sort=stars&order=desc&per_page=40", headers=h, timeout=25)
        except Exception as e:
            if days == 7:
                raise
            print("GitHub fast-rising pass skipped:", repr(e)[:100])
            continue
        for r in d.get("items", []):
            if r.get("full_name") not in seen:
                seen.add(r.get("full_name"))
                items.append(r)
        time.sleep(1)
    out = []
    for r in items:
        st, name = r.get("stargazers_count", 0), r.get("full_name", "")
        desc = clean(r.get("description"), 200)
        if re.search(r"awesome-|leak|crack|keygen|porn|nsfw|cheat|enhanced\b|xmrig|miner", name + " " + desc, re.I) or not desc:
            continue
        if (r.get("forks_count") or 0) < max(3, st / 150):  # star-farmed repos have stars but almost no forks
            continue
        days = max(1, (NOW - dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))).days)
        score = 24 + 15 * math.log10(max(st, 10)) + min(8, 4 * math.log10(max(st / days, 1)))
        lang = r.get("language") or "code"
        out.append(cand(f"{name} hit {st:,} GitHub stars in {days} day{'s' if days != 1 else ''}", r["html_url"], "GitHub", "https://github.com/trending", iso(r["created_at"]),
                        f"{fmt(st)} stars · {fmt(st / days)}/day", f"New {lang} project, {st:,} stars in its first {days} day{'s' if days != 1 else ''}.", score, "repo",
                        ctx=f"{name} {desc} {' '.join(r.get('topics') or [])}", hint="ai-tech", topic=name.split("/")[-1]))
        out[-1]["stat"] = f"{st:,} GitHub stars in {days} day{'s' if days != 1 else ''}"
    return out


# --------------------------------------------------------------- 7. Crypto movers (CoinGecko public API; CoinPaprika fallback)
def crypto_movers():
    out = []
    try:
        mk = getjson("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=100&price_change_percentage=24h")
        rows = [(c["name"], c["symbol"].upper(), c.get("price_change_percentage_24h") or 0, c.get("current_price") or 0, c.get("market_cap_rank") or 999,
                 f"https://www.coingecko.com/en/coins/{c['id']}") for c in mk]
        src, srcu = "CoinGecko", "https://www.coingecko.com/"
    except Exception:
        mk = getjson("https://api.coinpaprika.com/v1/tickers?limit=100")
        rows = [(c["name"], c["symbol"], c["quotes"]["USD"].get("percent_change_24h") or 0, c["quotes"]["USD"].get("price") or 0, c.get("rank") or 999,
                 f"https://coinpaprika.com/coin/{c['id']}/") for c in mk]
        src, srcu = "CoinPaprika", "https://coinpaprika.com/"
    stable = re.compile(r"usd|dai|eur|tether|wrapped|staked|bridged|weth|steth|wbtc", re.I)
    rows = [r for r in rows if not stable.search(r[0] + r[1])]
    big = sorted(rows, key=lambda r: -abs(r[2]))[:8]
    for name, sym, pct, price, rank, url in big + [r for r in rows if r[1] in ("BTC", "ETH")]:
        if any(o["topic"] == name for o in out):
            continue
        dirn = "up" if pct >= 0 else "down"
        pr = f"${price:,.2f}" if price >= 1 else f"${price:.4g}"
        score = 44 + min(34, 1.6 * abs(pct)) + (12 if rank <= 10 else 6 if rank <= 30 else 0)
        out.append(cand(f"{name} ({sym}) is {dirn} {abs(pct):.1f}% in 24 hours", url, src, srcu, NOW.strftime("%Y-%m-%d"),
                        f"{'+' if pct >= 0 else '-'}{abs(pct):.1f}% in 24h", f"{name} trades near {pr}, {dirn} {abs(pct):.1f}% over the past day (market cap rank #{rank}).",
                        score, "market", ctx=f"{name} crypto token", hint="crypto-web3", topic=name))
    try:
        tr = getjson("https://api.coingecko.com/api/v3/search/trending")
        for c in tr.get("coins", [])[:5]:
            it = c["item"]
            out.append(cand(f"{it['name']} ({it['symbol'].upper()}) is one of the most-searched coins on CoinGecko today", f"https://www.coingecko.com/en/coins/{it['id']}",
                            "CoinGecko trending", "https://www.coingecko.com/", NOW.strftime("%Y-%m-%d"), "Top 5 most-searched coin",
                            f"Among the top 5 coins traders searched for on CoinGecko in the last 24 hours (rank #{it.get('market_cap_rank') or 'unranked'}).",
                            58, "market", ctx=f"{it['name']} crypto token", hint="crypto-web3", topic=it["name"]))
    except Exception:
        pass
    return out


# --------------------------------------------------------------- 8. Space: Spaceflight News API + Launch Library 2
def space_news():
    d = getjson("https://api.spaceflightnewsapi.net/v4/articles/?limit=30&ordering=-published_at")
    out = []
    for a in d.get("results", []):
        t = a.get("title") or ""
        if re.search(r"science activation|awards .*contract|seeks proposals|media accreditation|webinar|town hall", t, re.I):
            continue
        boost = 10 if re.search(r"starship|artemis|moon|mars|asteroid|record|first|explod|crash|alien|black hole|webb|failure|anomaly", t, re.I) else 0
        out.append(cand(t, a["url"], f"Spaceflight News · {a.get('news_site','')}", "https://spaceflightnewsapi.net/", iso(a.get("published_at", "")),
                        "Space news today", f"Reported by {a.get('news_site','')} via the Spaceflight News API.", 46 + boost, "news", ctx=t, hint="space-science"))
    return out[:12]


def launches():
    d = getjson("https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=12&mode=list")
    out = []
    for l in d.get("results", []):
        net = l.get("net", "")
        try:
            when = dt.datetime.fromisoformat(net.replace("Z", "+00:00"))
        except Exception:
            continue
        hrs = (when - NOW).total_seconds() / 3600
        if hrs < -24 or hrs > 24 * 10:
            continue
        if not re.search(r"starship|falcon heavy|artemis|new glenn|crew|dragon|starliner|sls|ariane|vulcan|electron|neutron", l.get("name", ""), re.I) and hrs > 48:
            continue
        name, status = l.get("name", ""), (l.get("status") or {}).get("name", "")
        big = re.search(r"starship|falcon heavy|artemis|new glenn|crew|dragon|starliner|sls", name, re.I)
        verb = "launched" if "Success" in status else ("failed" if "Fail" in status else "is set to launch")
        note = f"{name} {verb} {when.strftime('%b %d, %H:%M UTC')}." if verb != "is set to launch" else f"Liftoff window opens {when.strftime('%b %d, %H:%M UTC')} ({status})."
        out.append(cand(f"{name} {verb}", f"https://thespacedevs.com/", "Launch Library 2", "https://thespacedevs.com/llapi", when.strftime("%Y-%m-%d"),
                        status or "Upcoming launch", note, 50 + (22 if big else 0) + (10 if verb == "failed" else 0), "event", ctx=name + " rocket launch", hint="space-science", topic=name))
    return out[:4]


# --------------------------------------------------------------- 9. USGS earthquakes + NOAA extreme weather (public domain)
def quakes():
    d = getjson("https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson")
    out = []
    for f in sorted(d["features"], key=lambda f: -(f["properties"].get("mag") or 0))[:8]:
        p = f["properties"]
        m = p.get("mag") or 0
        if m < 5.5 and not p.get("felt"):
            continue
        felt = p.get("felt") or 0
        score = 12 + 9.5 * m + (8 if p.get("tsunami") else 0) + min(10, 3 * math.log10(max(felt, 1)))
        when = dt.datetime.fromtimestamp(p["time"] / 1000, dt.timezone.utc)
        out.append(cand(f"Magnitude {m:.1f} earthquake hits {p.get('place') or 'a remote area'}", p.get("url") or "https://earthquake.usgs.gov/", "USGS",
                        "https://earthquake.usgs.gov/earthquakes/feed/", when.strftime("%Y-%m-%d"), f"M{m:.1f}" + (f" · felt by {felt:,}" if felt else "") + (" · tsunami flag" if p.get("tsunami") else ""),
                        f"USGS recorded a magnitude {m:.1f} quake {when.strftime('%b %d at %H:%M UTC')}" + (f"; {felt:,} people reported feeling it." if felt else "."),
                        score, "event", ctx="earthquake " + (p.get("place") or ""), hint="energy-climate", topic=f"the M{m:.1f} {('quake near ' + p['place'].split(' of ')[-1]) if p.get('place') else 'earthquake'}"))
    return out


def noaa_alerts():
    d = getjson("https://api.weather.gov/alerts/active?status=actual&severity=Extreme,Severe", headers={"Accept": "application/geo+json"})
    groups = {}
    for f in d.get("features", []):
        p = f["properties"]
        ev = p.get("event") or ""
        if re.search(r"marine|freezing spray|small craft|gale|hazardous seas|storm warning$|rip current|beach", ev, re.I) and "Winter" not in ev:
            continue
        g = groups.setdefault(ev, {"n": 0, "states": set(), "sev": p.get("severity"), "sent": p.get("sent", "")})
        g["n"] += 1
        for code in (p.get("geocode") or {}).get("UGC") or []:
            if re.match(r"^[A-Z]{2}[CZ]\d{3}$", code):
                g["states"].add(code[:2])
        if p.get("severity") == "Extreme":
            g["sev"] = "Extreme"
    out = []
    for ev, g in sorted(groups.items(), key=lambda kv: -kv[1]["n"])[:6]:
        st = sorted(g["states"])
        where = ", ".join(st[:6]) + (f" +{len(st) - 6} more" if len(st) > 6 else "") if st else "the U.S."
        big = re.search(r"tornado|hurricane|blizzard|ice storm|extreme|tsunami|winter storm|flash flood|red flag|excessive heat", ev, re.I)
        score = 46 + min(22, 7 * math.log10(g["n"] + 1)) + (10 if big else 0) + (8 if g["sev"] == "Extreme" else 0) + min(8, len(st))
        plural = ev if g["n"] == 1 else (ev[:-5] + "Watches" if ev.endswith("Watch") else ev + "s")
        out.append(cand(f"{g['n']} active {plural} across {where}", "https://www.weather.gov/alerts", "NOAA National Weather Service",
                        "https://www.weather.gov/documentation/services-web-api", iso(g["sent"]), f"{g['n']} alerts · {len(st) or 1} state{'s' if len(st) != 1 else ''}",
                        f"The National Weather Service has {g['n']} {g['sev'].lower()} {ev.lower()} alert{'s' if g['n'] != 1 else ''} in effect right now.", score, "event",
                        ctx=f"weather {ev}", hint="energy-climate", topic=f"the {ev.lower()} alerts in {where}"))
    return out


# --------------------------------------------------------------- 10. Recalls: CPSC + openFDA (public domain / CC0)
BRANDS = re.compile(r"\b(amazon|walmart|target|costco|ikea|anker|apple|samsung|fisher-price|mattel|graco|peloton|stanley|yeti|dyson|ninja|instant pot|keurig|"
                    r"cuisinart|kidde|lg|ge|whirlpool|honda|toyota|ford|trader joe|kroger|aldi|dollar general|home depot|lowe|wayfair|temu|shein|nike|lululemon|"
                    r"gerber|similac|kraft|nestle|tyson|hershey|mars|frito|pepsi|coca-cola|starbucks|mcdonald)\b", re.I)


def units(s):
    m = re.search(r"([\d.,]+)\s*(million)?", s or "", re.I)
    if not m:
        return 0
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return 0
    return v * (1e6 if m.group(2) else 1)


def cpsc_recalls():
    start = (NOW - dt.timedelta(days=30)).strftime("%Y-%m-%d")
    data = getjson(f"https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart={start}")
    out = []
    for r in data:
        prods = r.get("Products") or [{}]
        u = sum(units(p.get("NumberOfUnits")) for p in prods)
        title = r.get("Title") or "Product recall"
        retail = " ".join(x.get("Name", "") for x in (r.get("Retailers") or []))
        hz = " ".join(x.get("Name", "") for x in (r.get("Hazards") or []))
        inj = " ".join(x.get("Name", "") for x in (r.get("Injuries") or []))
        score = 44 + min(26, 5 * math.log10(max(u, 10))) + (8 if BRANDS.search(title + retail) else 0) + (6 if re.search(r"death|died|deaths", hz + inj, re.I) else 0) \
            + (4 if re.search(r"amazon|walmart|target|costco|home depot", retail, re.I) else 0)
        sold = "Amazon" if "amazon" in retail.lower() else ("Walmart" if "walmart" in retail.lower() else "")
        m = f"{fmt(u)} units" if u else "Recall"
        out.append(cand(title, r.get("URL") or "https://www.cpsc.gov/Recalls", "U.S. CPSC", "https://www.cpsc.gov/Recalls", iso(r.get("RecallDate") or ""),
                        m + (f" · sold on {sold}" if sold else ""), (f"About {u:,.0f} units affected. " if u else "") + "Check the CPSC notice for model numbers and the remedy.",
                        score, "recall", ctx=f"recall {title} {retail}", hint="consumer-products-recalls", topic=f"the {clean(prods[0].get('Name') or re.sub(r'^.*?Recalls?\s+|\s+Due to.*$', '', title), 60)} recall"))
    out.sort(key=lambda c: -c["score"])
    return out[:12]


def fda_recalls():
    out = []
    since = (NOW - dt.timedelta(days=60)).strftime("%Y%m%d")
    for kind, hint in (("food", "food-restaurants"), ("drug", "health-longevity")):
        try:
            data = getjson(f"https://api.fda.gov/{kind}/enforcement.json?search=classification:%22Class+I%22+AND+report_date:[{since}+TO+29991231]&sort=report_date:desc&limit=25")
        except Exception:
            continue
        seen = set()
        for r in data.get("results", []):
            firm = clean(r.get("recalling_firm"), 60)
            if firm.isupper():
                firm = re.sub(r"\b(Llc|Inc|Co|Usa)\b", lambda m: m.group(0).upper(), firm.title())
            if firm in seen:
                continue
            seen.add(firm)
            why = clean(r.get("reason_for_recall"), 110)
            prod = clean(r.get("product_description"), 70)
            nationwide = re.search(r"nationwide|all states|throughout the (u\.s|united states)", r.get("distribution_pattern") or "", re.I)
            d = r.get("report_date", "")
            d = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d
            bug = re.search(r"salmonella|listeria|e\. ?coli|botulism|undeclared|glass|metal|lead", why, re.I)
            score = 50 + (10 if nationwide else 0) + (8 if bug else 0) + (6 if BRANDS.search(firm + prod) else 0)
            out.append(cand(f"{firm} recall: {why}", "https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts", f"openFDA {kind} recalls",
                            "https://open.fda.gov/apis/", d, "Class I (most serious)" + (" · nationwide" if nationwide else ""),
                            f"FDA Class I {kind} recall for {prod}. Quantity: {clean(r.get('product_quantity'), 50) or 'not listed'}.", score, "recall",
                            ctx=f"recall {kind} {why} {prod}", hint=[hint, "consumer-products-recalls"], topic=f"the {firm} {kind} recall"))
    return out


# --------------------------------------------------------------- 11. FAA airport delays and ground stops (public domain)
def faa_delays():
    root = ET.fromstring(get("https://nasstatus.faa.gov/api/airport-status-information"))
    out = []
    for dtp in root.iter("Delay_type"):
        kind = dtp.findtext("Name") or ""
        for el in list(dtp.iter("Program")) + list(dtp.iter("Delay")) + list(dtp.iter("Airport")):
            ap = el.findtext("ARPT")
            if not ap:
                continue
            reason = clean(el.findtext("Reason") or "", 80)
            if reason.startswith("!"):
                reason = "NOTAM closure"
            avg = el.findtext("Avg") or el.findtext(".//Max") or ""
            if re.search(r"closure", kind, re.I):
                continue
            big = re.search(r"ground stop", kind, re.I) or re.search(r"ground delay", kind, re.I)
            score = 52 + (16 if big else 6) + (6 if ap in ("JFK", "LGA", "EWR", "ATL", "ORD", "LAX", "DFW", "DEN", "SFO", "BOS", "MIA", "SEA", "LAS", "MCO", "CLT") else 0)
            what = "Ground stop" if re.search("ground stop", kind, re.I) else "Ground delay program" if re.search("ground delay", kind, re.I) else "Flight delays"
            for a, b in (("RWY:", "runway "), ("WX:", "weather: "), ("STAFF:", "staffing "), ("VOL:", "traffic volume "), ("EQ:", "equipment "), ("TM Initiatives:", ""), ("OTHER:", "")):
                reason = reason.replace(a, b)
            reason = re.sub(r"\b(\w+) \1\b", r"\1", re.sub(r"\s+", " ", reason).strip().lower())
            title = f"{what} at {ap} airport" + (f" ({reason})" if reason else "")
            out.append(cand(title, f"https://nasstatus.faa.gov/", "FAA National Airspace System Status", "https://nasstatus.faa.gov/", NOW.strftime("%Y-%m-%d"),
                            (f"avg delay {avg}" if avg else kind), f"FAA status board shows {kind.lower()} at {ap}" + (f" because of {reason.lower()}" if reason else "") + ".",
                            score, "event", ctx=f"airport flight delays {ap}", hint="travel-aviation", topic=f"the {ap} delays"))
    return out[:8]


# --------------------------------------------------------------- 12. Apple charts (official Apple Marketing Tools RSS feeds)
def apple_charts():
    out = []
    feeds = [("music/most-played/15/songs", "Apple Music top songs", "entertainment-pop-culture", "song", 56),
             ("podcasts/top/15/podcasts", "Apple Podcasts top shows", "media-creator-economy", "podcast", 54),
             ("apps/top-free/25/apps", "App Store top free apps", None, "app", 54),
             ("apps/top-paid/25/apps", "App Store top paid apps", None, "app", 48),
             ("podcasts/top/15/podcast-episodes", "Apple Podcasts top episodes", "media-creator-economy", "episode", 50),
             ]
    for path, label, hint, noun, base in feeds:
        try:
            d = getjson(f"https://rss.marketingtools.apple.com/api/v2/us/{path}.json", timeout=20, tries=2)
        except Exception:
            continue
        for rank, r in enumerate(d["feed"]["results"], 1):
            name, artist = r.get("name", ""), r.get("artistName", "")
            genres = " ".join(g.get("name", "") for g in r.get("genres", []))
            h = hint
            if noun == "app":
                h = "ecommerce-retail" if re.search(r"shopping", genres, re.I) else "ai-tech" if re.search(r"productivity|utilities|ai|chat", genres + name, re.I) else \
                    "media-creator-economy" if re.search(r"social|photo|entertainment", genres, re.I) else "travel-aviation" if re.search(r"travel", genres, re.I) else \
                    "food-restaurants" if re.search(r"food", genres, re.I) else "personal-finance-economy" if re.search(r"finance", genres, re.I) else None
                if not h or rank > 15:
                    continue
            what = f"{name} by {artist}" if noun in ("song", "book", "episode") else name
            out.append(cand(f"{what} is #{rank} on {label.replace(' top', '')}", r.get("url") or "https://www.apple.com/", label, "https://rss.marketingtools.apple.com/",
                            NOW.strftime("%Y-%m-%d"), f"#{rank} in the U.S.", f"#{rank} on {label} in the U.S. today ({genres.split(' ')[0] if genres else noun}).",
                            base + 12 - rank, "chart", ctx=f"{name} {artist} {genres} {noun}", hint=h, topic=name))
            out[-1]["stat"] = f"#{rank} on {label} in the U.S."
    return out


# --------------------------------------------------------------- 13. Cyber: CISA Known Exploited Vulnerabilities (CC0)
def cisa_kev():
    data = getjson("https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json")
    v = sorted(data["vulnerabilities"], key=lambda x: x.get("dateAdded", ""), reverse=True)[:10]
    out = []
    for x in v:
        vend = f"{x['vendorProject']} {x['product']}"
        rw = (x.get("knownRansomwareCampaignUse") or "").lower() == "known"
        famous = re.search(r"microsoft|windows|apple|ios|chrome|google|cisco|fortinet|ivanti|citrix|vmware|android|samsung|oracle|adobe|zoom|palo alto", vend, re.I)
        out.append(cand(f"Hackers are actively exploiting a {vend} flaw ({x['cveID']})", f"https://nvd.nist.gov/vuln/detail/{x['cveID']}", "CISA KEV catalog",
                        "https://www.cisa.gov/known-exploited-vulnerabilities-catalog", x.get("dateAdded"), "Exploited in the wild" + (" · ransomware" if rw else ""),
                        f"CISA confirmed active exploitation and set a fix deadline of {x.get('dueDate','')} for federal agencies.", 46 + (14 if famous else 0) + (8 if rw else 0),
                        "alert", ctx=f"cyber vulnerability exploit {vend}", hint="cybersecurity-privacy", topic=f"the {vend} exploit"))
    return out


# --------------------------------------------------------------- 14. Economy + markets data (public domain / cited)
def bls_jobs():
    d = getjson("https://api.bls.gov/publicAPI/v2/timeseries/data/LNS14000000")
    s = d["Results"]["series"][0]["data"]
    cur, prev = float(s[0]["value"]), float(s[1]["value"])
    yr = next((float(x["value"]) for x in s if x["year"] == str(int(s[0]["year"]) - 1) and x["period"] == s[0]["period"]), None)
    move = "rose" if cur > prev else "fell" if cur < prev else "held"
    out = [cand(f"U.S. unemployment {move} to {cur}% in {s[0]['periodName']}", "https://www.bls.gov/news.release/empsit.toc.htm", "U.S. Bureau of Labor Statistics",
                "https://www.bls.gov/developers/", f"{s[0]['year']}-{int(s[0]['period'][1:]):02d}-01", f"{cur}% (was {prev}%)",
                f"The official jobless rate was {cur}% in {s[0]['periodName']} {s[0]['year']}, versus {prev}% the month before" + (f" and {yr}% a year ago." if yr else "."),
                58 + min(14, abs(cur - prev) * 40), "data", ctx="unemployment jobs report labor market economy", hint=["personal-finance-economy", "careers-recruiting"], topic="the jobs report")]
    return out


def fred_series():
    out = []
    specs = [("MORTGAGE30US", "30-year mortgage rate", "%", "real-estate-housing", "Freddie Mac via FRED"),
             ("DGS10", "10-year Treasury yield", "%", "investing-markets", "U.S. Treasury via FRED")]
    for sid, name, unit, hint, src in specs:
        try:
            rows = [l.split(",") for l in get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}").decode().strip().splitlines()[1:]]
        except Exception:
            continue
        rows = [(d, float(v)) for d, v in rows if v not in (".", "")]
        if len(rows) < 260:
            continue
        d, v = rows[-1]
        p = rows[-2][1]
        yago = rows[-53][1] if sid == "MORTGAGE30US" else rows[-252][1]
        lo = min(x[1] for x in rows[-(52 if sid == 'MORTGAGE30US' else 252):])
        chg = v - yago
        ext = " (a 1-year low)" if v <= lo else ""
        score = 56 + min(18, abs(chg) * 18) + (8 if ext else 0)
        out.append(cand(f"The {name} is {v:.2f}{unit}{ext}, {'up' if chg >= 0 else 'down'} {abs(chg):.2f} points from a year ago", f"https://fred.stlouisfed.org/series/{sid}", src,
                        "https://fred.stlouisfed.org/", d, f"{v:.2f}{unit} · {'+' if v - p >= 0 else ''}{v - p:.2f} this week",
                        f"Latest reading {v:.2f}{unit} on {d}; it was {yago:.2f}{unit} a year earlier.", score, "data", ctx=name, hint=hint, topic=f"the {name}"))
    return out


def treasury_debt():
    rows = getjson("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=260")["data"]
    tot = float(rows[0]["tot_pub_debt_out_amt"])
    yr = float(rows[-1]["tot_pub_debt_out_amt"])
    per_day = (tot - yr) / max(1, (dt.date.fromisoformat(rows[0]["record_date"]) - dt.date.fromisoformat(rows[-1]["record_date"])).days)
    return [cand(f"The U.S. national debt just hit ${tot / 1e12:,.2f} trillion, growing about ${fmt(per_day)} a day", "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/",
                 "U.S. Treasury Fiscal Data", "https://fiscaldata.treasury.gov/api-documentation/", rows[0]["record_date"], f"${tot / 1e12:,.2f}T · +${fmt(per_day)}/day",
                 f"Debt to the Penny shows ${tot:,.0f} on {rows[0]['record_date']}, up ${fmt(tot - yr)} in about a year.", 62, "data",
                 ctx="national debt economy treasury", hint=["personal-finance-economy", "investing-markets"], topic="the national debt")]


# --------------------------------------------------------------- 15. Demoted official records (kept, but only when they are big news)
def sec_ipos():
    raw = get("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=S-1&count=40&output=atom")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out, seen = [], set()
    for e in ET.fromstring(raw).findall("a:entry", ns):
        m = re.match(r"(S-1)\s*-\s*(.+?)\s*\(\d+\)", e.findtext("a:title", "", ns))
        if not m:
            continue  # amendments and blank-check shells are routine: skip
        co = m.group(2).title().replace("Inc.", "Inc").replace("Llc", "LLC")
        if co in seen or re.search(r"acquisition|capital|trust|fund|holdings? corp|spac|bitcoin etf", co, re.I):
            continue
        seen.add(co)
        link = e.find("a:link", ns).attrib.get("href") if e.find("a:link", ns) is not None else "https://www.sec.gov/"
        out.append(cand(f"{co} just filed to go public", link, "SEC EDGAR", "https://www.sec.gov/edgar/search/", iso(e.findtext("a:updated", "", ns)), "New IPO filing (S-1)",
                        "Fresh S-1 registration on SEC EDGAR, the first public look at the company's numbers.", 40, "filing", ctx=f"ipo {co} company", hint="business-startups", topic=co))
        if len(out) >= 4:
            break
    return out


def federal_register_big():
    q = [("per_page", "40"), ("order", "newest"), ("conditions[significant]", "1")] + [("fields[]", f) for f in ("title", "html_url", "publication_date", "type", "agencies")]
    d = getjson("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(q))
    q2 = [("per_page", "20"), ("order", "newest"), ("conditions[type][]", "PRESDOCU")] + [("fields[]", f) for f in ("title", "html_url", "publication_date", "type", "agencies")]
    d2 = getjson("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(q2))
    dull = re.compile(r"information collection|sunshine act|meeting|paperwork|correction|delegation|technical amendment|extension of comment|"
                      r"adjustment|inflation adjustment|airworthiness|establishment of class|amendment of class|safety zone|special local|drawbridge", re.I)
    out = []
    for r in (d.get("results", []) + d2.get("results", [])):
        t = r.get("title") or ""
        if dull.search(t):
            continue
        ag = ", ".join(a.get("name") or "" for a in (r.get("agencies") or []) if a.get("name"))[:70]
        pres = r.get("type") == "Presidential Document"
        score = 38 + (10 if pres else 0) + (8 if re.search(r"tariff|ban|ai|artificial intelligence|immigration|student|loan|tax|crypto|housing|drug|price|social media|tiktok", t, re.I) else 0)
        out.append(cand(t, r["html_url"], "Federal Register", "https://www.federalregister.gov/developers/documentation/api/v1", r.get("publication_date"),
                        "Presidential action" if pres else "Significant federal rule", f"{r.get('type')} from {ag or 'the federal government'}.", score, "filing",
                        ctx=f"{t} {ag} policy regulation", hint="legal-policy"))
    return out[:10]


def arxiv_ai():
    raw = get("https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.CL+OR+cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=40")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(raw).findall("a:entry", ns):
        t = clean(e.findtext("a:title", "", ns))
        if not re.search(r"\b(llm|language model|agent|agents|gpt|reasoning|benchmark|jailbreak|hallucinat|safety|deception|robot|video|diffusion)\b", t, re.I):
            continue
        out.append(cand(t, e.findtext("a:id", "", ns).replace("http://", "https://"), "arXiv", "https://arxiv.org/help/api", e.findtext("a:published", "", ns),
                        "New AI research paper", "Fresh preprint on arXiv (not yet peer reviewed).", 36 + (8 if re.search(r"jailbreak|deception|hallucinat|safety|beats|outperform", t, re.I) else 0),
                        "paper", ctx=t, hint=["ai-tech", "space-science"]))
        if len(out) >= 5:
            break
    return out


# --------------------------------------------------------------- OpenAlex: newly published, already-cited research (CC0 metadata)
def openalex_papers():
    since = (NOW - dt.timedelta(days=10)).strftime("%Y-%m-%d")
    q = urllib.parse.urlencode({"filter": f"from_publication_date:{since},to_publication_date:{NOW.strftime('%Y-%m-%d')},type:article,has_doi:true",
                                "sort": "cited_by_count:desc", "per_page": "40", "mailto": "daniel@drvstaffing.com",
                                "select": "id,doi,display_name,publication_date,cited_by_count,primary_location,primary_topic,authorships"})
    d = getjson("https://api.openalex.org/works?" + q, tries=2, timeout=30)
    out, seen = [], set()
    for w in d.get("results", []):
        t, cites = clean(w.get("display_name"), 160), int(w.get("cited_by_count") or 0)
        if not t or cites < 8 or t.lower() in seen or re.search(r"^(erratum|correction|retraction|editorial|preface)\b", t, re.I):
            continue
        seen.add(t.lower())
        src = clean((((w.get("primary_location") or {}).get("source") or {}).get("display_name")) or "a journal", 60)
        pt = w.get("primary_topic") or {}
        field = clean(((pt.get("field") or {}).get("display_name")) or "", 60)
        sub = clean(((pt.get("subfield") or {}).get("display_name")) or "", 60)
        n_auth = len(w.get("authorships") or [])
        days = max(1, (NOW.date() - dt.date.fromisoformat(w["publication_date"])).days) if w.get("publication_date") else 7
        hint = ("health-longevity" if re.search(r"medicine|health|nursing|immunology|neuroscience|pharmac|biochem", field, re.I) else
                "ai-tech" if re.search(r"computer|artificial|engineering", field, re.I) else
                "energy-climate" if re.search(r"environment|energy|earth", field, re.I) else "space-science")
        score = 26 + 13 * math.log10(max(cites, 2)) + min(6, 12 / days)
        c = cand(t, w.get("doi") or w.get("id"), "OpenAlex new research", "https://openalex.org/", w.get("publication_date"),
                 f"{cites:,} citations in {days} day{'s' if days != 1 else ''}", f"New paper in {src} ({sub or field or 'research'}), already cited {cites:,} times since {w.get('publication_date')}.",
                 score, "paper", ctx=f"{t} {field} {sub} research study science", hint=hint)
        c["stat"] = f"Cited {cites:,} times in its first {days} day{'s' if days != 1 else ''}"
        out.append(c)
        if len(out) >= 12:
            break
    return out


# --------------------------------------------------------------- SEC EDGAR: major 8-K events at listed companies (public domain)
_8K_ITEMS = {"2.01": ("completed an acquisition or sale of assets", 46), "1.03": ("filed for bankruptcy or receivership", 52),
             "5.01": ("reported a change in control", 48), "1.01": ("signed a material definitive agreement", 34)}


def sec_major_8k():
    try:
        tick = getjson("https://www.sec.gov/files/company_tickers.json", tries=2, timeout=30)
        tickers, rank = {}, {}
        for i, v in enumerate(tick.values()):  # first listing per company = its main (common stock) ticker and best market-value rank
            tickers.setdefault(int(v["cik_str"]), v["ticker"])
            rank.setdefault(int(v["cik_str"]), i)  # the file is ordered roughly by market value
    except Exception:
        tickers, rank = {}, {}
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out, seen = [], set()
    for start in (0, 100):
        try:
            raw = get(f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&count=100&start={start}&output=atom", tries=2, timeout=30)
        except Exception:
            break
        for e in ET.fromstring(raw).findall("a:entry", ns):
            m = re.match(r"8-K\s*-\s*(.+?)\s*\((\d+)\)", e.findtext("a:title", "", ns))
            if not m:
                continue
            co, cik = m.group(1), int(m.group(2))
            if cik not in tickers or cik in seen:
                continue
            items = re.findall(r"Item (\d\.\d\d)", e.findtext("a:summary", "", ns))
            hit = next((i for i in ("1.03", "2.01", "5.01", "1.01") if i in items), None)
            if not hit or (hit == "1.01" and rank.get(cik, 9999) > 500):  # material agreements only for the ~500 largest listed companies
                continue
            seen.add(cik)
            what, base = _8K_ITEMS[hit]
            big = rank.get(cik, 9999) < 1000
            name = co.title().replace(" Inc", " Inc").replace("Llc", "LLC").replace("Corp", "Corp")
            link = e.find("a:link", ns).attrib.get("href") if e.find("a:link", ns) is not None else "https://www.sec.gov/"
            c = cand(f"{name} ({tickers[cik]}) {what}", link, "SEC EDGAR", "https://www.sec.gov/edgar/search/", iso(e.findtext("a:updated", "", ns)),
                     f"8-K Item {hit} · ${tickers[cik]}", f"New 8-K filing on SEC EDGAR (Item {hit}): {name} {what}.", base + (10 if big else 0), "filing",
                     ctx=f"{name} company stock {what} merger acquisition", hint=["business-startups", "investing-markets"], topic=name)
            c["stat"] = f"${tickers[cik]} 8-K: {what}"
            out.append(c)
        time.sleep(0.5)
    return sorted(out, key=lambda c: -c["score"])[:8]



# --------------------------------------------------------------- Major-publisher headlines (direct public RSS feeds, no Google News RSS)
# Only the factual headline, publisher name, publication time and the publisher's own article link are kept.
PUB_FEEDS = [
    ("NPR", "https://feeds.npr.org/1001/rss.xml", "top", None),
    ("BBC News", "https://feeds.bbci.co.uk/news/rss.xml", "top", None),
    ("CBS News", "https://www.cbsnews.com/latest/rss/main", "top", None),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "business", "business-startups"),
    ("NPR", "https://feeds.npr.org/1006/rss.xml", "business", "personal-finance-economy"),
    ("TechCrunch", "https://techcrunch.com/feed/", "tech", "ai-tech"),
    ("The Verge", "https://www.theverge.com/rss/index.xml", "tech", "ai-tech"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "tech", "ai-tech"),
    ("Variety", "https://variety.com/feed/", "ent", "entertainment-pop-culture"),
    ("The Hollywood Reporter", "https://www.hollywoodreporter.com/feed/", "ent", "entertainment-pop-culture"),
    ("ESPN", "https://www.espn.com/espn/rss/news", "sports", "sports-athletics"),
    ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "sports", "sports-athletics"),
    ("CBS Sports", "https://www.cbssports.com/rss/headlines/", "sports", "sports-athletics"),
    ("Wired", "https://www.wired.com/feed/rss", "tech", "ai-tech"),
    ("Mashable", "https://mashable.com/feeds/rss/all", "tech", None),
    ("Fast Company", "https://www.fastcompany.com/latest/rss", "business", "business-startups"),
    ("Gizmodo", "https://gizmodo.com/feed", "tech", "ai-tech"),
    ("Engadget", "https://www.engadget.com/rss.xml", "tech", "ai-tech"),
    ("Deadline", "https://deadline.com/feed/", "ent", "entertainment-pop-culture"),
    # Added Dec 2026: more free official public RSS feeds from mainstream / viral publishers (headline + publisher + time + link only)
    ("New York Post", "https://nypost.com/feed/", "top", None),
    ("Page Six", "https://pagesix.com/feed/", "ent", "entertainment-pop-culture"),
    ("Entrepreneur", "https://www.entrepreneur.com/latest.rss", "business", "business-startups"),
    ("Rolling Stone", "https://www.rollingstone.com/feed/", "ent", "entertainment-pop-culture"),
    ("Billboard", "https://www.billboard.com/feed/", "ent", "entertainment-pop-culture"),
    ("E! News", "https://www.eonline.com/syndication/feeds/rssfeeds/topstories.xml", "ent", "entertainment-pop-culture"),
    ("Vanity Fair", "https://www.vanityfair.com/feed/rss", "ent", "entertainment-pop-culture"),
    ("IGN", "https://www.ign.com/rss/articles/feed", "gaming", "gaming-esports"),
    ("Polygon", "https://www.polygon.com/rss/index.xml", "gaming", "gaming-esports"),
    ("Kotaku", "https://kotaku.com/rss", "gaming", "gaming-esports"),
    ("Screen Rant", "https://screenrant.com/feed/", "ent", "entertainment-pop-culture"),
    ("ABC News", "https://abcnews.go.com/abcnews/topstories", "top", None),
    ("NBC News", "https://feeds.nbcnews.com/nbcnews/public/news", "top", None),
    ("The Guardian", "https://www.theguardian.com/world/rss", "top", None),
    ("Yahoo News", "https://news.yahoo.com/rss/", "top", None),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml", "top", None),
    ("Fox News", "https://moxie.foxnews.com/google-publisher/latest.xml", "top", None),
    ("Axios", "https://api.axios.com/feed/", "top", None),
    ("Time", "https://time.com/feed/", "top", None),
    ("Business Insider", "https://www.businessinsider.com/rss", "business", "business-startups"),
    ("Fortune", "https://fortune.com/feed/", "business", "business-startups"),
    ("Inc.", "https://www.inc.com/rss/", "business", "business-startups"),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "business", "investing-markets"),
    # Added Dec 11 2026: breaking-news services (national wire / broadcast / newspaper hard-news feeds). Every URL live-tested HTTP 200 with fresh items.
    ("BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "breaking", None),
    ("BBC News", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml", "breaking", None),
    ("ABC News", "https://abcnews.go.com/abcnews/usheadlines", "breaking", None),
    ("ABC News", "https://abcnews.go.com/abcnews/internationalheadlines", "breaking", None),
    ("CBS News", "https://www.cbsnews.com/latest/rss/us", "breaking", None),
    ("CBS News", "https://www.cbsnews.com/latest/rss/world", "breaking", None),
    ("CBS News", "https://www.cbsnews.com/latest/rss/politics", "breaking", None),
    ("NBC News", "https://feeds.nbcnews.com/nbcnews/public/us-news", "breaking", None),
    ("NBC News", "https://feeds.nbcnews.com/nbcnews/public/world", "breaking", None),
    ("NBC News", "https://feeds.nbcnews.com/nbcnews/public/politics", "breaking", None),
    ("Fox News", "https://moxie.foxnews.com/google-publisher/us.xml", "breaking", None),
    ("Fox News", "https://moxie.foxnews.com/google-publisher/world.xml", "breaking", None),
    # Added Dec 13 2026 (Daniel: add CNN breaking news). rss.cnn.com RSS endpoints return an empty reply, so this is CNN's official
    # Google News sitemap (live-tested HTTP 200, direct, fresh Dec 2026 items). Parsed by the sitemap branch in _fetch_pub.
    ("CNN", "https://www.cnn.com/sitemap/news.xml", "breaking", None),
    # Added Dec 13 2026 (Daniel: add TMZ). Official TMZ RSS, live-tested HTTP 200, direct, fresh Dec 2026 items.
    ("TMZ", "https://www.tmz.com/rss.xml", "breaking", None),
    # Added Dec 22 2026 (Daniel: add Fox Business): official Fox Business Google-publisher RSS, HTTP 200, 25 fresh items.
    ("Fox Business", "https://moxie.foxbusiness.com/google-publisher/latest.xml", "breaking", None),
    # Added Dec 22 2026 (Daniel: add People.com): People's own RSS, linked as rel=alternate rss from people.com (people.com/feed is 403).
    ("People", "https://feeds-api.dotdashmeredith.com/v1/rss/google/6bb3396f-8157-4dc5-8fcf-c1bd9d415be8", "ent", "entertainment-pop-culture"),
    # Added Dec 22 2026 (Daniel: add The Weather Channel): official news sitemap listed in weather.com robots.txt, HTTP 200, fresh items.
    ("The Weather Channel", "https://weather.com/api/payload/v1/sitemaps/en-US/news.xml", "breaking", None),
    # Added Dec 22 2026 (Daniel: add Sports Illustrated): official si.com RSS, HTTP 200, fresh items.
    ("Sports Illustrated", "https://www.si.com/feed", "sports", "sports-athletics"),
    # Added Dec 22 2026 (Daniel: "Focus on these for breaking news section in particular"): USA Today, Associated Press, Reuters.
    # Publishers' own feeds refuse automated requests (402 / 403 / 401); public Flipboard publisher magazines (USA Today, AP) and the
    # public Google News RSS search for site:reuters.com carry their stories. Listed on /sources/ under the publisher's name.
    ("USA Today", "https://flipboard.com/@usatoday/top-stories-u1i7u70sz.rss", "breaking", None),
    ("Associated Press", "https://flipboard.com/@associatedpress/top-stories-u7govdf1z.rss", "breaking", None),
    ("Reuters", "https://news.google.com/rss/search?q=when:24h+site:reuters.com&hl=en-US&gl=US&ceid=US:en", "breaking", None),
    # Added Dec 25 2026 (Daniel: add these outlets to the Breaking News section). Existing industry feeds stay in place.
    ("Business Insider", "https://www.businessinsider.com/rss", "breaking", None),
    ("Page Six", "https://pagesix.com/feed/", "breaking", None),
    ("Entertainment Weekly", "https://feeds-api.dotdashmeredith.com/v1/rss/google/06e092d0-4dff-468a-93db-8d6a995730b4", "breaking", None),
    ("Engadget", "https://www.engadget.com/news-sitemap.xml", "breaking", None),
    ("BuzzFeed", "https://www.buzzfeed.com/index.xml", "breaking", None),
    # Added Dec 25 2026 (Daniel: add MSN.com, Daily Mail, and MSNBC to Breaking News).
    ("MSNBC", "https://www.msnbc.com/rss", "breaking", None),
    ("MSN", "https://news.google.com/rss/search?q=when:2d+site:msn.com+%22ar-%22&hl=en-US&gl=US&ceid=US:en", "breaking", None),
    ("Daily Mail", "https://www.dailymail.co.uk/news/index.rss", "breaking", None),
    # Added Dec 25 2026 (Daniel: The Independent, Newsmax news, National Review news, Just the News with real timestamps).
    ("The Independent", "https://www.independent.co.uk/news/rss", "breaking", None),
    ("National Review", "https://www.nationalreview.com/news/feed/", "breaking", None),
    ("Newsmax", "https://news.google.com/rss/search?q=when:1d+site:newsmax.com&hl=en-US&gl=US&ceid=US:en", "breaking", None),
    ("Just the News", "https://news.google.com/rss/search?q=when:1d+site:justthenews.com&hl=en-US&gl=US&ceid=US:en", "breaking", None),
    ("NPR", "https://feeds.npr.org/1003/rss.xml", "breaking", None),
    ("NPR", "https://feeds.npr.org/1004/rss.xml", "breaking", None),
    ("The Guardian", "https://www.theguardian.com/us-news/rss", "breaking", None),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/US.xml", "breaking", None),
    ("The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "breaking", None),
    ("The Washington Post", "https://feeds.washingtonpost.com/rss/national", "breaking", None),
    ("Sky News", "https://feeds.skynews.com/feeds/rss/home.xml", "breaking", None),
    ("Sky News", "https://feeds.skynews.com/feeds/rss/us.xml", "breaking", None),
    ("PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/headlines", "breaking", None),
    ("The Wall Street Journal", "https://feeds.a.dj.com/rss/RSSWorldNews.xml", "breaking", None),
    # Added Dec 11 2026 (Daniel: remove Al Jazeera, add conservative + more general outlets). Every URL live-tested HTTP 200 with fresh RSS items.
    ("New York Post", "https://nypost.com/news/feed/", "breaking", None),
    ("Washington Examiner", "https://www.washingtonexaminer.com/feed", "breaking", None),
    ("The Washington Times", "https://www.washingtontimes.com/rss/headlines/news/", "breaking", None),
    ("National Review", "https://www.nationalreview.com/feed/", "breaking", None),
    ("The Daily Wire", "https://www.dailywire.com/feeds/rss.xml", "breaking", None),
    ("The Federalist", "https://thefederalist.com/feed/", "breaking", None),
    ("RealClearPolitics", "https://www.realclearpolitics.com/index.xml", "breaking", None),
    ("Breitbart", "https://feeds.feedburner.com/breitbart", "breaking", None),
    ("Daily Caller", "https://dailycaller.com/feed/", "breaking", None),
    ("Washington Free Beacon", "https://freebeacon.com/feed/", "breaking", None),
    ("The Epoch Times", "https://feed.theepochtimes.com/us/feed", "breaking", None),
    ("Just the News", "https://justthenews.com/rss.xml", "breaking", None),
    ("Townhall", "https://townhall.com/feed", "breaking", None),
    ("The Blaze", "https://www.theblaze.com/feeds/feed.rss", "breaking", None),
    ("The Daily Signal", "https://www.dailysignal.com/feed/", "breaking", None),
    ("Hot Air", "https://hotair.com/feed", "breaking", None),
    ("PJ Media", "https://pjmedia.com/feed", "breaking", None),
    ("The American Conservative", "https://www.theamericanconservative.com/feed/", "breaking", None),
    ("The Hill", "https://thehill.com/homenews/feed/", "breaking", None),
    ("Politico", "https://rss.politico.com/politics-news.xml", "breaking", None),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "breaking", None),
    ("Axios", "https://api.axios.com/feed/", "breaking", None),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "breaking", None),
    ("Los Angeles Times", "https://www.latimes.com/rss2.0.xml", "breaking", None),
    ("Yahoo News", "https://news.yahoo.com/rss/", "breaking", None),
    ("Forbes", "https://www.forbes.com/business/feed/", "breaking", None),
    ("Time", "https://time.com/feed/", "breaking", None),
    # Added Dec 11 2026 (Daniel: more finance breaking news). Every URL live-tested: direct HTTP 200 (no redirect), fresh finance/markets items.
    ("Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US", "breaking", None),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain", "breaking", None),
    ("The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/WSJcomUSBusiness", "breaking", None),
    ("Bloomberg", "https://www.bloomberg.com/feeds/markets/news.rss", "breaking", None),
    ("Bloomberg", "https://www.bloomberg.com/feeds/economics/news.rss", "breaking", None),
    ("Financial Times", "https://www.ft.com/markets?format=rss", "breaking", None),
    ("Financial Times", "https://www.ft.com/companies?format=rss", "breaking", None),
    ("Seeking Alpha", "https://seekingalpha.com/market_currents.xml", "breaking", None),
    ("Benzinga", "https://www.benzinga.com/feed", "breaking", None),
    ("ZeroHedge", "https://feeds.feedburner.com/zerohedge/feed", "breaking", None),
    ("CoinDesk", "https://feeds.feedburner.com/CoinDesk", "breaking", None),
    ("Cointelegraph", "https://cointelegraph.com/rss", "breaking", None),
    ("The Motley Fool", "https://www.fool.com/a/feeds/foolwatch?apikey=foolwatch-feed", "breaking", None),
    ("Kiplinger", "https://www.kiplinger.com/feeds.xml", "breaking", None),
    ("TheStreet", "https://www.thestreet.com/.rss/feed/a4a58455-5a41-4dfa-899c-86c49b653ed8.xml", "breaking", None),
    ("CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664", "breaking", None),
    ("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_bulletins", "breaking", None),
    ("Investor's Business Daily", "https://www.investors.com/feed/", "breaking", None),
    ("Quartz", "https://qz.com/rss", "breaking", None),
    ("Fortune", "https://fortune.com/feed/fortune-feeds/?id=3230629", "breaking", None),
    # Added Dec 14 2026 (Daniel's SEO checklist): more official public RSS feeds, each live-tested HTTP 200 with fresh items, headline + link-out only.
    ("Semafor", "https://www.semafor.com/rss.xml", "breaking", None),
    ("Vox", "https://www.vox.com/rss/index.xml", "top", None),
    ("The Daily Beast", "https://www.thedailybeast.com/arc/outboundfeeds/rss/articles/", "breaking", None),
    ("HuffPost", "https://www.huffpost.com/section/politics/feed", "breaking", None),
    ("DW", "https://rss.dw.com/xml/rss-en-top", "breaking", None),
    ("France 24", "https://www.france24.com/en/rss", "breaking", None),
    ("HR Dive", "https://www.hrdive.com/feeds/news/", "business", "careers-recruiting"),
    ("The Block", "https://www.theblock.co/rss.xml", "business", "crypto-web3"),
    ("Decrypt", "https://decrypt.co/feed", "business", "crypto-web3"),
    ("Yahoo Sports", "https://sports.yahoo.com/rss/", "sports", "sports-athletics"),
    ("Space.com", "https://www.space.com/feeds/articletype/news", "science", "space-science"),
    ("Phys.org", "https://phys.org/rss-feed/", "science", "space-science"),
    ("STAT", "https://www.statnews.com/feed/", "health", "health-longevity"),
    ("SEC Press Releases", "https://www.sec.gov/news/pressreleases.rss", "business", "investing-markets"),
    ("U.S. Department of Justice", "https://www.justice.gov/news/rss?type=press_release&m=1", "legal", "legal-policy"),
    ("The White House", "https://www.whitehouse.gov/news/feed/", "legal", "legal-policy"),
    # Added Dec 14 2026 (Daniel's fuller spec): live-tested HTTP 200 with fresh items; headline + link-out only.
    ("UPI", "https://rss.upi.com/news/top_news.rss", "breaking", None),
    ("NewsNation", "https://www.newsnationnow.com/feed/", "breaking", None),
    ("Punchbowl News", "https://punchbowl.news/feed/", "breaking", None),
    ("The Free Press", "https://www.thefp.com/feed", "top", None),
    ("ProPublica", "https://feeds.propublica.org/propublica/main", "top", None),
    ("Tampa Bay Times", "https://www.tampabay.com/arc/outboundfeeds/rss/?outputType=xml", "breaking", None),
    ("Above the Law", "https://abovethelaw.com/feed/", "legal", "legal-policy"),
    ("HousingWire", "https://www.housingwire.com/feed/", "business", "real-estate-housing"),
    ("Eater", "https://www.eater.com/rss/index.xml", "ent", "food-restaurants"),
    ("Electrek", "https://electrek.co/feed/", "tech", "autos-evs"),
    ("SpaceNews", "https://spacenews.com/feed/", "science", "space-science"),
    ("CPA Practice Advisor", "https://www.cpapracticeadvisor.com/feed/", "business", "personal-finance-economy"),
    # Added Dec 14 2026 (Daniel's Google Doc upgrade brief): official primary-source releases, live-tested HTTP 200.
    ("FTC Press Releases", "https://www.ftc.gov/feeds/press-release.xml", "legal", "legal-policy"),
    ("Federal Reserve Press Releases", "https://www.federalreserve.gov/feeds/press_all.xml", "business", "investing-markets"),
    ("FDA Recalls", "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/recalls/rss.xml", "health", "consumer-products-recalls"),
    ("U.S. Federal Register (presidential documents)", "https://www.federalregister.gov/api/v1/documents.rss?conditions%5Btype%5D%5B%5D=PRESDOCU", "legal", "legal-policy"),
    # Added Dec 22 2026 (Daniel: "Add 12 more breaking news popular publications like Entertainment"): 12 popular entertainment / pop-culture
    # publications, filed with the existing Entertainment & Pop Culture outlets. Official public RSS feeds, live-tested HTTP 200 with fresh items.
    ("Us Weekly", "https://www.usmagazine.com/feed/", "ent", "entertainment-pop-culture"),
    ("IndieWire", "https://www.indiewire.com/feed/", "ent", "entertainment-pop-culture"),
    ("TheWrap", "https://www.thewrap.com/feed/", "ent", "entertainment-pop-culture"),
    ("TVLine", "https://www.tvline.com/feed/", "ent", "entertainment-pop-culture"),
    ("Collider", "https://collider.com/feed/", "ent", "entertainment-pop-culture"),
    ("Decider", "https://decider.com/feed/", "ent", "entertainment-pop-culture"),
    ("Pitchfork", "https://pitchfork.com/feed/feed-news/rss", "ent", "entertainment-pop-culture"),
    ("Consequence", "https://consequence.net/feed/", "ent", "entertainment-pop-culture"),
    ("OK! Magazine", "https://okmagazine.com/feed/", "ent", "entertainment-pop-culture"),
    ("Just Jared", "https://www.justjared.com/feed/", "ent", "entertainment-pop-culture"),
    ("Hollywood Life", "https://hollywoodlife.com/feed/", "ent", "entertainment-pop-culture"),
    ("Parade", "https://parade.com/feed", "ent", "entertainment-pop-culture"),
]


BREAKING_SECS = ("top", "breaking")
BRK_SOFT = re.compile(r"(^[A-Z][A-Z .'’-]{3,}:|\bopinion\b|\bop-ed\b|\broundup\b|\bnew study\b|\bstudy suggests\b|\bmyths?\b|\bquiz\b|\bpodcast\b|\bcartoon|"
                      r"^(we|why|how|what|the women who|the trump ally)\b.{0,12}\b(can.t|should|must|need|led to)\b|\bwe can.t\b)", re.I)  # features, opinion and soft stories never wear Breaking
BREAKING_MAX_H = 8   # a story only wears the Breaking badge while its newest headline is this fresh
PUB_NAMES = sorted({f[0] for f in PUB_FEEDS} | {"BBC"}, key=len, reverse=True)
PUB_STATUS = []   # per-feed result of the last fetch (for the build log / report)
PUB_ROWS = []     # every kept publisher headline (for matching Trends / Wikipedia topics)
_ATOM = "{http://www.w3.org/2005/Atom}"
# Dry IT / developer / sysadmin stories that an average reader would not share (mostly from Ars Technica, Wired, Gizmodo).
PUB_DEV = re.compile(r"\b(linux|kernel|sysadmin|systemd|ubuntu|debian|kubernetes|docker|npm|pypi|github|gitlab|open[- ]source|"
                     r"self[- ]host\w*|homelab|raspberry pi|CVE-\d+|zero[- ]day|vulnerabilit\w*|exploit\w*|patches|patch tuesday|"
                     r"firmware|BIOS|compilers?|rust|golang|python|javascript|typescript|SQL|database|API|CLI|terminal|"
                     r"developers?|programming|open-weight|benchmarks?)\b", re.I)
# Low-signal filler from the wider publisher set: shopping/gift listicles, advice columns, sports injury reports, photo galleries,
# puzzles, and small local crime-blotter items. Keeps the feed on shareable mainstream stories.
PUB_FILLER = re.compile(r"(^|\b)(\d+ (best|products|gifts|toys|things|reasons)\b|best .{0,40}\b(20\d\d|picks|deals)\b|gift guide|stocking stuffers?|"
                        r"injury report|practice (report|thursday|wednesday|tuesday|monday|friday)|probable pitchers|box score|"
                        r"photos:|in photos|photo gallery|live blog|hints,? clues|answers for|mini crossword|connections:|"
                        r"here'?s (what|how|why) (founders|brands|you|small)|should you|how to (decide|influence|tell)|"
                        r"discount codes?|promo codes?|\d+% off|\$\d+ off|black friday|cyber monday|\bsales?\b.{0,20}\b(now|live)\b|cheaper than)", re.I)
PUB_FILLER_URL = re.compile(r"/(product-recommendations|shopping|deals|gift-guides?|coupons?|video|videos)/", re.I)
PUB_PREFIX = re.compile(r"^\s*(WATCH|LIVE|PHOTOS|VIDEO)\s*:\s*", re.I)
# Dropped sources: GitHub / IT / developer, academic, bureaucratic and crypto-bot content is not worth sharing for an average reader.
DROPPED_SRC = ("GitHub", "Hacker News", "arXiv", "OpenAlex", "bioRxiv", "PubMed", "Federal Register", "SEC EDGAR", "Apple Books",
               "npm", "PyPI", "CoinGecko", "CoinPaprika", "CISA", "U.S. Treasury")
BANNED_PUB = re.compile(r"al[ -]?jazeera|investing\.com|redstate", re.I)   # Al Jazeera removed Dec 11 2026; Investing.com and RedState removed Dec 22 2026 at Daniel's request   # Dec 11 2026: Al Jazeera removed from the site at Daniel's request


def banned(c):
    """True if a story is led by, or sourced from, a banned publisher (Al Jazeera)."""
    if BANNED_PUB.search(c.get("source") or "") or "aljazeera" in (c.get("url") or "").lower():
        return True
    if REMOVED_PUB.search(c.get("source") or "") or REMOVED_URL.search(c.get("url") or ""):
        return True


# Dec 22 2026 (Daniel: "Remove investing.com", "Remove Redstate"): these publishers are removed everywhere, including
# archived story pages and "also covered by" mentions on other publishers' stories.
REMOVED_PUB = re.compile(r"investing\.com|redstate", re.I)
REMOVED_URL = re.compile(r"(^|//|\.)(investing\.com|redstate\.com)", re.I)


def _drop_names(text):
    """Remove Investing.com / RedState from a comma/'and' separated publisher list inside a sentence."""
    def fix_list(lst):
        names = [n.strip() for n in re.split(r",\s*(?:and\s+)?|\s+and\s+", lst) if n.strip()]
        kept = [n for n in names if not REMOVED_PUB.search(n)]
        if len(kept) == len(names):
            return lst
        if not kept:
            return ""
        if len(kept) == 1:
            return kept[0]
        return ", ".join(kept[:-1]) + " and " + kept[-1]
    # "<list> are all covering" / "is covering"
    m = re.match(r"^(.*?) (are all covering|is covering|are covering) this story", text)
    if m:
        lst = fix_list(m.group(1))
        if not lst:
            return ""
        verb = "is covering" if "," not in lst and " and " not in lst else ("are covering" if lst.count(",") == 0 else "are all covering")
        text = lst + " " + verb + " this story" + text[m.end():]
    # "Covered by N major publishers: a, b, c"
    m = re.search(r"Covered by (\d+) major publishers?: ([^·|]+)", text)
    if m:
        tail = m.group(2)
        trail = tail[len(tail.rstrip()):]
        lst = fix_list(tail.strip())
        n = len([x for x in re.split(r",\s*(?:and\s+)?|\s+and\s+", lst) if x.strip()])
        if n <= 1:
            text = text[:m.start()] + text[m.end():]
        else:
            text = text[:m.start()] + f"Covered by {n} major publishers: {lst}" + trail + text[m.end():]
    # leftover " · RedState" style trailing publisher mentions
    text = re.sub(r"\s*·\s*(<a [^>]*>)?\s*(Investing\.com|RedState)\s*(</a>)?", "", text, flags=re.I)
    if REMOVED_PUB.search(text):
        text = re.sub(r",\s*(Investing\.com|RedState)(?=\s*(,|and\b|…|$))", "", text, flags=re.I)
        text = re.sub(r"(Investing\.com|RedState)\s*(,\s*|and\s+)", "", text, flags=re.I)
        text = re.sub(r"\s+(and\s+)?(Investing\.com|RedState)\b", "", text, flags=re.I)
    text = re.sub(r"^(Investing\.com|RedState)\s*--\s*", "", text, flags=re.I)
    text = re.sub(r"\s{2,}", " ", text).strip(" ·")
    return text


def scrub_removed(st):
    """Strip Investing.com / RedState mentions from a story that is led by another publisher."""
    if isinstance(st.get("news"), list):
        st["news"] = [n for n in st["news"] if not (isinstance(n, dict) and (REMOVED_PUB.search(str(n.get("s") or "")) or REMOVED_URL.search(str(n.get("u") or ""))))]
    for k in ("note", "stat", "sum", "metric", "weak", "ctx"):
        v = st.get(k)
        if isinstance(v, str) and REMOVED_PUB.search(v):
            nv = _drop_names(v)
            if nv:
                st[k] = nv
            else:
                st.pop(k, None)
    return st


def dropped(c):
    f = (c.get("source") or "").split(" · ")[0].strip()
    return f.startswith(DROPPED_SRC) or c.get("kind") in ("repo", "filing", "paper")
PUB_JUNK = re.compile(r"\b(odds|predictions?|picks|how to watch|where to stream|power rankings|best bets|betting|fantasy|projected lineups?|"
                      r"starting lineups?|horoscope|crossword|wordle|quiz|recipe|sponsored|promo code|deals?)\b", re.I)
_PUB_STOP = set("that this with from after over into about their they have what will your says said just more than been were was are for the and but not "
                "who how why its new live updates update amid say could would should year years day days week first out off his her our you all one two has had "
                "can may might here where when there these those some any also still back being".split())
_PUB_GENERIC = set("house senate trump biden president white america american world news video watch live report reports court police state states city people "
                   "man woman men women government officials official million billion".split())


def _pub_brand(pub):
    return "BBC" if pub.startswith("BBC") else "NPR" if pub.startswith("NPR") else pub


def _pub_when(d):
    import email.utils
    d = (d or "").strip()
    if not d:
        return None
    try:
        w = email.utils.parsedate_to_datetime(d)
    except Exception:
        try:
            w = dt.datetime.fromisoformat(d.replace("Z", "+00:00"))
        except Exception:
            return None
    return w.replace(tzinfo=None) if w.tzinfo is None else w.astimezone(dt.timezone.utc).replace(tzinfo=None)


def _pub_words(t):
    return {w for w in norm_t(t).split() if len(w) > 2 and w not in _PUB_STOP}


def _pub_caps(t):
    out = set()
    for w in re.findall(r"[A-Z][\w'’.-]+", t or ""):
        n = norm_t(w.replace("’s", "").replace("'s", "")).strip(" .")
        if len(n) >= 3 and n not in _PUB_STOP and n not in _PUB_GENERIC:
            out.add(n)
    return out


def _pub_excerpt(it):
    """Publisher's own short feed description / excerpt for an item (plain text, <= 320 chars). Used only as the story-page
    'Summary' (Dec 22 2026, Daniel: add a feature that summarizes each article). Never used for classification."""
    raw = it.findtext("description") or it.findtext(_ATOM + "summary") or ""
    raw = html.unescape(raw)
    raw = re.sub(r"<(script|style)\b[\s\S]*?</\1>", " ", raw, flags=re.I)
    txt = clean(re.sub(r"<[^>]+>", " ", raw))
    txt = re.sub(r"\s*The post .*? appeared first on .*?\.?\s*$", "", txt).strip()
    txt = re.sub(r"\s*\[?(…|\.\.\.|\[&hellip;\])\]?\s*$", "…", txt)
    if re.search(r"!function\(|window\.", txt):
        return ""
    return clean(txt, 320) if len(txt) >= 25 else ""


def _fetch_pub_sitemap(feed, root):
    """Google News sitemap (<urlset><url><loc> + <news:title> + <news:publication_date>), used for CNN since its RSS is dead."""
    pub, url, sec, hint = feed
    SM, NEWS = "{http://www.sitemaps.org/schemas/sitemap/0.9}", "{http://www.google.com/schemas/sitemap-news/0.9}"
    rows = []
    for it in root.findall(SM + "url"):
        link = (it.findtext(SM + "loc") or "").strip()
        t = clean(PUB_PREFIX.sub("", html.unescape(it.findtext(NEWS + "news/" + NEWS + "title") or "")), 170)
        if not t or not link.startswith("http") or "news.google.com" in link:
            continue
        if re.search(r"cnn-underscored|/(videos?|gallery|style|travel)/", link, re.I):
            continue
        rows.append({"pub": pub, "brand": _pub_brand(pub), "sec": sec, "hint": hint, "t": t, "u": link,
                     "when": _pub_when(it.findtext(NEWS + "news/" + NEWS + "publication_date"))})
    rows.sort(key=lambda r: r["when"] or dt.datetime.min, reverse=True)
    return feed, rows[:30], ""


def _fetch_pub(feed):
    pub, url, sec, hint = feed
    try:
        root = ET.fromstring(get(url, tries=2, timeout=15, headers={"User-Agent": "Mozilla/5.0 (compatible; ViralPostIdeas/2.0; +https://viralpostideas.com)"}))
    except Exception as e:
        return feed, None, repr(e)[:100]
    rows = []
    if not (root.findall(".//item") or root.findall(".//" + _ATOM + "entry")) and root.tag.endswith("urlset"):
        return _fetch_pub_sitemap(feed, root)
    for it in (root.findall(".//item") or root.findall(".//" + _ATOM + "entry"))[:30]:
        t = clean(PUB_PREFIX.sub("", html.unescape(it.findtext("title") or it.findtext(_ATOM + "title") or "")), 170)
        link = (it.findtext("link") or "").strip()
        if not link:
            for l in it.findall(_ATOM + "link"):
                if l.get("rel", "alternate") == "alternate" and l.get("href"):
                    link = l.get("href").strip()
                    break
        link = re.sub(r"\?at_medium=RSS&at_campaign=rss$", "", link)
        if "utm_source=flipboard" in link:
            link = re.sub(r"[?&]utm_[^&#]*", "", link).rstrip("?")
        gn = "news.google.com" in link
        # Dec 22 2026: Reuters comes from the public Google News RSS search (site:reuters.com). Its item links are news.google.com
        # redirects, which this loop used to drop, so the build logged "publisher feed FAIL Reuters: 0". Keep them only when Google
        # attributes the item to this publisher; the link still opens the Reuters article. The Google News description is only the
        # headline plus publisher name, so no Summary is taken from it.
        if gn:
            src_el = it.find("source")
            gsrc = clean(src_el.text if src_el is not None else "")
            if gsrc and gsrc.lower() != pub.lower():
                continue
            t = clean(re.sub(r"\s+-\s+[^-]{2,40}$", "", t), 170) or t
        if not t or not link.startswith("http") or (gn and "news.google.com/rss/articles/" not in link):
            continue
        if pub == "National Review" and "nationalreview.com/news/" not in link and not gn:
            continue
        if pub == "Newsmax" and (re.search(r"/(opinion|newsmax-opinion|insiders)/", link, re.I) or re.search(r"\bopinion\b|to Newsmax:", t, re.I)):
            continue
        when = _pub_when(it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or it.findtext(_ATOM + "published") or it.findtext(_ATOM + "updated"))  # dc:date: TMZ RSS has no pubDate
        rows.append({"pub": pub, "brand": _pub_brand(pub), "sec": sec, "hint": hint, "t": t, "u": link, "when": when, "x": "" if gn else _pub_excerpt(it)})
    return feed, rows, ""


def publisher_headlines():
    """Headlines from major publishers' own public RSS feeds, clustered by story. A story covered by 2+ publishers scores higher."""
    import concurrent.futures as cf
    PUB_STATUS.clear(); PUB_ROWS.clear()
    allrows = []
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        for feed, rows, err in ex.map(_fetch_pub, PUB_FEEDS):
            PUB_STATUS.append({"publisher": feed[0], "url": feed[1], "sec": feed[2], "ok": rows is not None and len(rows) > 0, "items": len(rows or []), "error": err})
            print(f"  publisher feed {'OK  ' if rows else 'FAIL'} {feed[0]}: {len(rows or [])} {err}")
            allrows += rows or []
    now = dt.datetime.utcnow()
    rows, seen = [], set()
    for r in allrows:
        # Dec 14 2026: a missing publication time is no longer replaced by the build time (an old story must not look newly published).
        r["nodate"] = r["when"] is None
        r["age_h"] = 999.0 if r["nodate"] else max(0.0, (now - r["when"]).total_seconds() / 3600)
        k = (r["brand"], norm_t(r["t"]))
        if r["age_h"] > 36 or PUB_JUNK.search(r["t"]) or PUB_DEV.search(r["t"]) or PUB_FILLER.search(r["t"]) or PUB_FILLER_URL.search(r["u"]) or k in seen:
            continue
        seen.add(k)
        r["k"], r["c"] = _pub_words(r["t"]), _pub_caps(r["t"])
        rows.append(r)
    PUB_ROWS.extend(rows)

    def same(a, b):
        ov = a["k"] & b["k"]
        return len(ov) >= 3 and len(ov) / max(1, min(len(a["k"]), len(b["k"]))) >= 0.45 and len(a["c"] & b["c"]) >= 1
    clusters = []
    for r in sorted(rows, key=lambda r: (r["nodate"], r["age_h"])):
        for c in clusters:
            if any(same(r, o) for o in c):
                c.append(r)
                break
        else:
            clusters.append([r])
    out = []
    for c in clusters:
        pubs = []
        for r in c:
            if r["brand"] not in pubs:
                pubs.append(r["brand"])
        lead = next((r for r in c if not r["nodate"]), c[0])  # newest headline with a known publication time leads
        n = len(pubs)
        age = lead["age_h"]
        # Breaking: fresh hard news. Either a breaking-news-service feed carried it (US / World / Politics desks) in the last BREAKING_MAX_H hours,
        # or 2+ major news services ran it within that window.
        fresh_news = [r for r in c if r["sec"] in BREAKING_SECS and r["age_h"] <= BREAKING_MAX_H]
        fresh_news = [r for r in fresh_news if not BRK_SOFT.search(r["t"])]
        brk = bool(fresh_news) and (any(r["sec"] == "breaking" for r in fresh_news) or len({r["brand"] for r in fresh_news}) >= 2)
        if brk and lead["sec"] not in BREAKING_SECS:
            lead = min(fresh_news, key=lambda r: r["age_h"])  # a breaking story is led by the news service that reported it, not a sports/business desk
            age = lead["age_h"]
        score = 52 + 9 * (n - 1) + max(0, 10 - age * 0.6) + (2 if lead["sec"] in BREAKING_SECS else 0) + (3 if brk else 0)
        ago = "publication time not given" if lead["nodate"] else ("just now" if age < 1 else f"{int(round(age))}h ago")
        if n >= 2:
            metric = f"Covered by {n} major publishers"
            note = f"{', '.join(pubs[:-1])} and {pubs[-1]} are all covering this story. Published by {lead['pub']} {ago}."
        else:
            metric = f"{lead['pub']} · {ago}"
            note = f"Headline from {lead['pub']}, published {ago}."
        others = [r for r in c if r is not lead]
        hint = lead["hint"]
        cd = cand(lead["t"], lead["u"], lead["pub"], "{0.scheme}://{0.netloc}/".format(urllib.parse.urlparse(lead["u"])), ("" if lead["nodate"] else lead["when"].strftime("%Y-%m-%d")),
                  metric, note, score, "headline", ctx=lead["t"], hint=hint, topic=lead["t"])
        cd["pubs"] = pubs
        cd["npubs"] = n
        if brk:
            cd["brk"] = 1
            cd["brk_age_h"] = round(min(r["age_h"] for r in fresh_news), 1)
        cd["pub_age_h"] = round(age, 1)
        _x = lead.get("x") or next((r.get("x") for r in c if r.get("x")), "")
        if _x and norm_t(_x) != norm_t(lead["t"]):
            cd["sum"] = _x   # publisher feed excerpt, shown as the story summary
        if others:
            cd["news"] = [{"h": r["t"], "s": r["pub"], "u": r["u"], "pub": 1} for r in others[:3]]
        out.append(cd)
    multi = sum(1 for c in out if c["npubs"] >= 2)
    nb = sum(1 for c in out if c.get("brk"))
    print(f"Breaking news: {nb} stories flagged from {sum(1 for s in PUB_STATUS if s['ok'] and s['sec'] == 'breaking')}/{sum(1 for f in PUB_FEEDS if f[2] == 'breaking')} breaking-news feeds")
    print(f"Publisher headlines: {len(rows)} kept from {sum(1 for s in PUB_STATUS if s['ok'])}/{len(PUB_FEEDS)} feeds, {len(out)} stories, {multi} covered by 2+ publishers")
    return sorted(out, key=lambda c: -c["score"])


def publisher_context(term, n=2):
    """Headlines from the publisher feeds that name this topic (all topic words present). Replaces the old Google News lookup."""
    toks = _wiki_news_tokens(term) if "_wiki_news_tokens" in globals() else _tokens(term)
    if not toks:
        return []
    out, seen = [], set()
    for r in sorted(PUB_ROWS, key=lambda r: r["age_h"]):
        low = " " + norm_t(r["t"]) + " "
        if r["t"].lower() in seen or not all(re.search(r"\b" + re.escape(norm_t(w)) + r"\b", low) for w in toks):
            continue
        seen.add(r["t"].lower())
        out.append({"h": r["t"], "s": r["pub"], "u": r["u"], "pub": 1})
        if len(out) >= n:
            break
    return out


def attach_publisher_news(wiki_rows):
    """Wikipedia spikes: attach recent major-publisher headlines that name the subject (never asserted as the cause)."""
    got = 0
    for c in wiki_rows:
        news = publisher_context(c["topic"])
        if not news:
            continue
        got += 1
        c["news"] = news
        c["pv"] = c["note"]
        c["title"] = clean(f'{c["topic"]}: Wikipedia traffic {c["metric"].split(" · ")[-1]} overnight. Latest news: {news[0]["h"]}', 190)
        c["note"] = clean(f'{news[0]["h"]} ({news[0]["s"]}). {c["note"]}', 300)
    print(f"Wikipedia: {got} of {len(wiki_rows)} spike stories have recent publisher-headline context")

SOURCES = [
    ("Major publishers and breaking-news services (NPR, BBC, CBS, ABC, NBC, Fox, CNBC, TechCrunch, The Verge, Variety, ESPN)", publisher_headlines),
    ("Google Trends (US + 5 states)", google_trends), ("Bluesky trending topics", bluesky_trends), ("Wikipedia breakout spikes", wiki_spikes),
    ("Mastodon trending links", mastodon_links), ("Spaceflight News API", space_news), ("Launch Library 2", launches),
    ("USGS earthquakes", quakes), ("NOAA severe weather alerts", noaa_alerts), ("CPSC recalls", cpsc_recalls), ("openFDA Class I recalls", fda_recalls),
    ("FAA airport delays", faa_delays), ("Apple Music / Podcasts / App Store charts", apple_charts),
    ("BLS jobs data", bls_jobs), ("FRED mortgage + 10-year yield", fred_series),
]

"""Phase 2 layers for TrendPulse Studio (all free, keyless, commercial-safe):

* viral_posts(): high-engagement public posts right now from Bluesky (What's Hot feed), Mastodon (trending statuses) and
  Hacker News (front page via the Algolia HN API). Only short excerpts + counts are kept; every card links to the original.
* on_this_day(): Wikimedia Feed API "On this day" selected events (Wikipedia text, CC BY-SA 4.0, attributed + linked).
* HUBS: curated discovery hub pages built from the live feed; a hub is indexable only with >= 3 live stories.
* feeds(): RSS 2.0 /feed.xml plus per-topic, per-minimum-score alert feeds under /feeds/.
"""
import datetime as dt, html, json, math, re, urllib.parse
import sources as S
import industries as I

POST_MAX = 60


def excerpt(text, cap=90):
    """A short excerpt, never the whole post: at most 90 characters and at most ~60% of the original text."""
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))).strip()
    t = re.sub(r"https?://\S+", "", t).strip()
    if not t:
        return ""
    lim = min(cap, max(24, int(len(t) * 0.6)))
    if len(t) <= lim:
        return t if len(t.split()) <= 6 else " ".join(t.split()[: max(3, int(len(t.split()) * 0.6))]) + "…"
    cut = t[:lim].rsplit(" ", 1)[0].rstrip(",;:.-–—")
    return cut + "…"


def _cat(text):
    r = I.classify(text[:300])
    return r[0][0] if r else "other"


def _age_h(iso):
    try:
        t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return max(0.25, (S.NOW - t).total_seconds() / 3600)
    except Exception:
        return 12.0


def bluesky_posts():
    out, cursor = [], ""
    feed = "at://did:plc:z72i7hdynmk6r22z27h6tvur/app.bsky.feed.generator/whats-hot"
    for _ in range(2):
        d = S.getjson("https://public.api.bsky.app/xrpc/app.bsky.feed.getFeed?" + urllib.parse.urlencode({"feed": feed, "limit": 100} | ({"cursor": cursor} if cursor else {})), tries=2, timeout=25)
        for f in d.get("feed", []):
            p = f.get("post") or {}
            rec = p.get("record") or {}
            txt = rec.get("text") or ""
            langs = rec.get("langs") or ["en"]
            if not txt.strip() or "en" not in langs or p.get("labels") or (p.get("author") or {}).get("labels"):
                continue
            h = (p.get("author") or {}).get("handle", "")
            rkey = (p.get("uri") or "").rsplit("/", 1)[-1]
            likes, rp, rep, q = (int(p.get(k) or 0) for k in ("likeCount", "repostCount", "replyCount", "quoteCount"))
            created = rec.get("createdAt") or p.get("indexedAt") or ""
            out.append({"p": "bluesky", "u": f"https://bsky.app/profile/{h}/post/{rkey}", "a": "@" + h, "h": excerpt(txt), "full_len": len(txt),
                        "e": {"likes": likes, "reposts": rp + q, "replies": rep}, "d": created, "_t": txt})
        cursor = d.get("cursor") or ""
        if not cursor:
            break
    return out


def mastodon_posts():
    out, seen = [], set()
    for inst in ("mastodon.social", "mstdn.social", "mastodon.online", "mas.to", "techhub.social"):
        try:
            sts = S.getjson(f"https://{inst}/api/v1/trends/statuses?limit=40", tries=2, timeout=20)
        except Exception:
            continue
        for s_ in sts:
            if s_.get("uri") in seen or (s_.get("language") or "en") != "en" or s_.get("sensitive") or s_.get("spoiler_text"):
                continue
            seen.add(s_.get("uri"))
            txt = s_.get("content") or ""
            acct = (s_.get("account") or {}).get("acct", "")
            out.append({"p": "mastodon", "u": s_.get("url") or s_.get("uri"), "a": "@" + acct, "h": excerpt(txt),
                        "e": {"likes": int(s_.get("favourites_count") or 0), "reposts": int(s_.get("reblogs_count") or 0), "replies": int(s_.get("replies_count") or 0)},
                        "d": s_.get("created_at") or "", "_t": re.sub(r"<[^>]+>", " ", txt)})
    return out


def hn_posts():
    d = S.getjson("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=50", tries=2, timeout=20)
    out = []
    for h in d.get("hits", []):
        t = h.get("title") or ""
        if not t:
            continue
        out.append({"p": "hn", "u": f"https://news.ycombinator.com/item?id={h.get('objectID')}", "a": "@" + (h.get("author") or ""), "h": S.clean(t, 110),
                    "e": {"likes": int(h.get("points") or 0), "reposts": 0, "replies": int(h.get("num_comments") or 0)},
                    "d": h.get("created_at") or "", "_t": t, "link": h.get("url") or ""})
    return out


def viral_posts():
    posts, status = [], {}
    for name, fn in (("bluesky", bluesky_posts), ("mastodon", mastodon_posts), ("hn", hn_posts)):
        try:
            r = fn()
            status[name] = len(r)
            posts += r
        except Exception as e:
            status[name] = 0
            print(f"viral posts: {name} skipped ({e!r})"[:160])
    for p in posts:
        e = p["e"]
        eng = e["likes"] + 2 * e["reposts"] + 1.5 * e["replies"]
        age = _age_h(p["d"])
        p["eng"], p["age"] = int(eng), round(age, 1)
        p["vel"] = int(eng / age)
        p["_full"] = p.pop("_t", "")
        p["cat"] = _cat(p["_full"] + " " + p["h"])
        p["d"] = (p["d"] or "")[:16]
        p.pop("full_len", None)
        # cross-platform comparable score: engagement per hour on a log scale, scaled per platform's typical volume
        base = {"bluesky": 1.0, "mastodon": 2.2, "hn": 1.6}[p["p"]]
        p["s"] = S.clamp(12 * math.log10(max(1, eng * base)) + 8 * math.log10(max(1, p["vel"] * base)))
    posts = [p for p in posts if p["h"] and p["eng"] >= 20 and p["age"] <= 72]
    posts.sort(key=lambda p: -p["s"])
    # keep the feed varied: at most 25 per platform
    out, per = [], {}
    for p in posts:
        if per.get(p["p"], 0) < 25:
            per[p["p"]] = per.get(p["p"], 0) + 1
            out.append(p)
    out = mainstream_posts(out)
    for p in out:
        p.pop("_full", None)
    print(f"viral posts: {len(out)} kept ({status})")
    return out[:POST_MAX], status



# ------------------------------------------------------------------ mainstream filter for /viral-posts/ (Daniel: average-person stories, not niche dev/Mastodon chatter)
DEV_RX = re.compile(r"(github|gitlab|\bnpm\b|\bpypi\b|\bcrates\b|\brust\b|golang|\blinux\b|kernel|compiler|\bregex\b|kubernetes|docker|"
                    r"prompt injection|vulnerabilit|\bcve-\d|exploit|\bcli\b|\bapi\b|self-host|open[- ]source|\bsdk\b|typescript|javascript|"
                    r"python|\bllm\b inference|mastodon v\d|fediverse|activitypub|\brepo\b|pull request|dependency|orm\b|postgres|sqlite|"
                    r"\bios \d+ as an app|transcribe \d|qwen|deepseek|show hn|ask hn|launch hn|technical debt|wayland|\bvim\b|emacs)", re.I)
LOWINFO_RX = re.compile(r"^[\W\d_]*$")  # emoji / punctuation only


def _headline_tokens():
    out = []
    for r in S.PUB_ROWS:
        out.append((r["k"], r["c"], r["pub"], r["t"], r["u"]))
    return out


def mainstream_posts(posts):
    """Keep posts an average person would find interesting: drop dev/programming jargon, fediverse meta and content-free posts;
    boost posts about stories major publishers are covering right now."""
    heads = _headline_tokens()
    kept, dropped = [], {"dev": 0, "lowinfo": 0}
    for p in posts:
        text = p.get("h") or ""
        full = p.get("_full") or text
        words = re.findall(r"[A-Za-z]{2,}", full)
        if len(words) < 12 or LOWINFO_RX.match(text):
            dropped["lowinfo"] += 1
            continue
        if DEV_RX.search(full) or (p["p"] == "mastodon" and re.search(r"\b(mastodon|fedi|instance|boost(ed)? this)\b", text, re.I)):
            dropped["dev"] += 1
            continue
        k = S._pub_words(full)
        best = None
        for hk, hc, pub, ht, hu in heads:
            ov = k & hk
            if len(ov) >= 2 and len(ov & hc) >= 1:
                best = (pub, ht, hu)
                break
        if best:
            p["nw"] = {"s": best[0], "h": best[1], "u": best[2]}
            p["s"] = min(99, p["s"] + 8)
        kept.append(p)
    kept.sort(key=lambda p: -p["s"])
    print(f"viral posts mainstream filter: kept {len(kept)} of {len(posts)} (dropped {dropped}); {sum(1 for p in kept if p.get('nw'))} match a major-publisher headline")
    return kept

def on_this_day():
    et = S.NOW - dt.timedelta(hours=5)
    d = S.getjson(f"https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/selected/{et.month:02d}/{et.day:02d}", tries=2, timeout=25)
    out = []
    for ev in d.get("selected", [])[:25]:
        txt, yr = S.clean(ev.get("text"), 260), ev.get("year")
        pages = ev.get("pages") or []
        if not txt or not yr:
            continue
        pg = pages[0] if pages else {}
        title = (pg.get("titles") or {}).get("normalized") or ""
        url = ((pg.get("content_urls") or {}).get("desktop") or {}).get("page") or ("https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")) if title else "https://en.wikipedia.org/")
        ago = et.year - int(yr)
        out.append({"year": yr, "ago": ago, "text": txt, "title": title, "url": url})
    print(f"on this day: {len(out)} events for {et:%B} {et.day}")
    return {"date": et.strftime("%B %-d"), "iso": et.strftime("%Y-%m-%d"), "events": out}


def otd_hooks(ev, date):
    t = ev["text"].rstrip(".")
    short = t if len(t) <= 150 else t[:147].rsplit(" ", 1)[0] + "…"
    return [f"{ev['ago']} years ago today ({date}, {ev['year']}): {short}.",
            f"On this day in {ev['year']}: {short}. Did you know this happened {ev['ago']} years ago?",
            f"History check 🕰️ {date}, {ev['year']}. {short}. What would this look like if it happened today?"]


# ------------------------------------------------------------------ discovery hubs
AI_RX = re.compile(r"\b(ai|llm|gpt|chatgpt|openai|anthropic|claude|gemini|copilot|agent|model|neural|machine learning|diffusion|transformer)\b", re.I)


def _age(it):
    try:
        return (S.NOW.date() - dt.date.fromisoformat(it.get("date") or "")).days
    except Exception:
        return 0


def _sb(it, i, d=0):
    sb = it.get("sb") or []
    return sb[i] if len(sb) == 5 else d


def _momentum(it):
    mv = it.get("mv") or {}
    return 0.4 * _sb(it, 0) + 0.3 * _sb(it, 2) + 15 * ((it.get("xs") or 1) - 1) + 1.5 * max(0, mv.get("d") or 0) + (8 if mv.get("new") else 0)


def _src(it):
    return it.get("source") or ""


HUBS = [
    ("breaking-trends", "🚨 Breaking Trends", "Fastest-growing stories right now",
     "The freshest stories with the fastest attention growth across every source we track, dated today or yesterday and ranked by attention growth and freshness.",
     lambda it: _age(it) <= 1, lambda it: -(0.6 * _sb(it, 2) + 0.4 * _sb(it, 3))),
    ("about-to-go-viral", "🔮 About to Go Viral", "Early acceleration before the peak",
     "Stories gaining speed before they hit the top of the board: rising velocity, rank climbs since the last 4-hour snapshot and multi-source momentum. A heuristic signal, not a guarantee.",
     None, lambda it: -_momentum(it)),
    ("on-this-day", "📅 On This Day", "Historical events today, with ready-to-post hooks", "", None, None),
    ("scientific-discoveries", "🔬 Scientific Discoveries", "New research and science stories getting attention",
     "Newly published papers already drawing citations (OpenAlex), new AI research (arXiv) and the science, space and health stories trending today.",
     lambda it: it.get("kind") == "paper" or it.get("ind") in ("space-science", "health-longevity"), lambda it: -it["score"]),
    ("trending-apps", "📱 Trending Apps", "What's climbing the U.S. App Store",
     "The App Store's top free and top paid apps right now (official Apple RSS charts), with rank movement from our 4-hourly snapshots.",
     lambda it: _src(it).startswith("App Store"), lambda it: -it["score"]),
    ("trending-podcasts", "🎙️ Trending Podcasts", "Top Apple Podcasts shows and episodes",
     "The most popular Apple Podcasts shows and episodes in the U.S. right now (official Apple RSS charts).",
     lambda it: _src(it).startswith("Apple Podcasts"), lambda it: -it["score"]),
    ("trending-ai-tools", "🤖 Trending AI Tools", "AI launches, models and open-source AI breakouts",
     "AI tools, models and open-source AI projects breaking out on GitHub, Hacker News, the App Store and the news.",
     lambda it: it.get("ind") == "ai-tech" and (AI_RX.search(it.get("title", "") + " " + it.get("topic", "")) or it.get("kind") == "repo"), lambda it: -it["score"]),
    ("trending-startups", "🚀 Trending Startups", "Startups, launches, IPO filings and fast-rising repos",
     "Startup news, Show HN launches, fast-rising GitHub projects and fresh SEC filings (IPOs and major 8-K events).",
     lambda it: it.get("ind") == "business-startups" or it.get("kind") == "repo" or it.get("title", "").startswith("Show HN") or _src(it) == "SEC EDGAR", lambda it: -it["score"]),
    ("viral-business-stories", "💼 Viral Business Stories", "Business, markets, filings and the economy",
     "The business, markets and personal-finance stories spreading fastest, plus major SEC filings and U.S. Treasury debt milestones.",
     lambda it: it.get("ind") in ("business-startups", "investing-markets", "personal-finance-economy") or _src(it) in ("SEC EDGAR", "U.S. Treasury Fiscal Data"), lambda it: -it["score"]),
    ("technology-trends", "💻 Technology Trends", "Tech, security and developer stories trending now",
     "Technology, cybersecurity and developer stories trending on Hacker News, GitHub, Mastodon, Bluesky and Google.",
     lambda it: it.get("ind") in ("ai-tech", "cybersecurity-privacy") or _src(it) in ("Hacker News", "GitHub"), lambda it: -it["score"]),
]
HUB_MIN = 3


def hub_items(key, items):
    for k, _, _, _, flt, srt in HUBS:
        if k != key:
            continue
        if key == "about-to-go-viral":
            top10 = {it["id"] for it in sorted(items, key=lambda x: -x["score"])[:10]}
            pool = [it for it in items if it["id"] not in top10 and (((it.get("mv") or {}).get("d") or 0) > 0 or (it.get("mv") or {}).get("new")
                                                                    or (it.get("xs") or 1) >= 2 or _sb(it, 0) >= 80) and _age(it) <= 2]
            return sorted(pool, key=srt)[:25]
        return sorted([it for it in items if flt(it)], key=srt)[:30]
    return []


# ------------------------------------------------------------------ alert topics + RSS feeds
TOPICS = [("business", "Business & Startups", ("business-startups", "investing-markets")),
          ("ai", "AI & Tech", ("ai-tech", "cybersecurity-privacy")),
          ("apps", "Apps & Podcasts", ()),
          ("science", "Science", ("space-science", "health-longevity", "energy-climate")),
          ("finance", "Finance & Policy", ("personal-finance-economy", "legal-policy", "real-estate-housing", "investing-markets"))]


def topic_of(it, key):
    for k, _, inds in TOPICS:
        if k == key:
            if key == "apps":
                return _src(it).startswith(("App Store", "Apple Podcasts"))
            if key == "science" and it.get("kind") == "paper":
                return True
            return it.get("ind") in inds
    return False


def rss(title, link, desc, items, site_url, why_text, updated):
    esc = lambda s: html.escape(str(s or ""), quote=False)
    pub = updated.strftime("%a, %d %b %Y %H:%M:%S +0000")
    rows = []
    for it in items:
        u = f"{site_url}/story/{it['slug']}/"
        d = (("📈 " + it["stat"] + ". ") if it.get("stat") else "") + why_text(it) + f" Viral Score {it['score']}/100. Source: {it.get('source', '')}."
        rows.append(f"<item><title>{esc(it['title'])}</title><link>{u}</link><guid isPermaLink=\"true\">{u}</guid>"
                    f"<pubDate>{pub}</pubDate><description>{esc(d)}</description><category>{esc(it.get('ind', ''))}</category></item>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>'
            f"<title>{esc(title)}</title><link>{site_url}/</link><description>{esc(desc)}</description><language>en-us</language>"
            f'<lastBuildDate>{pub}</lastBuildDate><ttl>240</ttl><atom:link href="{link}" rel="self" type="application/rss+xml"/>' + "".join(rows) + "</channel></rss>\n")

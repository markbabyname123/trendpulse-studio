"""Phase 2 layers for TrendPulse Studio (all free, keyless, commercial-safe):

* on_this_day(): Wikimedia Feed API "On this day" selected events (Wikipedia text, CC BY-SA 4.0, attributed + linked).
* HUBS: curated discovery hub pages built from the live feed; a hub is indexable only with >= 3 live stories.
* feeds(): RSS 2.0 /feed.xml plus per-topic, per-minimum-score alert feeds under /feeds/.
"""
import datetime as dt, html, json, math, re, urllib.parse
import sources as S
import industries as I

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

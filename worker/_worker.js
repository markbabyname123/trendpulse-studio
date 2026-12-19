// Cloudflare Pages advanced-mode worker. Routed only for "/" and "/api/*" (see _routes.json), so static pages never invoke it.
//  1) Old permalinks looked like /?id=<id>[&i=<industry>]. They 301 to the clean story page /story/<slug>/
//     (and /?i=<industry> to /industry/<industry>/). Everything else is served untouched from the static assets.
//  2) /api/breaking-news: LIVE breaking news. Fetches the national news-service RSS feeds in parallel (short timeout each,
//     one slow feed never blocks), dedupes, sorts newest first, writes copy-ready drafts that link back to viralpostideas.com,
//     and caches the JSON at the Cloudflare edge for 5 minutes (Cache API + Cache-Control), so the Breaking News section
//     refreshes every 5 minutes with no rebuild, no GitHub run and no cost (a few hundred feed fetches/day, far under the free tier).
let idmap = null;
async function loadMap(env, url) {
  if (idmap) return idmap;
  try {
    const r = await env.ASSETS.fetch(new URL("/data/idmap.json", url));
    if (r.ok) idmap = await r.json();
  } catch (e) {}
  return idmap || {};
}

const SITE = "https://viralpostideas.com";
const TTL = 300;               // seconds: edge + browser cache
const FEED_TIMEOUT_MS = 4500;  // per feed
const SLOW_FEED_TIMEOUT_MS = 14000;  // feeds.washingtonpost.com regularly takes 8-10 s to answer, so it always timed out at 4.5 s
const MAX_AGE_H = 12;          // only stories whose newest report is under 12 hours old
const MAX_PER_SERVICE = 5;     // no single service floods the list
const MAX_ITEMS = 50;  // Dec 13 2026: 50 so newly added outlets (e.g. CNN) are not cut off just below the top 40
const BANNED = /al[ -]?jazeera/i;   // Dec 11 2026: Al Jazeera removed at Daniel's request
const FEEDS = [
  ["BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"],
  ["ABC News", "https://abcnews.com/abcnews/usheadlines"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/us"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/us-news"],
  ["Fox News", "https://moxie.foxnews.com/google-publisher/us.xml"],
  // CNN (added Dec 13 2026): CNN's rss.cnn.com RSS endpoints no longer respond, so use CNN's official Google News sitemap
  // (HTTP 200, direct, fresh items with news:title + news:publication_date). Parsed by the <url> branch in parseFeed.
  ["CNN", "https://www.cnn.com/sitemap/news.xml"],
  ["TMZ", "https://www.tmz.com/rss.xml"],  // added Dec 13 2026 (Daniel: add TMZ); official TMZ RSS, HTTP 200, fresh items
  ["NPR", "https://feeds.npr.org/1003/rss.xml"],
  ["The Guardian", "https://www.theguardian.com/us-news/rss"],
  ["The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/US.xml"],
  ["The Washington Post", "https://feeds.washingtonpost.com/rss/national"],
  // Added Dec 13 2026 (Daniel: NBC News, ABC News, CBS News, The Washington Post in Breaking News). These outlets were already
  // listed, but only via desks whose newest items were hours old, so they fell outside the 40 newest. Their fresher official desks:
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/politics"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/news"],
  ["ABC News", "https://abcnews.com/abcnews/internationalheadlines"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/main"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/world"],
  ["The Washington Post", "https://feeds.washingtonpost.com/rss/politics"],
  ["Sky News", "https://feeds.skynews.com/feeds/rss/home.xml"],
  // Added Dec 14 2026 (Daniel's SEO checklist): more official public RSS feeds, live-tested HTTP 200 with fresh items.
  ["Semafor", "https://www.semafor.com/rss.xml"],
  ["DW", "https://rss.dw.com/xml/rss-en-top"],
  ["UPI", "https://rss.upi.com/news/top_news.rss"],
  ["NewsNation", "https://www.newsnationnow.com/feed/"],
  ["France 24", "https://www.france24.com/en/rss"],
  ["The Daily Beast", "https://www.thedailybeast.com/arc/outboundfeeds/rss/articles/"],
  ["PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/headlines"],
  ["The Wall Street Journal", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"],
  ["New York Post", "https://nypost.com/us-news/feed/"],
  ["Washington Examiner", "https://www.washingtonexaminer.com/feed/"],
  ["The Washington Times", "https://www.washingtontimes.com/rss/headlines/news/"],
  ["National Review", "https://www.nationalreview.com/feed/"],
  ["The Daily Wire", "https://www.dailywire.com/feeds/rss.xml"],
  ["The Federalist", "https://thefederalist.com/feed/"],
  ["RealClearPolitics", "https://www.realclearpolitics.com/index.xml"],
  ["Breitbart", "https://feeds.feedburner.com/breitbart"],
  ["Daily Caller", "https://dailycaller.com/feed/"],
  ["Washington Free Beacon", "https://freebeacon.com/feed/"],
  ["The Epoch Times", "https://feed.theepochtimes.com/us/feed"],
  ["Just the News", "https://justthenews.com/rss.xml"],
  ["Townhall", "https://townhall.com/feed"],
  ["The Blaze", "https://www.theblaze.com/feeds/feed.rss"],
  ["The Daily Signal", "https://www.dailysignal.com/feed/"],
  ["RedState", "https://redstate.com/feed"],
  ["The Hill", "https://thehill.com/homenews/feed/"],
  ["Politico", "https://rss.politico.com/politics-news.xml"],
  ["CNBC", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"],
  ["Axios", "https://api.axios.com/feed/"],
  ["MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories"],
  ["Los Angeles Times", "https://www.latimes.com/rss2.0.xml"],
  ["Yahoo News", "https://news.yahoo.com/rss/"],
  ["Forbes", "https://www.forbes.com/business/feed/"],
  ["Time", "https://time.com/feed/"],
  // finance / markets (added Dec 11 2026), direct URLs that do not redirect
  ["Yahoo Finance", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US"],
  ["The Wall Street Journal", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"],
  ["Bloomberg", "https://www.bloomberg.com/feeds/markets/news.rss"],
  ["Financial Times", "https://www.ft.com/markets?format=rss"],
  ["Benzinga", "https://www.benzinga.com/feed"],
  ["Investing.com", "https://www.investing.com/rss/news.rss"],
  ["Seeking Alpha", "https://seekingalpha.com/market_currents.xml"],
  ["CoinDesk", "https://feeds.feedburner.com/CoinDesk"]
];
const SOFT = /(\bthis week on\b|\bsunday morning\b|\bnewsletter\b|^[A-Z][A-Z .'’-]{3,}:|\bopinion\b|\bop-ed\b|\broundup\b|\bnew study\b|\bstudy suggests\b|\bmyths?\b|\bquiz\b|\bpodcast\b|\bcartoon|^(we|why|how|what|the women who|the trump ally)\b.{0,12}\b(can.t|should|must|need|led to)\b|\bwe can.t\b)/i;
const STOP = new Set("a an the of to in on for and or at by with from as is are was were be after over amid says say said new us u.s. vs".split(" "));

const decodeEnt = (s) => s
  .replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n))
  .replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
  .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&nbsp;/g, " ").replace(/&amp;/g, "&");
const clean = (s) => decodeEnt(String(s || "").replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, "$1")).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
const tag = (block, name) => { const m = block.match(new RegExp("<" + name + "(?:\\s[^>]*)?>([\\s\\S]*?)</" + name + ">", "i")); return m ? m[1] : ""; };

function parseFeed(xml, service) {
  const out = [];
  const blocks = xml.match(/<item[\s>][\s\S]*?<\/item>|<entry[\s>][\s\S]*?<\/entry>/gi) || [];
  for (const b of blocks) {
    const title = clean(tag(b, "title"));
    let link = clean(tag(b, "link"));
    if (!link) { const m = b.match(/<link[^>]+href=["']([^"']+)["']/i); link = m ? decodeEnt(m[1]) : ""; }
    const d = clean(tag(b, "pubDate") || tag(b, "dc:date") || tag(b, "published") || tag(b, "updated"));
    const t = Date.parse(d);
    if (!title || !/^https?:\/\//.test(link) || !t) continue;
    if (BANNED.test(title) || /aljazeera/i.test(link)) continue;
    out.push({ title, url: link, source: service, t });
  }
  // Google News sitemaps (<urlset> of <url> entries), e.g. CNN's official news sitemap
  if (!blocks.length && /<urlset[\s>]/i.test(xml)) {
    for (const b of xml.match(/<url[\s>][\s\S]*?<\/url>/gi) || []) {
      const title = clean(tag(b, "news:title"));
      const link = clean(tag(b, "loc"));
      const t = Date.parse(clean(tag(b, "news:publication_date")));
      if (!title || !/^https?:\/\//.test(link) || !t) continue;
      if (/cnn-underscored|\/(videos?|gallery|style|travel)\//i.test(link)) continue;
      if (BANNED.test(title)) continue;
      out.push({ title, url: link, source: service, t });
    }
  }
  return out;
}

async function pullFeed([service, url]) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), /feeds\.washingtonpost\.com/.test(url) ? SLOW_FEED_TIMEOUT_MS : FEED_TIMEOUT_MS);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { "User-Agent": "Mozilla/5.0 (compatible; ViralPostIdeas/1.0; +https://viralpostideas.com)", Accept: "application/rss+xml, application/atom+xml, application/xml, text/xml, */*" }, cf: { cacheTtl: 60, cacheEverything: true } });
    if (!r.ok) return { service, ok: false, items: [] };
    return { service, ok: true, items: parseFeed(await r.text(), service) };
  } catch (e) {
    return { service, ok: false, items: [] };
  } finally { clearTimeout(timer); }
}

const toks = (s) => new Set(s.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").split(/\s+/).filter((w) => w.length > 2 && !STOP.has(w)));
const jac = (a, b) => { let i = 0; for (const x of a) if (b.has(x)) i++; return i / (a.size + b.size - i || 1); };
const hash = (s) => { let h = 5381; for (const c of s) h = ((h * 33) ^ c.charCodeAt(0)) >>> 0; return h.toString(36); };

function drafts(it, link) {
  const t = it.title, src = it.source;
  const also = it.also || [];
  const cov = also.length ? `Also reported by ${also.slice(0, 3).join(", ")}.` : `Reported by ${src}.`;
  const fit = (parts, max) => { const b = parts.slice(); const txt = () => b.join("\n\n"); while (txt().length > max && b.length > 2) b.splice(b.length - 2, 1); return txt(); };
  const x = fit([`🚨 ${t}`, cov, link], 270);
  const linkedin = `🚨 Breaking: ${t}\n\n${cov}\n\nLive breaking news: ${link}`;
  const hooks = [`🚨 Breaking: ${t}`, `Just in from ${src}: ${t}`];
  if (also.length) hooks.push(`${1 + also.length} news services are reporting this: ${t}`);
  return { x, linkedin, hooks: hooks.map((h) => `${h}\n\n${link}`) };
}

const normTitle = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

async function staticSlugs(env, url) {
  const byUrl = {}, byTitle = {};
  let stale = [], updated;
  // 1) every archived story page (compact index written by each build), so live cards link to their permanent /story/ page
  try {
    const r = await env.ASSETS.fetch(new URL("/data/story-index.json", url));
    if (r.ok) {
      const ix = await r.json();
      for (const [u, s] of Object.entries(ix.u || {})) byUrl[u] = s;
      for (const [t, s] of Object.entries(ix.t || {})) byTitle[normTitle(t)] = s;
    }
  } catch (e) {}
  // 2) the current build's stories (also the fallback list if every live feed is down)
  try {
    const r = await env.ASSETS.fetch(new URL("/data/trends.json", url));
    if (r.ok) {
      const d = await r.json();
      updated = d.updated;
      const all = [].concat(d.breaking || [], d.home || [], ...(d.industries || []).map((i) => i.items || []));
      for (const it of all) if (it.slug) { byUrl[it.url] = it.slug; byTitle[normTitle(it.title)] = it.slug; }
      stale = (d.breaking || []).filter((x) => !BANNED.test(x.source || "") && !/aljazeera/i.test(x.url || ""));
    }
  } catch (e) {}
  return { byUrl, byTitle, stale, updated };
}


// Dec 19 2026: live Breaking News stories that do not have an archived /story/ page yet (published since the last 2-hourly
// build) used to link their "Copy post" / "Post on X" drafts to /breaking-news/, so X showed the generic Breaking News card
// and clicks landed on the category page. They now get their own /story/<slug>/ page, rendered on demand by this worker with the
// story headline as og:title, until the next build publishes the permanent static page (same slug rules as build.py slugify).
function slugify(title, maxlen = 70) {
  let t = String(title || "").normalize("NFKD").replace(/[^\x00-\x7F]/g, "").toLowerCase().replace(/&/g, " and ");
  t = t.replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (t.length > maxlen) { const cut = t.slice(0, maxlen); const i = cut.lastIndexOf("-"); t = (i > 0 ? cut.slice(0, i) : "") || cut; }
  return t || "story";
}
const liveKey = (slug) => new Request(`${SITE}/__live-story/${encodeURIComponent(slug)}`, { method: "GET" });
const LIVE_KEEP_S = 3 * 86400;   // remember live stories for 3 days so shared links keep working after they leave the 12h live feed
async function rememberLive(items) {
  const cache = caches.default;
  await Promise.all(items.filter((x) => x.live_only).map(async (x) => {
    try {
      const k = liveKey(x.slug);
      if (await cache.match(k)) return;
      await cache.put(k, new Response(JSON.stringify({ slug: x.slug, title: x.title, source: x.source, also: x.also, url: x.url, published: x.published }),
        { headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${LIVE_KEEP_S}` } }));
    } catch (e) {}
  }));
}
const escH = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function publisherImage(articleUrl) {
  // the publisher's own preview image, so the X card shows the story picture instead of the generic site card
  try {
    const ctl = new AbortController();
    const timer = setTimeout(() => ctl.abort(), 3500);
    const r = await fetch(articleUrl, { signal: ctl.signal, headers: { "User-Agent": "Mozilla/5.0 (compatible; ViralPostIdeas/1.0; +https://viralpostideas.com)", Accept: "text/html" }, cf: { cacheTtl: 86400, cacheEverything: true } });
    clearTimeout(timer);
    if (!r.ok) return "";
    const html = (await r.text()).slice(0, 300000);
    for (const re of [/<meta[^>]+(?:property|name)=["']og:image(?::url)?["'][^>]*content=["']([^"']+)["']/i, /<meta[^>]+content=["']([^"']+)["'][^>]*(?:property|name)=["']og:image(?::url)?["']/i, /<meta[^>]+name=["']twitter:image(?::src)?["'][^>]*content=["']([^"']+)["']/i]) {
      const m = html.match(re);
      if (m) { const u = decodeEnt(m[1]).trim(); if (/^https:\/\//.test(u)) return u; }
    }
  } catch (e) {}
  return "";
}

function liveStoryHtml(st, img) {
  const url = `${SITE}/story/${st.slug}/`;
  const t = escH(st.title), src = escH(st.source || "a major news service");
  const also = (st.also || []).slice(0, 3);
  const cov = also.length ? `Also reported by ${escH(also.join(", "))}.` : `Reported by ${src}.`;
  const desc = `${cov.replace(/&/g, "&")} Breaking news on Viral Post Ideas, with ready-to-post drafts.`;
  const ogImg = img || `${SITE}/og-default.png`;
  const when = st.published ? new Date(st.published) : null;
  const whenTxt = when && !isNaN(when) ? when.toUTCString().replace(/:\d\d GMT/, " UTC") : "";
  const art = escH(st.url);
  const post = `\u{1F6A8} ${st.title}\n\n${also.length ? "Also reported by " + also.join(", ") + "." : "Reported by " + (st.source || "") + "."}\n\n${url}`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${t}</title>
<meta name="description" content="${escH(st.title)}: ${desc}">
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="${url}">
<meta property="og:title" content="${t}">
<meta property="og:description" content="${desc}">
<meta property="og:type" content="article">
<meta property="og:url" content="${url}">
<meta property="og:site_name" content="Viral Post Ideas">
<meta name="twitter:title" content="${t}">
<meta name="twitter:description" content="${desc}">
<meta property="og:image" content="${escH(ogImg)}"><meta property="og:image:alt" content="${t}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="${escH(ogImg)}"><meta name="twitter:image:alt" content="${t}">
<link rel="alternate" type="application/rss+xml" title="Viral Post Ideas: most viral stories" href="/feed.xml">
<link rel="stylesheet" href="/styles.css">
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><rect width='32' height='32' rx='8' fill='%230f172a'/><path d='M4 18h6l3-8 5 14 3-6h7' stroke='%2322d3ee' stroke-width='3' fill='none' stroke-linecap='round' stroke-linejoin='round'/></svg>">
<script async src="https://www.googletagmanager.com/gtag/js?id=G-TM5RLLT8RM"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-TM5RLLT8RM');</script></head>
<body>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="/"><span class="pulse"></span>Viral <b>Post Ideas</b></a>
    <nav><a class="nav-brk" href="/breaking-news/"><i class="live-dot"></i>Breaking News</a><a href="/biggest-movers/">📈 Biggest Movers</a><a href="/methodology/">Methodology</a><a href="/sources/">Sources</a></nav>
  </div>
</header>
<section class="hero wrap">
  <p class="muted"><a href="/">Viral Post Ideas</a> › <a href="/breaking-news/">🔴 Breaking News</a></p>
  <h1>${t}</h1>
  <div class="why"><b>About this story:</b> <b>${t}</b> was reported by ${src}${whenTxt ? " (" + escH(whenTxt) + ")" : ""}.${also.length ? " Also reported by " + escH(also.join(", ")) + "." : ""} <a href="${art}" rel="noopener nofollow" target="_blank">Read the original at ${src} ↗</a></div>
  <div class="stats"><span class="bdg brk">🚨 Breaking</span><span>Source: <a href="${art}" rel="noopener nofollow" target="_blank">${src}</a></span>${whenTxt ? "<span>" + escH(whenTxt) + "</span>" : ""}</div>
  <p><a class="btn" href="${art}" rel="noopener nofollow" target="_blank">Read the full story at ${src} ↗</a></p>
  <h2>Ready-to-post draft for X</h2>
  <pre class="draft">${escH(post)}</pre>
  <p><a href="https://x.com/intent/post?text=${encodeURIComponent(post)}" target="_blank" rel="noopener noreferrer">Post on X</a> · <a href="/breaking-news/">More breaking news →</a> · <a href="/">Today's trending stories →</a></p>
</section>
<footer class="foot"><div class="wrap"><p><b>Viral Post Ideas</b> · <a href="/breaking-news/">Breaking News</a> · <a href="/archive/">Story archive</a> · <a href="/sources/">Sources</a></p></div></footer>
</body>
</html>
`;
}

async function liveStoryPage(request, env, ctx, slug) {
  const asset = await env.ASSETS.fetch(request);
  if (asset.status !== 404) return asset;          // permanent static story page (or redirect) wins
  if (request.method !== "GET" && request.method !== "HEAD") return asset;
  let st = null;
  try { const hit = await caches.default.match(liveKey(slug)); if (hit) st = await hit.json(); } catch (e) {}
  if (!st) {
    try {
      const data = await buildBreaking(env, new URL(request.url));
      const found = (data.items || []).find((x) => x.slug === slug);
      if (found && found.live_only) { st = found; ctx.waitUntil(rememberLive(data.items)); }
    } catch (e) {}
  }
  if (!st) return asset;
  const img = await publisherImage(st.url);
  const html = liveStoryHtml(st, img);
  return new Response(request.method === "HEAD" ? null : html, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "public, max-age=300", "X-Live-Story": "1" } });
}

async function buildBreaking(env, url) {
  const results = await Promise.all(FEEDS.map(pullFeed));
  const ok = results.filter((r) => r.ok).length;
  const now = Date.now();
  const { byUrl, byTitle, stale, updated } = await staticSlugs(env, url);
  let all = [].concat(...results.map((r) => r.items)).filter((i) => i.t <= now + 5 * 60000 && now - i.t <= MAX_AGE_H * 3600000 && !SOFT.test(i.title));
  all.sort((a, b) => b.t - a.t);
  // dedupe: same URL, or near-identical headline (also merges the same story reported by several services)
  const seenUrl = new Set(), clusters = [];
  for (const it of all) {
    const key = it.url.replace(/[?#].*$/, "");
    if (seenUrl.has(key)) continue;
    seenUrl.add(key);
    const tk = toks(it.title);
    const hit = clusters.find((c) => jac(c.tk, tk) >= 0.6 || (c.tk.size >= 4 && tk.size >= 4 && jac(c.tk, tk) >= 0.5 && c.it.source !== it.source && Math.abs(c.it.t - it.t) < 6 * 3600000));
    if (hit) { if (hit.it.source !== it.source && !hit.it.also.includes(it.source)) hit.it.also.push(it.source); continue; }
    it.also = [];
    clusters.push({ it, tk });
  }
  const per = {}, items = [];
  for (const { it } of clusters) {
    if ((per[it.source] || 0) >= MAX_PER_SERVICE) continue;
    per[it.source] = (per[it.source] || 0) + 1;
    items.push(it);
    if (items.length >= MAX_ITEMS) break;
  }
  const takenSlugs = new Set([].concat(Object.values(byUrl), Object.values(byTitle)));
  const out = items.map((it) => {
    const id = hash(it.url);
    let slug = byUrl[it.url] || byUrl[it.url.split("#")[0]] || byTitle[normTitle(it.title)];
    let liveOnly = false;
    if (!slug) {   // not archived yet: give it its own /story/ page (served live by liveStoryPage) instead of the /breaking-news/ category page
      liveOnly = true;
      const base = slugify(it.title);
      slug = takenSlugs.has(base) ? `${base}-${id.slice(0, 4)}` : base;
      if (takenSlugs.has(slug)) slug = `${base}-${id}`;
      takenSlugs.add(slug);
    }
    const link = `${SITE}/story/${slug}/`;
    return { id, title: it.title, source: it.source, also: it.also, url: it.url, published: new Date(it.t).toISOString(), age_min: Math.max(0, Math.round((now - it.t) / 60000)), slug, link, drafts: drafts(it, link), ...(liveOnly ? { live_only: true } : {}) };
  });
  // If the live pull came back empty (all feeds down), fall back to the last static build so the section is never blank.
  if (!out.length && stale.length) {
    return { generated: new Date(now).toISOString(), live: false, feeds_ok: ok, feeds_total: FEEDS.length, refresh_seconds: TTL, site: SITE, note: "Live feeds unavailable; showing the last site build (" + (updated || "") + ").",
      items: stale.slice(0, MAX_ITEMS).map((s) => { const link = `${SITE}/story/${s.slug}/`; const it = { title: s.title, source: (s.source || "").split(" · ")[0], also: [] };
        return { id: s.id, title: s.title, source: it.source, also: [], url: s.url, published: null, age_min: null, slug: s.slug, link, drafts: drafts(it, link) }; }) };
  }
  return { generated: new Date(now).toISOString(), live: true, feeds_ok: ok, feeds_total: FEEDS.length, refresh_seconds: TTL, site: SITE, count: out.length, items: out };
}

async function breakingApi(request, env, ctx) {
  const url = new URL(request.url);
  const cacheKey = new Request(url.origin + "/api/breaking-news", { method: "GET" });
  const cache = caches.default;
  const hit = await cache.match(cacheKey);
  const heads = { "Content-Type": "application/json; charset=utf-8", "Cache-Control": `public, max-age=${TTL}, s-maxage=${TTL}, stale-while-revalidate=60`, "Access-Control-Allow-Origin": "*", "X-Robots-Tag": "noindex" };
  if (hit) { const r = new Response(hit.body, hit); r.headers.set("X-Breaking-Cache", "HIT"); return r; }
  const data = await buildBreaking(env, url);
  const body = JSON.stringify(data);
  const resp = new Response(request.method === "HEAD" ? null : body, { headers: { ...heads, "X-Breaking-Cache": "MISS" } });
  // only cache a genuine live pull (a fallback answer is retried on the next request)
  if (data.live && data.items.length) ctx.waitUntil(Promise.all([cache.put(cacheKey, new Response(body, { headers: heads })), rememberLive(data.items)]));
  else resp.headers.set("Cache-Control", "public, max-age=30, s-maxage=30");
  return resp;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/breaking-news" && (request.method === "GET" || request.method === "HEAD")) return breakingApi(request, env, ctx);
    const sm = url.pathname.match(/^\/story\/([a-z0-9-]+)\/?$/);
    if (sm && (request.method === "GET" || request.method === "HEAD")) return liveStoryPage(request, env, ctx, sm[1]);
    if (url.pathname === "/" && (request.method === "GET" || request.method === "HEAD")) {
      const id = url.searchParams.get("id");
      const ind = url.searchParams.get("i");
      if (id) {
        const slug = (await loadMap(env, url))[id];
        if (slug) return Response.redirect(`${url.origin}/story/${slug}/`, 301);
        return Response.redirect(`${url.origin}/`, 301);
      }
      if (ind && /^[a-z0-9-]+$/.test(ind)) {
        const r = await env.ASSETS.fetch(new URL(`/industry/${ind}/`, url));
        if (r.ok) return Response.redirect(`${url.origin}/industry/${ind}/`, 301);
      }
    }
    return env.ASSETS.fetch(request);
  },
};

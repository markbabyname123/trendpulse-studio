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
const MAX_AGE_H = 12;          // only stories whose newest report is under 12 hours old
const MAX_PER_SERVICE = 5;     // no single service floods the list
const MAX_ITEMS = 40;
const FEEDS = [
  ["BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"],
  ["BBC News", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml"],
  ["ABC News", "https://abcnews.go.com/abcnews/usheadlines"],
  ["ABC News", "https://abcnews.go.com/abcnews/internationalheadlines"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/us"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/world"],
  ["CBS News", "https://www.cbsnews.com/latest/rss/politics"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/us-news"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/world"],
  ["NBC News", "https://feeds.nbcnews.com/nbcnews/public/politics"],
  ["Fox News", "https://moxie.foxnews.com/google-publisher/us.xml"],
  ["Fox News", "https://moxie.foxnews.com/google-publisher/world.xml"],
  ["NPR", "https://feeds.npr.org/1003/rss.xml"],
  ["NPR", "https://feeds.npr.org/1004/rss.xml"],
  ["The Guardian", "https://www.theguardian.com/us-news/rss"],
  ["The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/US.xml"],
  ["The New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"],
  ["The Washington Post", "https://feeds.washingtonpost.com/rss/national"],
  ["Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"],
  ["Sky News", "https://feeds.skynews.com/feeds/rss/home.xml"],
  ["Sky News", "https://feeds.skynews.com/feeds/rss/us.xml"],
  ["PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/headlines"],
  ["The Wall Street Journal", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"]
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
    out.push({ title, url: link, source: service, t });
  }
  return out;
}

async function pullFeed([service, url]) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), FEED_TIMEOUT_MS);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { "User-Agent": "Mozilla/5.0 (compatible; TrendPulseStudio/1.0; +https://viralpostideas.com)", Accept: "application/rss+xml, application/atom+xml, application/xml, text/xml, */*" }, cf: { cacheTtl: 60, cacheEverything: true } });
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

async function staticSlugs(env, url) {
  const byUrl = {}, byTitle = {};
  try {
    const r = await env.ASSETS.fetch(new URL("/data/trends.json", url));
    if (!r.ok) return { byUrl, byTitle, stale: [] };
    const d = await r.json();
    const all = [].concat(d.breaking || [], d.home || [], ...(d.industries || []).map((i) => i.items || []));
    for (const it of all) if (it.slug) { byUrl[it.url] = it.slug; byTitle[it.title.toLowerCase().trim()] = it.slug; }
    return { byUrl, byTitle, stale: d.breaking || [], updated: d.updated };
  } catch (e) { return { byUrl, byTitle, stale: [] }; }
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
  const out = items.map((it) => {
    const slug = byUrl[it.url] || byTitle[it.title.toLowerCase().trim()];
    const link = slug ? `${SITE}/story/${slug}/` : `${SITE}/breaking-news/`;
    return { id: hash(it.url), title: it.title, source: it.source, also: it.also, url: it.url, published: new Date(it.t).toISOString(), age_min: Math.max(0, Math.round((now - it.t) / 60000)), slug: slug || null, link, drafts: drafts(it, link) };
  });
  // If the live pull came back empty (all feeds down), fall back to the last static build so the section is never blank.
  if (!out.length && stale.length) {
    return { generated: new Date(now).toISOString(), live: false, feeds_ok: ok, feeds_total: FEEDS.length, refresh_seconds: TTL, site: SITE, note: "Live feeds unavailable; showing the last site build (" + (updated || "") + ").",
      items: stale.slice(0, MAX_ITEMS).map((s) => { const link = `${SITE}/story/${s.slug}/`; const it = { title: s.title, source: (s.source || "").split(" · ")[0], also: [] };
        return { id: s.id, title: s.title, source: it.source, also: [], url: s.url, published: updated || null, age_min: null, slug: s.slug, link, drafts: drafts(it, link) }; }) };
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
  if (data.live && data.items.length) ctx.waitUntil(cache.put(cacheKey, new Response(body, { headers: heads })));
  else resp.headers.set("Cache-Control", "public, max-age=30, s-maxage=30");
  return resp;
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api/breaking-news" && (request.method === "GET" || request.method === "HEAD")) return breakingApi(request, env, ctx);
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

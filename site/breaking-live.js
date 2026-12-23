// Live Breaking News: hydrates #brkLive from /api/breaking-news (edge-cached 5 minutes at Cloudflare, so $0 and no rebuild).
// The server-rendered list from the last build is the instant first paint and the fallback; it is only replaced when live items arrive.
(function () {
  const root = document.getElementById("brkLive");
  if (!root) return;
  const list = document.getElementById("brkList"), upd = document.getElementById("brkUpd"), btn = document.getElementById("brkRefresh");
  const limit = +root.dataset.limit || 0;
  const SITE = "https://viralpostideas.com";
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let generated = Date.parse(root.dataset.ts) || Date.now(), lastFetch = 0, busy = false;
  const ago = (ms) => { const m = Math.max(0, Math.round(ms / 60000)); return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.floor(m / 60) + "h " + (m % 60) + "m ago" : Math.floor(m / 1440) + "d ago"; };
  function tick() {
    if (upd) upd.textContent = "Updated " + ago(Date.now() - generated);
    list.querySelectorAll("time[data-ts]").forEach((t) => { const ms = Date.parse(t.dataset.ts); if (ms) t.textContent = "published " + ago(Date.now() - ms); });
  }
  // Dec 22 2026 (Daniel: add Facebook as an option): Facebook post = headline, reported-by line, story link.
  // Dec 22 2026 (Daniel: Facebook should go to Facebook): open Facebook share dialog for the story viralpostideas.com URL.
  const fbShare = (it) => "https://www.facebook.com/sharer/sharer.php?u=" + encodeURIComponent(it.link || (it.slug ? SITE + "/story/" + it.slug + "/" : it.url) || SITE + "/breaking-news/");

  const xUrl = (t) => "https://x.com/intent/post?text=" + encodeURIComponent(t);
  const isReuters = (it) => it.source === "Reuters" || (Array.isArray(it.also) && it.also.includes("Reuters"));
  function render(items) {
    let shown = (limit ? items.filter((it) => it && it.title && (it.slug || it.url)).slice(0, limit) : items.filter((it) => it && it.title && (it.slug || it.url)));
    // Dec 22 2026 (Daniel: Reuters in the Breaking News section): the homepage shows only the newest 6 live stories, so Reuters
    // (a focus publication) was usually below the fold. When the homepage list has no Reuters story, show the newest Reuters
    // story from the live list in the last homepage slot. The full /breaking-news/ list is unchanged.
    if (limit && shown.length === limit && !shown.some(isReuters)) {
      const reu = items.find((it) => it && it.title && (it.slug || it.url) && isReuters(it));
      if (reu) shown = shown.slice(0, limit - 1).concat([reu]);
    }
    if (!shown.length) return;
    list.innerHTML = shown.map((it) => {
      const d = it.drafts || {}, post = d.x || ("🚨 " + it.title + "\n\n" + (it.link || SITE + "/breaking-news/"));
      const also = it.also && it.also.length ? ` <span class="also">· also ${esc(it.also.slice(0, 3).join(", "))}</span>` : "";
      const href = it.slug ? "/story/" + it.slug + "/" : it.url;
      const ext = it.slug ? "" : ' target="_blank" rel="noopener nofollow"';
      return `<li class="brk-item"><div class="brk-main"><a class="brk-t" href="${esc(href)}"${ext}>${esc(it.title)}</a>` +
        `<span class="brk-m"><b>${esc(it.source)}</b> · ${it.published ? `<time data-ts="${esc(it.published)}"></time>` : "publication time not given"}${also}${it.slug ? "" : ` · <a href="${esc(it.url)}" target="_blank" rel="noopener nofollow">read at ${esc(it.source)}</a>`}</span></div>` +
        `<div class="brk-act"><a class="brk-x" href="${esc(xUrl(post))}" target="_blank" rel="noopener noreferrer">Post on X</a>` +
        `<a class="brk-copy brk-fb" href="${esc(fbShare(it))}" target="_blank" rel="noopener noreferrer">Facebook</a>` +
        (d.linkedin ? `<a class="brk-copy brk-li" href="https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(it.link || (it.slug ? SITE + "/story/" + it.slug + "/" : it.url) || SITE + "/breaking-news/")}" target="_blank" rel="noopener noreferrer">LinkedIn</a>` : "") +
        `<button type="button" class="brk-copy" data-copy="${esc(post)}">Copy post</button></div></li>`;
    }).join("");
    tick();
  }
  async function load(manual) {
    if (busy) return;
    busy = true; if (btn) btn.classList.add("busy");
    try {
      const r = await fetch("/api/breaking-news" + (manual ? "?r=" + Date.now() : ""), { headers: { Accept: "application/json" } });
      if (!r.ok) throw new Error(r.status);
      const j = await r.json();
      if (j && j.items && j.items.length >= 3) { render(j.items); generated = Date.parse(j.generated) || Date.now(); lastFetch = Date.now(); }
    } catch (e) { /* keep the build's list */ }
    busy = false; if (btn) btn.classList.remove("busy");
    tick();
  }
  document.addEventListener("click", async (ev) => {
    const b = ev.target.closest(".brk-copy");
    if (!b || !root.contains(b)) return;
    const txt = b.dataset.copy; const old = b.textContent;
    try { await navigator.clipboard.writeText(txt); } catch (x) { const ta = document.createElement("textarea"); ta.value = txt; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    b.textContent = "Copied ✓"; setTimeout(() => (b.textContent = old), 1400);
  });
  if (btn) btn.addEventListener("click", () => load(true));
  tick(); setInterval(tick, 30000);
  load(false);
  setInterval(() => { if (!document.hidden) load(false); }, 300000);   // auto-refresh every 5 minutes while open
  document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - lastFetch > 300000) load(false); });
})();

(function () {
  let DATA = JSON.parse(document.getElementById("trend-data").textContent);
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const params = new URLSearchParams(location.search);
  const sidEl = document.getElementById("story-id");
  const STORY_ID = sidEl ? JSON.parse(sidEl.textContent) : null;   // set on /story/<slug>/ pages
  let byKey, pool, ALL, TOP, BRK;
  window.IND_LABELS = {};
  const storyUrl = (it) => "/story/" + it.slug + "/";
  // Every copied or shared post links back to our own page (SEO), never to the third-party publisher.
  const SITE = "https://viralpostideas.com";
  const ourLink = (st) => SITE + (st && st.slug ? storyUrl(st) : "/");

  function setData(d) {
    DATA = d; byKey = {}; pool = {}; window.IND_LABELS = {};
    DATA.industries.forEach((i) => { window.IND_LABELS[i.key] = i.label; byKey[i.key] = i; });
    // One deduped pool for "Most Viral Right Now"
    DATA.industries.forEach((i) => i.items.forEach((it) => { if (!pool[it.id]) pool[it.id] = it; }));
    ALL = Object.values(pool).sort((a, b) => b.score - a.score);
    // Homepage: server-curated mainstream news order (major-publisher headlines, multi-publisher stories first). Falls back to score order.
    const HOME = Array.isArray(DATA.home) && DATA.home.length ? DATA.home : ALL.slice(0, 40);
    HOME.forEach((it) => { if (!pool[it.id]) pool[it.id] = it; });
    BRK = { key: "breaking", label: "Breaking News", emoji: "🚨", blurb: "Fresh hard news from major news services (BBC, ABC, CBS, NBC, CNN, TMZ, Fox, NPR, The Guardian, The New York Times and more), newest first. Stories wear the Breaking badge while the latest report is under 8 hours old.", items: Array.isArray(DATA.breaking) ? DATA.breaking : [] };
    BRK.items.forEach((it) => { if (!pool[it.id]) pool[it.id] = it; });
    TOP = { key: "top", label: "Most Viral Right Now", emoji: "🔥", blurb: "Breaking news from major publishers (NPR, BBC, CBS, CNBC, TechCrunch, The Verge, ESPN, Variety and more). Stories covered by several publishers or also trending on Google, Wikipedia or social rank first.", items: HOME };
  }
  setData(DATA);
  const pageStory = STORY_ID ? pool[STORY_ID] : null;  // an older story may not be in the live feeds any more; keep it selectable
  const keepStory = (d) => { if (pageStory && !pool[pageStory.id]) pool[pageStory.id] = pageStory; };
  keepStory();

  // Old links: /?id=<id> goes to its clean story URL (the server 301s first; this is the fallback).
  const oldId = params.get("id");
  if (!STORY_ID && oldId && pool[oldId] && pool[oldId].slug) { location.replace(storyUrl(pool[oldId])); return; }

  let tab = pageStory && byKey[pageStory.ind] ? pageStory.ind : byKey[params.get("i")] ? params.get("i") : "top";
  let story = null, variant = 0, channel = "x", q = "", sort = "viral";
  const store = { get: () => { try { return JSON.parse(localStorage.getItem("tp_saved") || "[]"); } catch (e) { return []; } },
                  set: (v) => localStorage.setItem("tp_saved", JSON.stringify(v.slice(0, 60))) };
  const badge = (s) => s >= 85 ? "fire" : s >= 70 ? "hot" : "warm";
  const cur = () => tab === "top" ? TOP : tab === "breaking" ? BRK : byKey[tab];

  function pills() {
    const all = [TOP].concat(BRK.items.length ? [BRK] : [], DATA.industries);
    $("tabs").innerHTML = all.map((i) => `<button role="tab" type="button" data-k="${i.key}" class="${i.key === tab ? "on" : ""}">${i.emoji} ${esc(i.label)}${i.key === "top" ? "" : ` <small>${i.items.length}</small>`}</button>`).join("");
    $("tabs").querySelectorAll("button").forEach((b) => b.onclick = () => { tab = b.dataset.k; q = ""; $("q").value = ""; pills(); list(); const f = visible()[0]; if (f) pick(f.id, true); });
  }
  function visible() {
    let items;
    if (q) {
      const words = q.toLowerCase().split(/\s+/).filter(Boolean);
      items = ALL.filter((it) => { const hay = (it.title + " " + it.topic + " " + it.note + " " + ((it.news || []).map((n) => n.h).join(" ")) + " " + it.source + " " + (window.IND_LABELS[it.ind] || "")).toLowerCase(); return words.every((w) => hay.includes(w)); });
    } else items = cur().items.slice();
    if (sort === "new") items.sort((a, b) => (b.date || "").localeCompare(a.date || "") || b.score - a.score);
    else if (tab === "breaking" && !q) { /* keep server order: newest first */ }
    else if (q || tab !== "top" || !(Array.isArray(DATA.home) && DATA.home.length)) items.sort((a, b) => b.score - a.score);
    return items;
  }
  function whyBlock(it) {
    if (it.news && it.news.length) return `<span class="why"><b>${it.pv ? "Why it's trending" : it.news[0].fb ? "Latest news" : "Why it's trending"}:</b> ${it.pv ? `<span class="pvn">${esc(it.pv)}</span> ` : ""}${it.news.map((n) => `<a href="${esc(n.u)}" target="_blank" rel="noopener nofollow">${esc(n.h)}</a> <i>${esc(n.s)}</i>`).join("<br>")}</span>`;
    return `<span class="m">${esc(it.note)}</span>`;
  }
  const WLAB = ["Velocity", "Cross-source", "Attention growth", "Freshness", "Outlier"], WPCT = [30, 25, 20, 15, 10];
  const math = (it) => it.sb && it.sb.length === 5 ? it.sb.map((v, i) => `${WLAB[i]} ${v}×${WPCT[i]}%`).join(" + ") + ` = ${it.score}` : "Viral Potential Score";
  window.TP_MATH = math;
  function miniSpark(v) {
    if (!v || !v.length) return "";
    const mx = Math.max.apply(null, v) || 1, w = 96, h = 22;
    const pts = v.map((x, i) => `${(i * (w - 2) / (v.length - 1) + 1).toFixed(1)},${(h - 2 - (x / mx) * (h - 5)).toFixed(1)}`).join(" ");
    return `<svg class="spark-mini" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-label="30-day Wikipedia attention"><polyline points="${pts}" fill="none" stroke="#22d3ee" stroke-width="1.6"/></svg>`;
  }
  function extraChips(it) {
    let x = "";
    const mv = it.mv || {};
    if (it.brk) x += `<span class="bdg brk" title="Reported by a major news service in the last few hours">🚨 Breaking</span>`;
    if (mv.txt) x += `<span class="bdg mv ${(mv.d || 0) > 0 || mv.new ? "up" : (mv.d || 0) < 0 ? "dn" : ""}" title="${esc(mv.long || "")}">${esc(mv.txt)}</span>`;
    if ((it.xs || 1) >= 2) x += `<span class="bdg xs" title="${esc((it.xsrc || []).join(", "))}">✓ Confirmed across ${it.xs} sources</span>`;
    if (it.sp) x += `<span class="chip" title="30-day Wikipedia pageviews${it.sps && it.sps.surge7 != null ? ", 7-day change " + it.sps.surge7 + "%" : ""}">${miniSpark(it.sp)}${it.sps && it.sps.surge7 != null ? ` ${it.sps.s7 || it.sps.surge7 + "%"} 7d` : ""}</span>`;
    return x;
  }
  function list() {
    const c = cur(), items = visible();
    $("blurb").innerHTML = q ? `${items.length} result${items.length === 1 ? "" : "s"} for “${esc(q)}” across all industries.` : `<b>${c.emoji} ${esc(c.label)}</b> · ${esc(c.blurb)}`;
    $("trendList").innerHTML = items.length ? items.map((it, n) => `<li data-id="${it.id}" class="${story && story.id === it.id ? "on" : ""}">
        <div class="row"><span class="vs ${badge(it.score)}" title="${esc(math(it))}">${it.score}</span>
        <div class="body"><button type="button" class="t">${esc(it.title)}</button>
        <div class="chips"><span class="chip metric">${esc(it.metric)}</span><span class="chip">${(byKey[it.ind] || {}).emoji || ""} ${esc(window.IND_LABELS[it.ind] || "")}</span>${it.date ? `<span class="chip">${esc(it.date)}</span>` : ""}${extraChips(it)}</div>
        ${whyBlock(it)}
        <span class="m">Source: <a href="${esc(it.url)}" target="_blank" rel="noopener nofollow">${esc(it.source)}</a></span></div>
        <button type="button" class="go">Write posts</button></div></li>`).join("") : `<li class="empty">No stories match. Try a different word.</li>`;
    $("trendList").querySelectorAll("li[data-id]").forEach((li) => {
      const go = () => { pick(li.dataset.id, true); if (innerWidth < 900) $("studio").scrollIntoView({ behavior: "smooth" }); };
      li.querySelector(".t").onclick = go; li.querySelector(".go").onclick = go;
    });
  }
  function pick(id, userPick) {
    story = pool[id] || null; variant = 0;
    $("trendList").querySelectorAll("li[data-id]").forEach((li) => li.classList.toggle("on", li.dataset.id === id));
    if (story) {
      if (userPick && story.slug) history.replaceState(null, "", storyUrl(story));  // clean permalink, no query string
    }
    drafts();
  }
  function xLength(t) { return t.replace(/https?:\/\/\S+/g, "x".repeat(23)).length; }
  function hook(t) {
    let s = 40; const first = (t.split("\n")[0] || "").trim();
    if (first.length >= 15 && first.length <= 90) s += 15;
    if (/\d/.test(first)) s += 10;
    if (/\?/.test(t)) s += 10;
    if ((t.match(/\n/g) || []).length >= 3) s += 8;
    if (/\b(you|your)\b/i.test(t)) s += 7;
    if (/(everyone|nobody|unpopular|hot take|real story|missing|heads up|be honest)/i.test(first)) s += 8;
    if (xLength(t) > 280) s -= 12;
    return Math.max(0, Math.min(100, s));
  }
  // LinkedIn: open the feed composer with the full draft text prefilled (share-offsite only accepted a bare URL).
  // The viralpostideas.com/story/<slug>/ link inside the text gives LinkedIn the story's OG headline + preview card.
  // Mobile (iOS Chrome/Safari, Android): the feed composer URL often fails to open, so use LinkedIn's official share-offsite URL (the draft is copied to the clipboard on tap).
  const LI_MOBILE = /Mobi|Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
  const LI_URL = (u, t) => LI_MOBILE ? "https://www.linkedin.com/sharing/share-offsite/?url=" + encodeURIComponent(u) : "https://www.linkedin.com/feed/?shareActive=true&text=" + encodeURIComponent(t || u);
  // Facebook: sharer.php takes the link in u (quote is passed along but Facebook may ignore it, hence the clipboard copy on click).
  const FB_URL = (u, t) => "https://www.facebook.com/sharer/sharer.php?u=" + encodeURIComponent(u) + "&quote=" + encodeURIComponent(t);
  // Not async and no await/selection changes: on iOS Chrome/Safari a blocking clipboard await or range selection can stop the <a target="_blank"> from opening.
  const withCopy = (a, msg) => { if (!a) return; a.addEventListener("click", () => {
    const box = a.closest(".draft, .saved"); const ta = box && box.querySelector("textarea, pre");
    const txt = ta ? (ta.value !== undefined ? ta.value : ta.textContent) : "";
    if (navigator.clipboard && navigator.clipboard.writeText) { try { navigator.clipboard.writeText(txt).catch(() => {}); } catch (x) {} }
    else { try { const h = document.createElement("textarea"); h.value = txt; h.setAttribute("readonly", ""); h.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0"; document.body.appendChild(h); h.select(); document.execCommand("copy"); h.remove(); } catch (y) {} }
    const old = a.dataset.label || (a.dataset.label = a.textContent); a.textContent = msg;
    clearTimeout(a._t); a._t = setTimeout(() => a.textContent = old, 3500);
  }); };
  // Every draft type gets working share links. Platforms that accept prefilled text (X, email) get it in the URL;
  // LinkedIn, Facebook, TikTok and YouTube can't take text, so clicking them copies the draft first.
  const enc = encodeURIComponent;
  const PL = {
    x: ["Share on X", "xx", (u, t) => "https://x.com/intent/post?text=" + enc(t)],
    linkedin: ["Share on LinkedIn", "li", (u, t) => LI_URL(u, t)],
    facebook: ["Share on Facebook", "fb", (u, t) => FB_URL(u, t)],
    tiktok: ["TikTok upload", "tt", () => "https://www.tiktok.com/upload"],
    youtube: ["YouTube upload", "yt", () => "https://www.youtube.com/upload"],
    email: ["Open in email", "em", (u, t) => "mailto:?subject=" + enc((t.split("\n")[0] || "").slice(0, 120)) + "&body=" + enc(t + (u && !t.includes(u) ? "\n\n" + u : ""))],
  };
  // 1-2 relevant share links per format
  const CH_PL = { x: ["x"], contrarian: ["x"], poll: ["x"], hooks: ["x"],
    threads: ["x"], linkedin: ["linkedin"], facebook: ["facebook"], newsletter: ["email", "linkedin"],
    xthread: ["x"], shorts: ["tiktok", "youtube"], subjects: ["email"] };
  const COPY_FIRST = { li: "Draft copied! Paste it in the LinkedIn box", fb: "Copied! Paste it in the Facebook post", tt: "Script copied! Opening TikTok…", yt: "Script copied! Opening YouTube…" };
  const textFor = (ch, t) => ch === "xthread" ? t.split(/\n\n---\n\n/)[0].replace(/(https:\/\/viralpostideas\.com\/\S*)\s*$/, "").trimEnd() + (/(https:\/\/viralpostideas\.com\/\S*)\s*$/.exec(t) ? "\n\n" + /(https:\/\/viralpostideas\.com\/\S*)\s*$/.exec(t)[1] : "") : t;   // a thread opens with post 1 (+ our link); reply with the rest
  const platUrl = (k, ch, u, t) => PL[k][2](u, textFor(ch, t));
  // Link-only platforms (LinkedIn, Facebook) and email always share our own page; saved drafts keep the link they were saved with.
  const linkFor = (u) => (u && u.indexOf(SITE + "/") === 0) ? u : ourLink(story);
  const withOurLink = (t, u) => (t && t.indexOf(u) !== -1) ? t : (t || "") + "\n\n" + u;   // shared text always carries our link
  const draftPls = (ch) => (CH_PL[ch] || []);
  const openBtns = (ch, u, t) => draftPls(ch).map((k) => `<a class="x op ${PL[k][1]}" data-pl="${k}"${k === "email" ? "" : ' target="_blank" rel="noopener noreferrer"'}` +
    `${t !== undefined ? ` href="${esc(platUrl(k, ch, linkFor(u), withOurLink(t, linkFor(u))))}"` : ""}>${PL[k][0]}</a>`).join("");
  const wireCopy = (root) => Object.keys(COPY_FIRST).forEach((c) => root.querySelectorAll(".op." + c).forEach((a) => withCopy(a, COPY_FIRST[c])));
  const XISH = { x: 1, contrarian: 1, poll: 1 };
  const NOLINK = {};   // every draft format carries our link when the "add viralpostideas.com link" box is ticked
  function drafts() {
    if (!story) { $("picked").innerHTML = "Pick any story to generate posts."; $("drafts").innerHTML = ""; return; }
    const srcName = (story.source || "").split(" · ")[0];
    let when = "";
    const ago = /(?:^|·\s*)(just now|\d+h ago|\d+d ago)/.exec(story.metric || "");
    if (ago) when = ago[1];
    else if (story.date) {
      const days = Math.round((Date.now() - new Date(story.date + "T12:00:00Z").getTime()) / 864e5);
      when = days <= 0 ? "today" : days === 1 ? "yesterday" : story.date;
    }
    let extra = story.metric || "";
    if (srcName && extra.startsWith(srcName)) extra = extra.slice(srcName.length).replace(/^\s*·\s*/, "");
    if (when && extra === when) extra = "";
    if (/^Covered by/.test(extra)) extra = "";
    const meta = [srcName, when, extra, "Score " + story.score].filter(Boolean).map(esc).join(" · ");
    $("picked").innerHTML = `<b class="pk-title">${esc(story.title)}</b><span class="m pk-meta">${meta}</span>` +
      `<span class="pk-utils"><a href="${esc(story.url)}" target="_blank" rel="noopener nofollow">Source ↗</a>` +
      (story.slug ? ` <span class="sep">·</span> <button type="button" class="lnk" id="copyLink">Copy link</button>` : "") +
      ` <span class="sep">·</span> <button type="button" class="lnk" id="copyPostStats">Copy Post</button></span>`;
    const cl = $("copyLink"); if (cl) cl.onclick = async () => { const u = location.origin + storyUrl(story); try { await navigator.clipboard.writeText(u); } catch (x) {} cl.textContent = "Copied ✓"; setTimeout(() => cl.textContent = "Copy link", 1400); };
    const list = buildDrafts(story, story.ind, variant).filter((d) => d.ch === channel);
    const addLink = $("addLink").checked;
    $("drafts").innerHTML = list.map((d, i) => {
      const text = (addLink && !NOLINK[d.ch] ? d.text + "\n\n" + ourLink(story) : d.text);
      return `<div class="draft" data-ch="${d.ch}"><div class="dh"><b>${esc(d.name)}</b><span class="muted">${esc(d.help)}</span></div>
        <textarea rows="${Math.min(14, text.split("\n").length + 1)}" spellcheck="true">${esc(text)}</textarea>
        <div class="dm"><span class="len"></span><span class="hk"></span></div>
        <div class="actions"><button type="button" class="cp">Copy</button>${openBtns(d.ch, ourLink(story), text)}<button type="button" class="lnk sv">Save</button></div></div>`;
    }).join("");
    $("drafts").querySelectorAll(".draft").forEach((el) => {
      const ta = el.querySelector("textarea"), ch = el.dataset.ch;
      const upd = () => {
        const t = ta.value, L = xLength(t);
        el.querySelector(".len").innerHTML = XISH[ch] ? `<span class="${L > 280 ? "over" : ""}">${L}/280</span>${L > 280 ? " · post as a thread or trim" : ""}` : ch === "threads" ? `<span class="${t.length > 500 ? "over" : ""}">${t.length}/500</span>` : `${t.length} characters`;
        el.querySelector(".hk").textContent = XISH[ch] ? `Hook score ${hook(t)}` : "";
        el.querySelectorAll(".op").forEach((op) => { op.href = platUrl(op.dataset.pl, ch, ourLink(story), withOurLink(t, ourLink(story))); });
      };
      ta.oninput = upd; upd();
      wireCopy(el);
      el.querySelector(".cp").onclick = async (e) => { try { await navigator.clipboard.writeText(ta.value); } catch (x) { ta.select(); document.execCommand("copy"); } e.target.textContent = "Copied ✓"; setTimeout(() => e.target.textContent = "Copy", 1400); };
      el.querySelector(".sv").onclick = (e) => { const a = store.get(); a.unshift({ text: ta.value, at: Date.now(), ch, url: ourLink(story) }); store.set(a); saved(); e.target.textContent = "Saved ✓"; setTimeout(() => e.target.textContent = "Save", 1400); };
    });
  }
  function saved() {
    const v = store.get(); $("savedCount").textContent = v.length;
    $("savedList").innerHTML = v.length ? v.map((d, i) => `<div class="saved"><pre>${esc(d.text)}</pre><div class="actions"><button type="button" class="cp" data-cpy="${i}">Copy</button>${openBtns(d.ch, (d.url && d.url.indexOf(SITE + "/") === 0) ? d.url : SITE + "/", d.text)}<button type="button" class="ghost" data-del="${i}">Delete</button></div></div>`).join("") : "<p>No saved drafts yet.</p>";
    $("savedList").querySelectorAll("[data-cpy]").forEach((b) => b.onclick = async () => { const txt = v[+b.dataset.cpy].text; try { await navigator.clipboard.writeText(txt); } catch (x) {} b.textContent = "Copied ✓"; setTimeout(() => b.textContent = "Copy", 1400); });
    wireCopy($("savedList"));
    $("savedList").querySelectorAll("[data-del]").forEach((b) => b.onclick = () => { const a = store.get(); a.splice(+b.dataset.del, 1); store.set(a); saved(); });
  }

  // "Copy Post": copies a stats-first post for the selected story (headline, why it's trending, Viral Score, permalink). No image card.
  function statsPost(st) {
    const lines = [];
    if (st.stat) lines.push("📈 " + st.stat);
    lines.push(st.title);
    const w = st.news && st.news.length ? `${st.news[0].h} (${st.news[0].s})` : (st.note || st.metric || "");
    if (w && w !== st.title) lines.push("Why it's trending: " + w);
    const extra = ["Viral Score " + st.score + "/100"];
    if (st.rk) extra.push("#" + st.rk + " most viral right now");
    if ((st.xs || 1) >= 2) extra.push("confirmed across " + st.xs + " sources");
    lines.push(extra.join(" · "));
    lines.push(ourLink(st));
    return lines.join("\n\n");
  }
  // Copy Post lives inside the story header, which is re-rendered on every pick, so listen on the container.
  $("picked").addEventListener("click", async (ev) => {
    const btn = ev.target.closest("#copyPostStats");
    if (!btn || !story) return;
    const t = statsPost(story);
    try { await navigator.clipboard.writeText(t); } catch (x) { const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
    btn.textContent = "Copied ✓"; setTimeout(() => btn.textContent = "Copy Post", 1600);
  });

  document.querySelectorAll("#chan button").forEach((b) => b.onclick = () => { channel = b.dataset.ch; document.querySelectorAll("#chan button").forEach((x) => x.classList.toggle("on", x === b)); drafts(); });
  $("remix").onclick = () => { variant++; drafts(); };
  $("addLink").onchange = drafts;
  $("q").oninput = (e) => { q = e.target.value.trim(); list(); };
  $("sort").onchange = (e) => { sort = e.target.value; list(); };
  $("savedBtn").onclick = () => { saved(); $("modal").hidden = false; };
  $("closeModal").onclick = () => $("modal").hidden = true;
  $("modal").onclick = (e) => { if (e.target.id === "modal") $("modal").hidden = true; };
  if (ALL.length || !(+$("statStories").textContent > 0)) $("statStories").textContent = ALL.length;   // never overwrite the server-rendered count with 0

  pills(); list();
  const want = STORY_ID || params.get("id");
  pick(want && pool[want] ? want : (visible()[0] || {}).id);
  saved();

  // Story pages ship only their own industry; load the full feed so every tab and search works.
  if (STORY_ID) {
    fetch("/data/trends.json").then((r) => r.ok ? r.json() : null).then((d) => {
      if (!d || !d.industries) return;
      setData(d); keepStory();
      if (!byKey[tab] && !(tab === "breaking" && BRK.items.length)) tab = "top";
      if (ALL.length || !(+$("statStories").textContent > 0)) $("statStories").textContent = ALL.length;   // never overwrite the server-rendered count with 0
      pills(); list(); drafts();
    }).catch(() => {});
  }
})();

/* Account plan badge in the site header (only for signed-in browsers; no request otherwise). */
(function () {
  var t = ''; try { t = localStorage.getItem('vpi_token') || ''; } catch (e) {}
  if (!t) return;
  var nav = document.querySelector('header.top nav') || document.querySelector('header nav');
  if (!nav) return;
  fetch('https://viralpostideas-api.daniel-c52.workers.dev/api/me', { headers: { Authorization: 'Bearer ' + t }, cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(function (d) {
      var pi = d && d.user && d.user.plan_info; if (!pi || !pi.active) return;
      var a = document.createElement('a');
      a.href = '/account/'; a.id = 'plan-badge';
      a.textContent = pi.lifetime ? ((pi.source === 'appsumo' ? 'AppSumo Lifetime Plan' : 'Lifetime Plan') + ' — Active') : 'Pro Monthly — Active';
      a.style.cssText = 'display:inline-block;background:#047857;color:#fff;font-size:12px;font-weight:800;padding:4px 11px;border-radius:999px;text-decoration:none;white-space:nowrap';
      nav.appendChild(a);
    }).catch(function () {});
})();

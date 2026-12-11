// Viral Social Post Finder: client-side filters (platform, topic, sort) and a template-based "Draft a take / reply" generator.
// Drafts are original text written from templates; nothing from the original post is copied beyond its short excerpt topic.
(function () {
  const el = document.getElementById("posts-data");
  if (!el) return;
  const D = JSON.parse(el.textContent), P = D.posts, CATS = D.cats;
  const list = document.getElementById("postList"), cnt = document.getElementById("pfCount");
  const lis = [...list.querySelectorAll("li.post")];
  let plat = "all", cat = "all", sort = "score";
  const NAME = { bluesky: "Bluesky", mastodon: "Mastodon", hn: "Hacker News" };
  function render() {
    const key = { score: (p) => -p.s, eng: (p) => -p.eng, vel: (p) => -p.vel, new: (p) => p.age }[sort];
    const order = lis.slice().sort((a, b) => key(P[+a.dataset.i]) - key(P[+b.dataset.i]));
    let n = 0;
    order.forEach((li) => {
      const p = P[+li.dataset.i];
      const show = (plat === "all" || p.p === plat) && (cat === "all" || p.cat === cat);
      li.hidden = !show; if (show) n++;
      list.appendChild(li);
    });
    cnt.textContent = `${n} post${n === 1 ? "" : "s"}`;
  }
  document.querySelectorAll("#pfPlat button").forEach((b) => b.onclick = () => {
    plat = b.dataset.v; document.querySelectorAll("#pfPlat button").forEach((x) => x.classList.toggle("on", x === b)); render();
  });
  document.getElementById("pfCat").onchange = (e) => { cat = e.target.value; render(); };
  document.getElementById("pfSort").onchange = (e) => { sort = e.target.value; render(); };
  const fmt = (n) => n >= 1e6 ? (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M" : n >= 1e3 ? (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K" : String(n);
  const topicOf = (p) => p.h.replace(/…$/, "").replace(/^[^A-Za-z0-9]+/, "").split(/\s+/).slice(0, 9).join(" ");
  function drafts(p) {
    const t = topicOf(p), stat = `${fmt(p.eng)} engagements in ${p.age < 1 ? "under an hour" : Math.round(p.age) + "h"}`;
    const field = (CATS[p.cat] || "").replace(/^\S+\s/, "") || "this space";
    return [
      { n: "💬 Reply", t: `This is resonating for a reason. The part I'd add: the second-order effect on ${field.toLowerCase()} is what most people will miss. Curious where you think it goes next?` },
      { n: "🔁 Quote take", t: `📈 ${stat} on ${NAME[p.p]}.\n\n"${t}…" is clearly hitting a nerve.\n\nMy take: the reaction tells you more than the post itself. People are hungry for a straight answer on this.` },
      { n: "✍️ Related post", t: `Everyone's talking about "${t}…" today (${stat}).\n\nHere's the angle nobody's covering yet for ${field.toLowerCase()}:\n\n1. Why it's spreading now\n2. Who it actually affects\n3. What to watch this week\n\nWhat would you add?` },
    ];
  }
  const OPEN = (txt) => [
    ["X", "https://x.com/intent/post?text=" + encodeURIComponent(txt)],
    ["Bluesky", "https://bsky.app/intent/compose?text=" + encodeURIComponent(txt)],
    ["Threads", "https://www.threads.com/intent/post?text=" + encodeURIComponent(txt)],
  ];
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  lis.forEach((li) => {
    const p = P[+li.dataset.i], box = li.querySelector(".draftbox");
    li.querySelector(".dr").onclick = () => {
      if (!box.hidden) { box.hidden = true; return; }
      box.innerHTML = drafts(p).map((d, k) => `<div class="draft"><div class="dh"><b>${d.n}</b></div><textarea rows="5" data-k="${k}">${esc(d.t)}</textarea>
        <div class="actions"><button type="button" class="cp sm">Copy</button>${OPEN(d.t).map(([n, u]) => `<a class="x sm op" data-n="${n}" href="${esc(u)}" target="_blank" rel="noopener noreferrer">Open in ${n}</a>`).join("")}</div></div>`).join("") +
        `<p class="fine">Original text written from templates. Read the full post before replying: <a href="${esc(p.u)}" target="_blank" rel="noopener noreferrer">view original ↗</a></p>`;
      box.hidden = false;
      box.querySelectorAll(".draft").forEach((dv) => {
        const ta = dv.querySelector("textarea");
        const sync = () => dv.querySelectorAll(".op").forEach((a) => { const o = OPEN(ta.value).find((x) => x[0] === a.dataset.n); if (o) a.href = o[1]; });
        ta.oninput = sync;
        dv.querySelector(".cp").onclick = async (e) => { try { await navigator.clipboard.writeText(ta.value); } catch (x) { ta.select(); document.execCommand("copy"); } e.target.textContent = "Copied ✓"; setTimeout(() => e.target.textContent = "Copy", 1400); };
      });
    };
  });
  render();
})();

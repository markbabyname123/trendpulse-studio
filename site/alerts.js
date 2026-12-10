// Viral Trend Alerts box: saves preferences in this browser and builds the matching RSS feed links (no backend, no tracking).
(function () {
  const f = document.getElementById("alertForm");
  if (!f) return;
  const out = document.getElementById("alertOut");
  const KEY = "tp_alert_prefs";
  const LAB = { business: "Business & Startups", ai: "AI & Tech", apps: "Apps & Podcasts", science: "Science", finance: "Finance & Policy" };
  const read = () => ({
    topics: [...f.querySelectorAll('input[name="topic"]:checked')].map((x) => x.value),
    min: (f.querySelector('input[name="min"]:checked') || {}).value || "70",
    freq: (f.querySelector('input[name="freq"]:checked') || {}).value || "breaking",
  });
  const apply = (p) => {
    f.querySelectorAll('input[name="topic"]').forEach((x) => x.checked = p.topics.includes(x.value));
    f.querySelectorAll('input[name="min"]').forEach((x) => x.checked = x.value === p.min);
    f.querySelectorAll('input[name="freq"]').forEach((x) => x.checked = x.value === p.freq);
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function show(p, saved) {
    const base = location.origin;
    let links;
    if (p.freq === "daily") links = [{ t: "Daily digest (today's 10 most viral stories)", u: base + "/feeds/daily.xml" }];
    else links = (p.topics.length ? p.topics : ["business", "ai"]).map((k) => ({ t: `${LAB[k]} · Viral Score ${p.min}+`, u: `${base}/feeds/${k}-${p.min}.xml` }));
    out.innerHTML = (saved ? `<p class="ok">✓ Saved in this browser.</p>` : "") +
      `<p class="muted">Your feed link${links.length > 1 ? "s" : ""}:</p>` +
      links.map((l) => `<div class="feedrow"><span>${esc(l.t)}</span><a href="${esc(l.u)}" target="_blank" rel="noopener">${esc(l.u.replace(base, ""))}</a><button type="button" class="ghost sm" data-u="${esc(l.u)}">Copy link</button></div>`).join("");
    out.querySelectorAll("button[data-u]").forEach((b) => b.onclick = async () => {
      try { await navigator.clipboard.writeText(b.dataset.u); } catch (e) {}
      b.textContent = "Copied ✓"; setTimeout(() => b.textContent = "Copy link", 1500);
    });
  }
  try { const p = JSON.parse(localStorage.getItem(KEY) || "null"); if (p) { apply(p); show(p, false); } } catch (e) {}
  document.getElementById("alertSave").onclick = () => {
    const p = read();
    try { localStorage.setItem(KEY, JSON.stringify(p)); } catch (e) {}
    show(p, true);
    if (window.gtag) window.gtag("event", "alert_prefs_saved", { topics: p.topics.join(","), min: p.min, freq: p.freq });
  };
})();

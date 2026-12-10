// Shareable Image Card: drawn client-side on a <canvas> (1200x630 PNG), no external libraries, no inline script (CSP-safe).
(function () {
  const W = 1200, H = 630;
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const why = (st) => st.news && st.news.length ? `${st.news[0].h} (${st.news[0].s})` : (st.note || st.metric || "");
  const permalink = (st) => location.origin + (st.slug ? "/story/" + st.slug + "/" : "/");

  function wrap(ctx, text, maxW, maxLines) {
    const words = String(text || "").split(/\s+/), lines = [];
    let line = "";
    for (const w of words) {
      const test = line ? line + " " + w : w;
      if (ctx.measureText(test).width > maxW && line) { lines.push(line); line = w; if (lines.length === maxLines) break; }
      else line = test;
    }
    if (lines.length < maxLines && line) lines.push(line);
    if (lines.length === maxLines && words.join(" ").length > lines.join(" ").length) {
      let last = lines[maxLines - 1];
      while (ctx.measureText(last + "…").width > maxW && last.length) last = last.slice(0, -1);
      lines[maxLines - 1] = last.replace(/\s+\S*$/, "") + "…";
    }
    return lines;
  }
  function pill(ctx, x, y, text, fg, bg) {
    ctx.font = "600 24px system-ui, -apple-system, Segoe UI, Roboto, sans-serif";
    const w = ctx.measureText(text).width + 32;
    ctx.fillStyle = bg; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, y, w, 44, 22); else ctx.rect(x, y, w, 44);
    ctx.fill(); ctx.fillStyle = fg; ctx.fillText(text, x + 16, y + 30);
    return x + w + 12;
  }
  function draw(canvas, st) {
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d");
    const g = ctx.createLinearGradient(0, 0, W, H); g.addColorStop(0, "#0b1224"); g.addColorStop(1, "#13224a");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = "#22d3ee"; ctx.fillRect(0, 0, W, 8);
    // brand
    ctx.font = "700 26px system-ui, -apple-system, Segoe UI, Roboto, sans-serif"; ctx.fillStyle = "#e5e7eb";
    ctx.fillText("TrendPulse Studio", 60, 70);
    ctx.font = "500 22px system-ui, sans-serif"; ctx.fillStyle = "#94a3b8"; ctx.textAlign = "right";
    ctx.fillText("Trending now · " + (st.date || new Date().toISOString().slice(0, 10)), W - 60, 70); ctx.textAlign = "left";
    // title
    ctx.font = "800 54px system-ui, -apple-system, Segoe UI, Roboto, sans-serif"; ctx.fillStyle = "#ffffff";
    const tl = wrap(ctx, st.topic || st.title, W - 120, 2);
    tl.forEach((l, i) => ctx.fillText(l, 60, 150 + i * 64));
    let y = 150 + tl.length * 64 + 10;
    // badges
    let x = 60;
    if (st.rk) x = pill(ctx, x, y, "#" + st.rk + " most viral", "#bfdbfe", "#1e3a8a");
    const mv = st.mv || {};
    if (mv.txt) x = pill(ctx, x, y, mv.txt, (mv.d || 0) < 0 ? "#fecaca" : "#bbf7d0", (mv.d || 0) < 0 ? "#7f1d1d" : "#14532d");
    if ((st.xs || 1) >= 2) x = pill(ctx, x, y, "✓ " + st.xs + " sources", "#fde68a", "#78350f");
    x = pill(ctx, x, y, "Viral Score " + st.score, "#06111a", "#22d3ee");
    y += 80;
    // stat line
    ctx.font = "700 32px system-ui, sans-serif"; ctx.fillStyle = "#4ade80";
    const stat = st.stat || st.metric || "";
    const sl = wrap(ctx, "📈 " + stat, st.sp ? 640 : W - 120, 2); sl.forEach((l, i) => ctx.fillText(l, 60, y + i * 40)); y += sl.length * 40 + 14;
    // why
    ctx.font = "400 26px system-ui, sans-serif"; ctx.fillStyle = "#cbd5e1";
    const wl = wrap(ctx, "Why it's trending: " + why(st), st.sp ? 640 : W - 120, 3); wl.forEach((l, i) => ctx.fillText(l, 60, y + i * 34));
    // sparkline
    if (st.sp && st.sp.length > 1) {
      const bx = 740, by = 330, bw = 400, bh = 180, v = st.sp, mx = Math.max.apply(null, v) || 1;
      ctx.fillStyle = "rgba(255,255,255,.04)"; ctx.fillRect(bx - 10, by - 40, bw + 20, bh + 70);
      ctx.font = "600 20px system-ui, sans-serif"; ctx.fillStyle = "#94a3b8"; ctx.fillText("30-day Wikipedia attention", bx, by - 12);
      ctx.beginPath();
      v.forEach((n, i) => { const px = bx + i * bw / (v.length - 1), py = by + bh - (n / mx) * (bh - 10); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
      ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 4; ctx.lineJoin = "round"; ctx.stroke();
      ctx.lineTo(bx + bw, by + bh); ctx.lineTo(bx, by + bh); ctx.closePath(); ctx.fillStyle = "rgba(34,211,238,.15)"; ctx.fill();
      if (st.sps && st.sps.surge7 != null) { ctx.font = "700 22px system-ui, sans-serif"; ctx.fillStyle = st.sps.surge7 >= 0 ? "#4ade80" : "#f87171"; ctx.fillText((st.sps.s7 || st.sps.surge7 + "%") + " in 7 days", bx, by + bh + 24); }
    }
    // footer branding
    ctx.fillStyle = "rgba(255,255,255,.06)"; ctx.fillRect(0, H - 64, W, 64);
    ctx.font = "600 24px system-ui, sans-serif"; ctx.fillStyle = "#e5e7eb"; ctx.fillText("viralpostideas.com", 60, H - 24);
    ctx.textAlign = "right"; ctx.fillStyle = "#94a3b8"; ctx.font = "400 20px system-ui, sans-serif";
    ctx.fillText("Source: " + (st.source || ""), W - 60, H - 24); ctx.textAlign = "left";
  }
  function statsPost(st) {
    const lines = [];
    if (st.stat) lines.push("📈 " + st.stat);
    lines.push(st.title);
    const w = why(st); if (w && w !== st.title) lines.push("Why it's trending: " + w);
    const extra = ["Viral Score " + st.score + "/100"];
    if (st.rk) extra.push("#" + st.rk + " most viral right now");
    if ((st.xs || 1) >= 2) extra.push("confirmed across " + st.xs + " sources");
    if (st.sps && st.sps.surge7 != null) extra.push("Wikipedia views " + (st.sps.s7 || st.sps.surge7 + "%") + " in 7 days");
    lines.push(extra.join(" · "));
    lines.push(permalink(st));
    return lines.join("\n\n");
  }
  function render(st) {
    const box = document.getElementById("shareTools");
    if (!box || !st) return;
    box.innerHTML = `<div class="label">Shareable image card</div><canvas id="shareCanvas" width="${W}" height="${H}" aria-label="Share card preview for ${esc(st.title)}"></canvas>
      <div class="actions"><button type="button" id="dlCard">⬇ Download Share Card (PNG)</button><button type="button" class="ghost" id="cpStats">Copy post with stats</button></div>`;
    const cv = document.getElementById("shareCanvas");
    try { draw(cv, st); } catch (e) {}
    document.getElementById("dlCard").onclick = () => {
      const name = "viralpostideas-" + (st.slug || st.id || "story").slice(0, 60) + ".png";
      const go = (url) => { const a = document.createElement("a"); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove(); };
      if (cv.toBlob) cv.toBlob((b) => { const u = URL.createObjectURL(b); go(u); setTimeout(() => URL.revokeObjectURL(u), 4000); }, "image/png");
      else go(cv.toDataURL("image/png"));
      if (window.gtag) window.gtag("event", "share_card_download");
    };
    document.getElementById("cpStats").onclick = async (e) => {
      const t = statsPost(st);
      try { await navigator.clipboard.writeText(t); } catch (x) { const ta = document.createElement("textarea"); ta.value = t; document.body.appendChild(ta); ta.select(); document.execCommand("copy"); ta.remove(); }
      e.target.textContent = "Copied ✓"; setTimeout(() => e.target.textContent = "Copy post with stats", 1600);
    };
  }
  window.TPShare = { render, draw, statsPost };
  if (window.TP_CURRENT) render(window.TP_CURRENT);
})();

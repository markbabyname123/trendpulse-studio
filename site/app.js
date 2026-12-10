(function () {
  const DATA = JSON.parse(document.getElementById("trend-data").textContent);
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  let sector = DATA.sectors.find((s) => s.key === params.get("s")) || DATA.sectors[0];
  let story = null, formula = 0;
  const store = { get: () => { try { return JSON.parse(localStorage.getItem("tp_saved") || "[]"); } catch (e) { return []; } },
                  set: (v) => localStorage.setItem("tp_saved", JSON.stringify(v.slice(0, 50))) };

  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  FORMULAS.forEach((f, i) => { const o = document.createElement("option"); o.value = i; o.textContent = f.name; $("formula").appendChild(o); });

  function tabs() {
    $("tabs").innerHTML = DATA.sectors.map((s) => `<button role="tab" type="button" data-k="${s.key}" class="${s.key === sector.key ? "on" : ""}">${esc(s.label)}</button>`).join("");
    $("tabs").querySelectorAll("button").forEach((b) => b.onclick = () => { sector = DATA.sectors.find((s) => s.key === b.dataset.k); tabs(); list(); pick(0); });
  }
  function list() {
    $("blurb").textContent = sector.blurb + (sector.status !== "live" ? " (Kept from the last update while the source catches up.)" : "");
    $("trendList").innerHTML = sector.items.map((it, i) => `<li data-i="${i}" class="${story === it ? "on" : ""}"><button type="button" class="t">${esc(it.title)}</button><span class="m">${esc(it.note)}</span><span class="m">${esc(it.source)}${it.date ? " · " + esc(it.date) : ""} · <a href="${esc(it.url)}" target="_blank" rel="noopener">source</a></span></li>`).join("");
    $("trendList").querySelectorAll("li .t").forEach((b) => b.onclick = () => { pick(+b.parentNode.dataset.i); if (innerWidth < 900) $("studio").scrollIntoView({ behavior: "smooth" }); });
  }
  function pick(i) {
    story = sector.items[i] || null;
    $("trendList").querySelectorAll("li").forEach((li) => li.classList.toggle("on", +li.dataset.i === i));
    $("picked").innerHTML = story ? `<b>${esc(story.title)}</b><span class="m">${esc(sector.label)} · ${esc(story.source)}</span>` : "Choose a story on the left to start.";
    draft();
  }
  function draft() {
    const f = FORMULAS[formula];
    $("formula").value = formula; $("formulaHelp").textContent = f.help;
    if (!story) return;
    $("editor").value = f.build({ t: story.title, s: sector.label, n: story.note, src: story.source });
    update();
  }
  function finalText() {
    let t = $("editor").value.trim();
    if ($("addLink").checked && story && !t.includes(story.url)) t += "\n\n" + story.url;
    return t;
  }
  function xLength(t) { return t.replace(/https?:\/\/\S+/g, "x".repeat(23)).length; }
  function score(t) {
    const tips = []; let s = 40;
    const first = (t.split("\n")[0] || "").trim();
    if (first.length >= 20 && first.length <= 90) s += 15; else tips.push(first.length > 90 ? "Shorten the first line to under 90 characters." : "Give the first line a bit more substance.");
    if (/\d/.test(first)) s += 8; else tips.push("A concrete number in the first line tends to stop the scroll.");
    if (/\?/.test(t)) s += 8; else tips.push("End with a question to invite replies.");
    if ((t.match(/\n/g) || []).length >= 2) s += 8; else tips.push("Break it into short lines for easier reading.");
    if (/\byou(r)?\b/i.test(t)) s += 6; else tips.push("Speak to the reader directly (\"you\").");
    const tags = (t.match(/#\w+/g) || []).length; if (tags > 2) { s -= 10; tips.push("Use two hashtags or fewer."); }
    if (/[A-Z]{6,}/.test(t.replace(/https?:\/\/\S+/g, "").replace(/\b[A-Z0-9-]{6,}\b/g, (w) => /\d/.test(w) ? "" : w))) { s -= 6; tips.push("Ease up on ALL CAPS."); }
    const L = xLength(t); if (L > 280) { s -= 20; tips.push("Over 280 characters: trim it or post as a thread."); } else if (L < 240) s += 5;
    if (/^(1\.|2\.|3\.)\s*$/m.test(t)) tips.push("Fill in the numbered points before posting.");
    return { s: Math.max(0, Math.min(100, s)), tips: tips.slice(0, 4) };
  }
  function update() {
    const t = finalText(), L = xLength(t), r = score(t);
    $("chars").textContent = L; $("chars").className = L > 280 ? "over" : "";
    $("scoreVal").textContent = r.s; $("scoreBar").style.width = r.s + "%";
    $("scoreBar").className = r.s >= 75 ? "hi" : r.s >= 55 ? "mid" : "lo";
    $("tips").innerHTML = r.tips.length ? r.tips.map((x) => `<li>${esc(x)}</li>`).join("") : "<li>Strong hook. Read the source once more, then post.</li>";
    $("postBtn").href = "https://x.com/intent/post?text=" + encodeURIComponent(t);
  }
  function saved() {
    const v = store.get(); $("savedCount").textContent = v.length;
    $("savedList").innerHTML = v.length ? v.map((d, i) => `<div class="saved"><pre>${esc(d.text)}</pre><div class="actions"><a class="x" target="_blank" rel="noopener" href="https://x.com/intent/post?text=${encodeURIComponent(d.text)}">Post</a><button type="button" class="ghost" data-del="${i}">Delete</button></div></div>`).join("") : "<p>No saved drafts yet.</p>";
    $("savedList").querySelectorAll("[data-del]").forEach((b) => b.onclick = () => { const a = store.get(); a.splice(+b.dataset.del, 1); store.set(a); saved(); });
  }

  $("formula").onchange = (e) => { formula = +e.target.value; draft(); };
  $("shuffleBtn").onclick = () => { formula = (formula + 1) % FORMULAS.length; draft(); };
  $("editor").oninput = update; $("addLink").onchange = update;
  $("copyBtn").onclick = async () => { try { await navigator.clipboard.writeText(finalText()); $("copyBtn").textContent = "Copied"; } catch (e) { $("editor").select(); document.execCommand("copy"); $("copyBtn").textContent = "Copied"; } setTimeout(() => $("copyBtn").textContent = "Copy", 1400); };
  $("saveBtn").onclick = () => { const t = finalText(); if (!t) return; const a = store.get(); a.unshift({ text: t, at: Date.now() }); store.set(a); saved(); $("saveBtn").textContent = "Saved"; setTimeout(() => $("saveBtn").textContent = "Save", 1400); };
  $("savedBtn").onclick = () => { saved(); $("modal").hidden = false; };
  $("closeModal").onclick = () => $("modal").hidden = true;
  $("modal").onclick = (e) => { if (e.target.id === "modal") $("modal").hidden = true; };

  tabs(); list(); pick(Math.max(0, Math.min(sector.items.length - 1, +(params.get("i") || 0)))); saved();
})();

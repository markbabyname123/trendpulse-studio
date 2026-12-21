/* Live tally: counts each unique person who tries this tool once. */
(function () {
  "use strict";
  var MODE = window.TRY_TALLY_MODE || "generic";
  var KEY = "try_tally_recorded_v1";
  var API = "/api/try-tally";
  function label(n) {
    n = Math.max(0, Math.floor(Number(n) || 0));
    return n.toLocaleString("en-US") + (n === 1 ? " person has tried this tool" : " people have tried this tool");
  }
  function badges() { return document.querySelectorAll(".try-tally"); }
  function show(n) {
    var list = badges();
    for (var i = 0; i < list.length; i++) { list[i].textContent = label(n); list[i].removeAttribute("data-loading"); }
  }
  function load() {
    fetch(API, { credentials: "same-origin", cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && typeof d.count === "number") show(d.count); })
      .catch(function () {});
  }
  var sending = false;
  function record() {
    try { if (localStorage.getItem(KEY) === "1") return; } catch (e) {}
    if (sending) return;
    sending = true;
    fetch(API, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        sending = false;
        if (!d || typeof d.count !== "number") return;
        try { localStorage.setItem(KEY, "1"); } catch (e) {}
        show(d.count);
      })
      .catch(function () { sending = false; });
  }
  function closest(el, sel) { return el && el.closest ? el.closest(sel) : null; }
  function isTry(t) {
    if (!t || !t.closest) return false;
    switch (MODE) {
      case "telltale": // Check text (also run by the demo buttons, file upload and rewrite re-check) or Check URL
        return !!(closest(t, "#go") || closest(t, "#urlgo"));
      case "form-run": // GEO Checker, Deliverability Doctor, Web Scraper, Course Builder: the tool form's submit button
        return !!(closest(t, "#form button[type=submit]") || closest(t, "#form #run"));
      case "clickshield": // Optimize copy, Optimize pasted text, or a "Try" example chip (each runs the tool)
        return !!(closest(t, "#go") || closest(t, "#gopaste") || closest(t, "#chips button"));
      case "sitepulse": // Run live audit, Analyze tags, or Load sample (runs the analyzer)
        return !!(closest(t, "#psiForm button[type=submit]") || closest(t, "#analyzerForm button[type=submit]") || closest(t, "#loadSample"));
      case "email": // Check email or Try a demo
        return !!(closest(t, "#check button[type=submit]") || closest(t, "#demo"));
      case "rbr": // Rewrite my bullets, or Try an example resume (which runs the rewrite; #analyze is disabled for unpaid visitors so its programmatic click doesn't fire)
        return !!(closest(t, "#analyze") || closest(t, "#example"));
      case "vpi": // Pick a story / Write posts, switch draft format, Remix, copy a draft or post
        return !!(closest(t, "#trendList li[data-id] button") || closest(t, "#remix") || closest(t, "#chan button") ||
          closest(t, "#drafts .cp") || closest(t, "#copyPostStats") || closest(t, ".brk-copy"));
      default:
        return false;
    }
  }
  document.addEventListener("click", function (e) { if (isTry(e.target)) record(); }, true);
  document.addEventListener("submit", function (e) {
    var f = e.target; if (!f || !f.id) return;
    if ((MODE === "form-run" && f.id === "form") || (MODE === "telltale" && f.id === "urlform") ||
        (MODE === "clickshield" && f.id === "f") || (MODE === "sitepulse" && (f.id === "psiForm" || f.id === "analyzerForm")) ||
        (MODE === "email" && f.id === "check")) record();
  }, true);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", load); else load();
})();

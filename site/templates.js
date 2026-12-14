// Viral Post Ideas post generator. Every line here was written for this site; nothing is copied from the source stories.
// Each story becomes X posts (hot take, data-shock thread, debate poll, insider angle, alert), a LinkedIn post and a newsletter blurb.
// Drafts are factual: headline, publisher, coverage / trend stats, and the viralpostideas.com link. No canned opinions or engagement bait.

// Join blocks with blank lines, dropping optional blocks (marked with a leading "?") until the post fits X's limit with a link.
function fit(blocks, max) {
  max = max || 252;
  let b = blocks.slice();
  const txt = () => b.map((x) => x.replace(/^\?/, "")).join("\n\n");
  for (let i = b.length - 1; i >= 0 && txt().length > max; i--) if (b[i].startsWith("?")) b.splice(i, 1);
  return txt();
}

function _h(str) { let h = 0; for (const c of String(str)) h = (h * 31 + c.charCodeAt(0)) >>> 0; return h; }
function _pick(arr, seed) { return arr[seed % arr.length]; }

// Factual context lines for a story: publisher, coverage and trend stats only (no canned opinions).
const _clean = (x) => String(x || "").replace(/^📰 /, "").replace(/\btrending\b/g, "").replace(/\s{2,}/g, " ").replace(/\s+,/g, ",").trim();
function _coverage(story) {
  // "Covered by N major publishers: A, B, C" from the stat, or rebuilt from the metric + other publishers' names
  const st = _clean(story.stat);
  const m = /^Covered by \d+ major publishers: .+/.exec(st);
  if (m) return m[0];
  if (/^Covered by \d+/.test(story.metric || "")) {
    const others = (story.news || []).filter((x) => x && x.pub && x.s).map((x) => x.s);
    const pubs = [...new Set([story.source].concat(others))];
    return pubs.length > 1 ? `Covered by ${pubs.length} major publishers: ${pubs.join(", ")}` : story.metric;
  }
  return "";
}
function _factLines(story) {
  const out = [];
  const cov = _coverage(story);
  if (cov) out.push(cov);
  const news = (story.news || []).filter((x) => x && x.h);
  if (story.kind !== "headline" && news.length && news[0].h !== _lead(story)) out.push(`${news[0].h}${news[0].s ? ` (${news[0].s})` : ""}`);
  else if (story.kind !== "headline" && news.length && news[0].s) out.push(`Reported by ${news[0].s}`);
  const st = _clean(story.stat);
  if (st && !/^Covered by/.test(st) && !/^New on the board/.test(st) && st !== story.title) {
    if (/^also trending on/i.test(st)) out.push("A" + st.slice(1));
    else out.push(st);
  } else if (!cov && story.metric && story.metric !== story.title) out.push(story.metric);
  if (story.kind !== "headline" && /^[\d.,]+K? views/.test(story.metric || "") && !out.some((x) => x.includes("views"))) out.push(`Wikipedia: ${story.metric}`);
  return [...new Set(out)].filter((x, i, a) => !a.some((y, j) => j !== i && y.includes(x)));
}
function _srcLine(story) {
  const src = _pubName(story);
  if (!src) return "";
  if (story.kind !== "headline" && (story.news || []).some((x) => x && x.h === _lead(story) && x.s === src)) return "";
  return story.kind === "headline" ? `Reported by ${src}` : `Source: ${src}`;
}
function _pubName(story) {
  const src = (story.source || "").split(" · ");
  if (src[0] === "Mastodon trending" && src[1]) return src[1].trim();
  return src[0].replace(/ trending$/, "").replace(/ pageviews$/, "");
}
function _lead(story) {
  // Use the real news headline when our title is a generated "X: Wikipedia traffic..." / "Why X is trending: ..." wrapper
  const news = (story.news || []).filter((x) => x && x.h);
  if (story.kind !== "headline" && news.length && /Wikipedia traffic|is trending:/i.test(story.title || "")) return news[0].h;
  return story.title;
}

function buildDrafts(story, indKey, variant) {
  const h = _lead(story);
  const t = story.topic || h;
  const pub = _pubName(story);
  const facts = _factLines(story);
  const srcLine = _srcLine(story);
  const cov = _coverage(story);
  const factBlock = facts.length ? "\n\n" + facts.join("\n") : "";
  const stat = facts.find((x) => x !== cov && !/^(Also trending|Wikipedia:)/.test(x) && !(story.news || []).some((n) => n.h && x.startsWith(n.h))) || "";
  const body = [srcLine].concat(facts).filter(Boolean);
  const clip = (x, k) => (x && x.length > k ? x.slice(0, k - 1).replace(/\s+\S*$/, "") + "…" : x || "");

  const base = [
    { id: "hot", ch: "x", name: "📰 Headline post", help: "The headline, why it is spreading (coverage or trend numbers), the publisher and its Viral Score, ready to post.", text: fit([h, (cov || stat || (story.metric && story.metric !== story.title ? _clean(story.metric) : "")) ? "Why it's spreading: " + (cov || stat || _clean(story.metric)) : "", srcLine ? "?" + srcLine : "", story.score ? "?Viral Score " + story.score + "/100" : ""].filter(Boolean)) },
    { id: "thread", ch: "x", name: "📊 Thread opener", help: "Headline first, then a short factual breakdown. Post the points as replies.", text: `1/ ${h}` + (body.length ? `\n\n2/ ${body.slice(0, 3).join("\n")}` : "") },
    { id: "poll", ch: "x", name: "🗳️ Poll post", help: "The headline plus a simple poll question.", text: fit([h, "?Big deal or overblown?"]) },
    { id: "insider", ch: "x", name: "🧠 Key facts", help: "The headline and the facts behind why it is trending.", text: `${h}${factBlock}` },
    { id: "alert", ch: "x", name: "⚡ Short post", help: "Headline and source only.", text: fit([h, srcLine ? `?${srcLine}` : ""].filter(Boolean)) },
    { id: "th", ch: "threads", name: "🧵 Short post", help: "Headline with source and coverage.", text: `${h}${srcLine ? `\n\n${srcLine}` : ""}` },
    { id: "li", ch: "linkedin", name: "💼 LinkedIn post", help: "Headline, source and coverage facts. Open LinkedIn copies this draft and opens the post box with the story link; paste to finish.", text: `${h}${body.length ? "\n\n" + body.join("\n") : ""}` },
    { id: "fb", ch: "facebook", name: "📘 Facebook post", help: "Headline with source and coverage facts. Open in Facebook copies this draft so you can paste it in the post box.", text: `${h}${body.length ? "\n\n" + body.join("\n") : ""}` },
    { id: "nl", ch: "newsletter", name: "📰 Newsletter blurb", help: "Drop into your newsletter or Substack as-is.", text: `${h}${body.length ? "\n\n" + body.join("\n") : ""}` },
  ];
  const hooks = [h];
  if (pub) hooks.push(`${pub}: ${h}`);
  if (cov) hooks.push(`${cov.split(":")[0]}: ${h}`);
  if (stat) hooks.push(`${stat}: ${t}`);
  const also = facts.find((x) => /^Also trending/.test(x));
  if (also) hooks.push(`${h}\n${also}`);
  if (story.kind !== "headline" && story.metric && !hooks.some((x) => x.includes(story.metric))) hooks.push(`${t}: ${story.metric}`);
  while (hooks.length < 5) { const cand = [cov, srcLine, story.metric].filter(Boolean).map((x) => `${h}\n${_clean(x)}`).find((x) => !hooks.includes(x)); if (!cand) break; hooks.push(cand); }
  const hookList = [...new Set(hooks)].slice(0, 5);

  const parts = body.slice();
  const xt = [`1/ ${h}`];
  if (parts.length) xt.push(`2/ ${parts.slice(0, 2).join("\n")}`);
  if (parts.length > 2) xt.push(`${xt.length + 1}/ ${parts.slice(2).join("\n")}`);
  const xtText = xt.join("\n\n---\n\n");
  const shorts = `[HOOK, 0-3s] ${h}\n\n[BODY, 3-35s] ${body.join(". ")}${body.length ? "." : ""}\n\n[END] ${h}`;
  const poll = `${h}\n\nA) Big deal\nB) Overblown\nC) Too early to tell\nD) First I'm hearing of it`;
  const subj = [h];
  if (cov) subj.push(`${cov.split(":")[0]}: ${clip(h, 60)}`); else if (stat) subj.push(`${clip(stat, 50)}: ${clip(t, 50)}`);
  if (pub && story.kind === "headline") subj.push(`${pub} reports: ${clip(h, 60)}`); else if (story.metric) subj.push(`${clip(t, 50)}: ${story.metric}`);
  while (subj.length < 3) subj.push(clip(h, 70));
  const gen = hookList.map((x, i) => ({ id: "hk" + i, ch: "hooks", name: `🎣 Hook ${i + 1} of ${hookList.length}`, help: "A short opening line built from the headline, publisher or stats.", text: x }))
    .concat([
      { id: "ct", ch: "contrarian", name: "🙃 Other angle", help: "The headline framed around its coverage and trend numbers.", text: `${h}${factBlock}${srcLine && !facts.length ? `\n\n${srcLine}` : ""}` },
      { id: "xt", ch: "xthread", name: `🧵 X thread (${xt.length} post${xt.length > 1 ? "s" : ""})`, help: "Post 1 first, then reply to it with the rest. Each is under 280 characters.", text: xtText },
      { id: "sh", ch: "shorts", name: "🎬 Shorts / TikTok / Reels script (30-45s)", help: "Read it to camera: hook, then the facts.", text: shorts },
      { id: "pq", ch: "poll", name: "🗳️ Poll question (4 options)", help: "Paste the question, then add the four options in the poll fields.", text: poll },
    ])
    .concat(subj.slice(0, 3).map((x, i) => ({ id: "sl" + i, ch: "subjects", name: `✉️ Subject line ${i + 1} of 3`, help: "Newsletter subject line. Keep the first few words; most inboxes cut after ~50 characters.", text: x })));
  return base.concat(gen);
}

// TrendPulse Studio post generator. Every line here was written for this site; nothing is copied from the source stories.
// Each story becomes X posts (hot take, data-shock thread, debate poll, insider angle, alert), a LinkedIn post and a newsletter blurb.
const IND_COPY = {
  "ai-tech": { aud: "anyone building with AI", tag: ["AI", "Tech"], s: ["The tools your competitors use next quarter are getting decided right now.", "Every AI headline is really a story about who controls distribution.", "The gap between people who experiment and people who wait is getting wider every week."], w: "whether the hype survives contact with real users over the next 30 days." },
  "business-startups": { aud: "founders and operators", tag: ["Startups", "Business"], s: ["Moves like this quietly reset what investors expect from everyone else.", "The playbook that worked two years ago is getting rewritten in public.", "Somebody is going to build a company off the back of this. Probably soon."], w: "who copies this move first, and who gets caught flat-footed." },
  "investing-markets": { aud: "anyone with money in the market", tag: ["Investing", "Markets"], s: ["Markets price in the story long before most people finish reading the headline.", "This is the kind of number that changes how big money positions for next quarter.", "Retail investors usually hear about this after the move. Not this time."], w: "how the market reacts at the next open, and whether the move holds." },
  "crypto-web3": { aud: "anyone holding crypto", tag: ["Crypto", "Bitcoin"], s: ["Moves this fast are where fortunes get made and wiped out in the same week.", "Attention is the real currency in crypto, and this is where it's flowing today.", "Every big run starts with a chart that looks exactly like this. So does every dump."], w: "whether volume confirms the move or it fades by the weekend." },
  "real-estate-housing": { aud: "buyers, renters and homeowners", tag: ["RealEstate", "Housing"], s: ["Housing stories hit people where they live. Literally.", "One number like this can add or erase hundreds of dollars from a monthly payment.", "Buyers, sellers and renters are all reading the same headline and reaching opposite conclusions."], w: "what happens to buyer demand heading into spring." },
  "personal-finance-economy": { aud: "anyone who pays bills", tag: ["Economy", "PersonalFinance"], s: ["This shows up in your paycheck, your groceries or your rent before it shows up in the news.", "The official number and how people actually feel about the economy rarely match. This is why.", "Small macro shifts like this decide whether raises, layoffs or price hikes come next."], w: "the next data release, which will either confirm this or flip it." },
  "health-longevity": { aud: "anyone trying to stay healthy", tag: ["Health", "Longevity"], s: ["Health news spreads fast because everyone has a body and an opinion.", "The headline is the easy part. What it means for your actual routine is the useful part.", "This is going to come up at somebody's dinner table this week. Be the one who read the source."], w: "what doctors and researchers say once the first wave of hot takes passes." },
  "consumer-products-recalls": { aud: "every parent and shopper", tag: ["Recall", "ProductSafety"], s: ["There is a real chance someone you know has this in their home right now.", "Recalls only work if people actually hear about them. Most never do.", "Check the model number before you assume it isn't yours."], w: "whether more brands or retailers get pulled into this." },
  "cybersecurity-privacy": { aud: "anyone with a password", tag: ["CyberSecurity", "Privacy"], s: ["If it's being exploited in the wild, attackers aren't waiting for your patch cycle.", "Most breaches start with something that sounded boring the day it was announced.", "Your data is only as safe as the weakest company holding it."], w: "how fast vendors patch, and who gets hit before they do." },
  "legal-policy": { aud: "anyone paying attention to the rules", tag: ["Law", "Policy"], s: ["Rulings and policy fights like this set the rules everyone else plays by for years.", "The headline says one thing. The second-order effects say something much bigger.", "Whatever side you're on, this one is going to be cited for a long time."], w: "the next court date, vote or deadline, because that's when it gets real." },
  "sports-athletics": { aud: "sports fans", tag: ["Sports"], s: ["This is the kind of moment fans will still be arguing about next season.", "Search spikes like this only happen when something genuinely surprising went down.", "Every hot take you'll see today is either going to age perfectly or terribly."], w: "the next game, because that's where this narrative gets confirmed or buried." },
  "entertainment-pop-culture": { aud: "pop culture fans", tag: ["PopCulture", "Entertainment"], s: ["Pop culture moments like this become memes, then marketing campaigns, then history.", "When millions look something up at once, the internet is telling you what it cares about.", "Every brand's social team is deciding right now whether to jump on this."], w: "how long the conversation lasts once the first wave of memes is done." },
  "gaming-esports": { aud: "gamers", tag: ["Gaming"], s: ["Gamers vote with their wallets, and the charts don't lie.", "What sells this week tells you exactly what studios will chase for the next two years.", "Every big gaming trend starts in the top sellers list before the press catches on."], w: "whether player counts hold after launch week." },
  "autos-evs": { aud: "drivers", tag: ["EV", "Cars"], s: ["Cars are the second-biggest purchase most people ever make. Stories like this move that decision.", "The EV and self-driving race is getting decided by moments exactly like this one.", "This affects what's on dealer lots, what it costs, and what's safe to drive."], w: "how dealers, regulators and rivals respond in the next few weeks." },
  "travel-aviation": { aud: "anyone with a trip planned", tag: ["Travel", "Aviation"], s: ["Travel disruptions ripple across the whole country within hours.", "If you're flying this week, this is the stuff that decides whether you make your connection.", "Airlines and airports hate when this kind of story goes viral. Passengers love it."], w: "whether delays spread to other hubs as the day goes on." },
  "food-restaurants": { aud: "anyone who eats", tag: ["Food", "Restaurants"], s: ["Food stories spread fast because everyone has strong opinions about what's on their plate.", "If it's in grocery stores or restaurants, check before you assume you're fine.", "What people eat, and what they stop eating, moves entire industries."], w: "whether this spreads to other brands, chains or stores." },
  "energy-climate": { aud: "anyone affected by the weather", tag: ["Climate", "Energy"], s: ["When nature makes the news, millions of people's plans change at once.", "This is what energy and climate data looks like when it stops being abstract.", "Stories like this are why insurance, utility bills and building codes keep changing."], w: "how the situation develops over the next 24 to 48 hours." },
  "space-science": { aud: "anyone who loves a good 'wait, what?' moment", tag: ["Space", "Science"], s: ["Science stories go viral when they make the universe feel a little stranger than we thought.", "The tech behind moments like this ends up in everyday products a decade later.", "Every big discovery starts as a headline most people scroll past."], w: "what the next data release or launch attempt reveals." },
  "careers-recruiting": { aud: "anyone with a job, or looking for one", tag: ["Careers", "Hiring"], s: ["Workplace stories spread because everyone has lived some version of them.", "This changes how hiring managers and candidates both behave over the next few months.", "The job market rewards people who see shifts like this early."], w: "whether other employers follow, and what it does to hiring." },
  "education-higher-ed": { aud: "students, parents and educators", tag: ["Education", "HigherEd"], s: ["Education decisions made now shape careers for the next 20 years.", "Parents, students and schools are all reading this and drawing very different conclusions.", "The cost, value and future of a degree are all on the table in stories like this."], w: "how schools, regulators and families respond before the next semester." },
  "ecommerce-retail": { aud: "shoppers and sellers", tag: ["Retail", "Ecommerce"], s: ["What tops the charts this week tells you where consumer attention (and money) is going.", "Retail moves like this change prices, shipping and what shows up in your cart.", "Brands are watching this closely, and so should anyone who sells online."], w: "whether it lasts past the holiday shopping rush." },
  "media-creator-economy": { aud: "creators and media people", tag: ["CreatorEconomy", "Media"], s: ["Attention is the most valuable asset on the internet, and this is where it's flowing.", "Every platform shift creates a new class of winners. Usually the early ones.", "The creators who win next year are paying attention to stories exactly like this."], w: "how platforms and audiences react in the next week." },
};

const KIND_SPREAD = {
  search: (m) => `Search interest just exploded: ${m}.`,
  social: (m) => `${m}, and climbing.`,
  spike: (m) => `${m}. That kind of jump only happens when something big just broke.`,
  community: (m) => `${m} from one of the toughest crowds on the internet.`,
  repo: (m) => `${m}. Developers vote with stars, and this one is getting buried in them.`,
  market: (m) => `${m}. Traders noticed.`,
  recall: (m) => `${m}. Most people who own one will never hear about it.`,
  event: (m) => `${m}. Happening right now.`,
  alert: (m) => `${m}. Attackers aren't waiting.`,
  data: (m) => `${m}. The latest official number.`,
  chart: (m) => `${m}. The charts don't lie.`,
  news: (m) => `${m}.`, filing: (m) => `${m}.`, paper: (m) => `${m}.`,
};

const KIND_WHY = {
  search: "When this many people Google the same thing at once, something just happened that they didn't see coming.",
  social: "It jumped from a few posts to a full-blown conversation in hours.",
  spike: "People are rushing to look it up, which means the news cycle just caught up to it.",
  community: "The comment section is a full-on debate, and that's what pushes a story into everyone's feed.",
  repo: "Developers are starring and forking it faster than almost anything else on GitHub this week.",
  market: "Big percentage moves pull in traders, skeptics and FOMO all at once.",
  recall: "It's an everyday product, it's sold widely, and the fix depends on people actually hearing about it.",
  event: "It's live, it's affecting real people, and the updates keep coming.",
  alert: "Security teams are scrambling, and everyone else is about to find out why.",
  data: "It's a hard number that hits people's wallets, and everyone has an opinion about what it means.",
  chart: "It's climbing the charts, which means millions of people already chose it.",
  news: "It's the story people in this space are passing around today.",
  filing: "Official documents like this are where the real details show up first.",
  paper: "Researchers are already arguing about what it means.",
};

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

function buildDrafts(story, indKey, variant) {
  const c = IND_COPY[indKey] || IND_COPY["ai-tech"];
  const ind = (window.IND_LABELS && window.IND_LABELS[indKey]) || "your industry";
  const nw = (story.news && story.news[0]) || null;           // real headline + publisher behind a Google Trends spike
  const reason = nw ? `${nw.h} (${nw.s})` : "";
  const t = story.topic || story.title, h = story.title, m = story.metric || "Trending now", n = nw ? reason : (story.note || "");
  const seed = _h(story.id) + (variant || 0);
  const s = [0, 1, 2].map((i) => c.s[(seed + i) % 3]);
  const lw = nw && nw.fb ? "Latest news" : "Why";
  const wk = story.source === "Wikipedia pageviews";     // Wikipedia spike: news is recent coverage, never asserted as the cause
  const plat = wk ? "Wikipedia" : "Google";
  const spread = nw ? `${lw}: ${reason}` : (KIND_SPREAD[story.kind] || KIND_SPREAD.news)(m);
  const why = nw ? (story.news[1] ? `${nw.fb ? "More recent coverage" : (wk ? "More recent coverage" : "Google also links this coverage")}: ${story.news[1].h} (${story.news[1].s}).` : `${m} on ${plat} right now.`) : (KIND_WHY[story.kind] || KIND_WHY.news);
  const tags = c.tag.map((x) => "#" + x).join(" ");
  const urgent = ["recall", "alert", "event"].includes(story.kind);

  const hot = nw ? _pick([
    fit([nw.fb ? `"${t}" is surging on ${plat}. Latest news: ${reason}` : `Why is "${t}" suddenly everywhere? ${reason}`, `?${s[0]}`]),
    fit([`"${t}" is surging on ${plat}. ${nw.fb ? "Latest news" : "The reason"}: ${reason}`, `?What most people are missing: ${s[0]}`]),
  ], seed) : _pick([
    fit([`Everyone is going to talk about ${t} today.`, `Almost nobody is going to talk about what it means for ${c.aud}.`, `?${spread}`, `The real story: ${s[0]}`]),
    fit([`Hot take: ${t} is a bigger deal than the timeline thinks.`, `?${spread}`, `What most people are missing: ${s[0]}`]),
    fit([`Everyone's reacting to the headline.`, `The real story behind ${t}:`, s[0], `?${spread}`]),
    fit([`Unpopular opinion: ${t} isn't the story.`, `The story is what happens next for ${c.aud}.`, `?${s[0]}`]),
  ], seed);
  const thread = `${m}.\n\nThat's ${t}, right now.\n\nHere's the breakdown 🧵\n\n1/ What happened: ${n}\n2/ Why it's spreading: ${why}\n3/ What it means for ${ind}: ${s[0]}\n4/ What I'm watching: ${c.w}`;
  const poll = nw ? fit([`"${t}" ${nw.fb ? "is surging. Latest news" : "is trending because"}: ${reason}`, `Huge deal or overhyped?`, `?🔥 Huge deal\n🤷 Overhyped\n👀 Too early to call`]) : _pick([
    fit([`${t}: huge deal or totally overhyped?`, `?${spread}`, `I have a take, but I want yours first 👇`, `🔥 Huge deal\n🤷 Overhyped\n👀 Too early to call`]),
    fit([`Be honest: does ${t} change anything for you?`, `?${spread}`, `Reply "yes", "no", or "ask me in a month" 👇`]),
    fit([`Quick gut check on ${t}.`, `?${spread}`, `Are you:\nA) Paying close attention\nB) Ignoring it\nC) Already sick of it`, `Reply with a letter 👇`]),
  ], seed);
  const insider = fit([nw ? `${t} is trending (${reason}). If you work in ${ind}, here's why it matters:` : `If you work in ${ind}, here's why ${t} matters this week:`, `→ ${s[0]}`, `?→ ${s[1]}`, `?Save this before your next team meeting.`]).replace(/\n\n→/g, "\n→");
  const alert = urgent
    ? fit([`🚨 Heads up: ${h}`, `?${n}`, `Share this with someone who needs to see it today.`])
    : fit([h, `?${spread}`, `If you only read one ${ind} story today, make it this one.`]);
  const linkedin = `${t} is everywhere right now (${m}).${nw ? `\n\n${lw === "Why" ? "Why it's trending" : "Latest news"}: ${reason}.` : ""}\n\nMost takes I'm seeing stop at the headline. Here's the part that actually matters if you work in ${ind}:\n\n1. ${s[0]}\n2. ${s[1]}\n3. ${s[2]}\n\nMy read: the next thing to watch is ${c.w}\n\nCurious how others in ${ind} are thinking about this. Where do you land?\n\n${tags}`;
  const newsletter = `${nw ? t + " is trending on " + plat : h}\n\n${lw === "Why" ? "Why it's trending" : "Latest news"}: ${n}${nw ? "" : " "}${nw ? "" : why}\n\nWhy it matters: ${s[0]}\n\nWhat to watch: ${c.w.charAt(0).toUpperCase() + c.w.slice(1)}\n\nSource: ${story.source}\nMore: ${story.slug ? "https://viralpostideas.com/story/" + story.slug + "/" : "https://viralpostideas.com/"}`;

  const facebook = nw ? _pick([
    `${t} is blowing up on ${plat} right now (${m}). 👀\n\n${lw}: ${reason}\n\nHere's what I think a lot of people are missing: ${s[0]}\n\nWhat do you think? Is this a big deal or overhyped? Drop a comment 👇`,
    `Can we talk about ${t}?\n\nIt's trending (${m}). ${lw === "Why" ? "Why" : "Latest news"}: ${reason}\n\nMy take: ${s[1]}\n\nAgree or disagree? Let me know in the comments 👇`,
  ], seed) : _pick([
    `${t} is blowing up right now (${m}). 👀\n\n${n}\n\nHere's what I think a lot of people are missing: ${s[0]}\n\nThe part I'll be watching: ${c.w}\n\nWhat do you think? Is this a big deal or overhyped? Drop a comment 👇`,
    `Can we talk about ${t} for a second?\n\n${spread}\n\nMy take: ${s[1]}\n\nWhether you love it or hate it, this one is worth paying attention to.\n\nAgree or disagree? Let me know in the comments 👇`,
    `Okay, this is everywhere today: ${t}.\n\n${n}\n\nWhy it matters: ${s[2]}\n\nWhat happens next is what really counts, and I'll be keeping an eye on ${c.w}\n\nWhere do you stand on this? Tell us below 👇`,
  ], seed);

  // Stat-first: every post opens with the one concrete number (rank climb, view surge, star count, chart rank) when there is one.
  const st = story.stat || "";
  const lead = (x) => st && x.indexOf(st) === -1 ? `📈 ${st}.\n\n${x}` : x;
  const thread1 = st ? thread.replace(/^[^\n]*\n/, `📈 ${st}.\n`) : thread;
  const threads = lead(_pick([
    `${t} is everywhere right now.\n\n${nw ? `${lw === "Why" ? "Why" : "Latest news"}: ${reason}` : spread}\n\nMy take: ${s[0]}\n\nWhat's your read? 👇`,
    `Okay, real talk about ${t}.\n\n${nw ? reason : spread}\n\n${s[1]}\n\nAre you paying attention to this one or tuning it out?`,
  ], seed));
  const base = [
    { id: "hot", ch: "x", name: "🔥 Contrarian hot take", help: "Leads with a stance. Built for quote posts.", text: lead(hot) },
    { id: "thread", ch: "x", name: "📊 Data-shock thread opener", help: "Punchy number first, then a numbered breakdown. Post the points as replies.", text: thread1 },
    { id: "poll", ch: "x", name: "🗳️ Debate / poll question", help: "Engineered for replies, which is what the algorithm rewards most.", text: lead(poll) },
    { id: "insider", ch: "x", name: "🧠 Industry insider angle", help: "Positions you as the person in your field who saw it first.", text: lead(insider) },
    { id: "alert", ch: "x", name: urgent ? "🚨 Breaking alert" : "⚡ Must-read pointer", help: "Short and shareable. Works best with the source link.", text: lead(alert) },
    { id: "th", ch: "threads", name: "🧵 Threads post", help: "Stat-first, conversational, under 500 characters. Open in Threads fills the composer.", text: threads },
    { id: "li", ch: "linkedin", name: "💼 LinkedIn post", help: "Hook, three takeaways, a question. Open LinkedIn copies this draft and opens the post box with the story link; paste to finish.", text: lead(linkedin) },
    { id: "fb", ch: "facebook", name: "📘 Facebook post", help: "Conversational hook, short paragraphs, a discussion question. Open in Facebook copies this draft so you can paste it in the post box.", text: lead(facebook) },
    { id: "nl", ch: "newsletter", name: "📰 Newsletter blurb", help: "Drop into your newsletter or Substack as-is.", text: st ? `📈 ${st}\n\n${newsletter}` : newsletter },
  ];
  const all = base.concat(genDrafts({ story, t, h, m, n, st, s, c, ind, nw, reason, spread, why, seed }));
  if (story.kind === "headline") return headlineDrafts(story, all, c, ind);
  return all;
}

// Major-publisher news: every draft is anchored on the actual headline + publisher (factual headline only; the takes are ours).
function headlineDrafts(story, all, c, ind) {
  const h = story.title, pub = story.source, cov = (story.stat && story.stat.indexOf("Covered by") !== -1) ? story.stat.replace(/^📰 /, "") : "";
  const others = (story.news || []).filter((x) => x.pub).map((x) => `${x.s}: "${x.h}"`);
  const src = `Source: ${pub}`;
  const H = {
    hot: `📰 ${h}\n\nThat's the headline from ${pub}${cov ? ` (${cov})` : ""}.\n\nMy take: ${c.s[0]}\n\nAgree or disagree? 👇`,
    thread: `1/ 📰 ${h}\n\nReported by ${pub}. Here's the breakdown 🧵\n\n2/ Why people are talking about it: ${c.s[0]}\n3/ What it means for ${c.aud}: ${c.s[1]}\n4/ What I'm watching next: ${c.w}`,
    poll: `📰 ${h} (${pub})\n\nBig deal or overblown?\n\n🔥 Big deal\n🤷 Overblown\n👀 Too early to tell`,
    insider: `If you work in ${ind}, this ${pub} headline matters today:\n\n"${h}"\n\n→ ${c.s[0]}\n→ ${c.s[1]}`,
    alert: `🚨 ${h}\n\nVia ${pub}. If you only read one news story today, make it this one.`,
    th: `📰 ${h}\n\nVia ${pub}.\n\nMy take: ${c.s[1]}\n\nWhat's your read? 👇`,
    li: `📰 ${h}\n\n${pub} is reporting this${cov ? `, and ${cov.charAt(0).toLowerCase() + cov.slice(1)}` : ""}.\n\nWhy it matters if you work in ${ind}:\n\n1. ${c.s[0]}\n2. ${c.s[1]}\n3. ${c.s[2]}\n\nWhat I'm watching: ${c.w}\n\nHow is this landing with you and your team?`,
    fb: `Did you see this? 👀\n\n📰 ${h}\n\nVia ${pub}.\n\nMy take: ${c.s[1]}\n\nWhat do you think? Drop a comment 👇`,
    nl: `📰 ${h}\n\n${src}${others.length ? `\nAlso covered by: ${others.join("; ")}` : ""}\n\nWhy it matters: ${c.s[0]}\n\nWhat to watch: ${c.w.charAt(0).toUpperCase() + c.w.slice(1)}\n\nRead more: ${story.slug ? "https://viralpostideas.com/story/" + story.slug + "/" : "https://viralpostideas.com/"}`,
    ct: `📰 ${h} (${pub})\n\nEveryone is going to react to this headline.\n\nI think the part most people will miss: ${c.s[1]}\n\nChange my mind 👇`,
    xt: [`1/ 📰 ${h}\n\nVia ${pub}. Here's what's going on 🧵`, `2/ Why it's getting attention: ${c.s[0]}`, `3/ What it means for ${c.aud}: ${c.s[1]}`, `4/ What I'm watching next: ${c.w}`].join("\n\n---\n\n"),
    sh: `[HOOK, 0-3s] ${h}\n\n[BODY, 3-35s] That's today's headline from ${pub}. ${c.s[0]}\n\n[TWIST, 35-40s] The part nobody is talking about: ${c.s[1]}\n\n[CTA, 40-45s] Big deal or overblown? Comment below and follow for today's biggest stories.`,
    pq: `${h}\n\nWhere do you land?\n\nA) Big deal, it changes things\nB) Overblown, it'll fade this week\nC) Too early to tell\nD) First I'm hearing of it`,
  };
  const hooks = [`📰 ${h}\nHere's why it matters.`, `This ${pub} headline is everywhere today: ${h}`, `Stop scrolling: ${h}`, `Nobody's talking about what this means: ${h}`, `If you follow ${ind}, read this ${pub} headline.`];
  const subj = [`📰 ${h}`, `Today's big story: ${h}`, `Why everyone's talking about this ${pub} headline`];
  let hi = 0, si = 0;
  return all.map((d) => {
    if (d.ch === "hooks") return Object.assign({}, d, { text: hooks[hi++ % hooks.length] });
    if (d.ch === "subjects") return Object.assign({}, d, { text: subj[si++ % subj.length] });
    return H[d.id] ? Object.assign({}, d, { text: H[d.id] }) : d;
  });
}

// Zero-AI content generator: deterministic templates for hooks, contrarian takes, X threads, short-video scripts, polls and subject lines.
function genDrafts(o) {
  const { story, t, h, m, n, st, s, c, ind, nw, reason, spread, why, seed } = o;
  const num = st || m;
  const ctx = nw ? reason : (story.note || spread);
  const short = (x, k) => (x.length > k ? x.slice(0, k - 1).replace(/\s+\S*$/, "") + "…" : x);
  const hooks = [
    `${num}. Here's why ${t} is suddenly everywhere.`,
    `Nobody saw this coming: ${num}.`,
    `${num}, and most people still haven't noticed ${t}.`,
    `Stop scrolling: ${t} just did something big (${num}).`,
    `If you work in ${ind}, ${num} should get your attention today.`,
  ];
  const contrarian = `${num}.\n\nEveryone is going to call ${t} a big deal.\n\nI think the real story is the opposite: ${s[1]}\n\nThe crowd usually overreacts to the headline and underreacts to the follow-through. Watch ${c.w}\n\nChange my mind 👇`;
  const xt = [
    `1/ ${num}.\n\nThat's ${t}, right now. Here's what's going on 🧵`,
    `2/ What happened: ${short(ctx, 230)}`,
    `3/ Why it's spreading: ${short(why, 200)}\n\nWhy it matters for ${ind}: ${short(s[0], 120)}`,
    `4/ What I'm watching next: ${c.w}\n\nFollow for the next update. Repost the first post if this was useful.`,
  ];
  const shorts = `[HOOK, 0-3s] ${num}. ${t} is blowing up, and here's why.\n\n[BODY, 3-35s] ${short(ctx, 200)} ${s[0]} ${(KIND_WHY[story.kind] || KIND_WHY.news)}\n\n[TWIST, 35-40s] The part nobody is talking about: ${short(s[1], 140)}\n\n[CTA, 40-45s] Would you have seen this coming? Comment yes or no, and follow for tomorrow's biggest movers.`;
  const poll = `${num}. Where do you land on ${t}?\n\nA) Huge deal, it changes things\nB) Overhyped, it'll fade this week\nC) Too early to call\nD) First I'm hearing of it`;
  const subj = [
    `${short(num, 60)}: what's behind ${short(t, 40)}`,
    `Why everyone's talking about ${short(t, 50)} today`,
    `${short(t, 45)}: the number you need to know`,
  ];
  return hooks.map((x, i) => ({ id: "hk" + i, ch: "hooks", name: `🎣 Viral hook ${i + 1} of 5`, help: "A stat-led opening line. Paste it as the first line of any post or video.", text: x }))
    .concat([
      { id: "ct", ch: "contrarian", name: "🙃 Contrarian take", help: "Goes against the crowd. Built for quote posts and replies.", text: contrarian },
      { id: "xt", ch: "xthread", name: "🧵 X thread (4 posts)", help: "Post 1 first, then reply to it with posts 2-4. Each is under 280 characters.", text: xt.join("\n\n---\n\n") },
      { id: "sh", ch: "shorts", name: "🎬 Shorts / TikTok / Reels script (30-45s)", help: "Read it to camera: hook, body, twist, call to action.", text: shorts },
      { id: "pq", ch: "poll", name: "🗳️ Poll question (4 options)", help: "Paste the question, then add the four options in X, LinkedIn or Threads poll fields.", text: poll },
    ])
    .concat(subj.map((x, i) => ({ id: "sl" + i, ch: "subjects", name: `✉️ Subject line ${i + 1} of 3`, help: "Newsletter subject line. Keep the first few words; most inboxes cut after ~50 characters.", text: x })));
}

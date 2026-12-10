# TrendPulse Studio

Live: https://trendpulse-studio.pages.dev

Owned by Daniel Vahab. Free, no registration, no paid APIs, no API keys.

See what's going viral right now across **22 industries**, ranked by a 0 to 100 **Viral Potential Score**, then turn any story
into scroll-stopping drafts: contrarian hot take, data-shock thread opener, debate/poll question, industry insider angle,
breaking alert, a LinkedIn post and a newsletter blurb. One-click Copy, Open in X (X Web Intents; nothing is posted by the
site), Open LinkedIn, and drafts saved in the browser. Every industry has its own page at `/industry/<slug>/`.

## Industries (22)

AI & Tech, Business & Startups, Investing & Markets, Crypto & Web3, Real Estate & Housing, Personal Finance & Economy,
Health & Longevity, Consumer Products & Recalls, Cybersecurity & Privacy, Legal & Policy, Sports & Athletics,
Entertainment & Pop Culture, Gaming & Esports, Autos & EVs, Travel & Aviation, Food & Restaurants, Energy & Climate,
Space & Science, Careers & Recruiting, Education & Higher Ed, E-Commerce & Retail, Media & Creator Economy.

## Free, keyless sources (sources.py)

| Source | Signal used for the Viral Potential Score |
|---|---|
| Google Trends daily trending searches RSS (US + CA, NY, TX, FL, IL) | approximate search volume |
| Wikimedia pageviews API (CC0) | overnight traffic jump vs. the page's normal week (bot-filtered) |
| Bluesky public API trending topics | post count, hot status |
| Hacker News API + HN Search (Algolia) | upvotes, comments |
| Mastodon trending links (5 large servers) | people sharing in the last 3 days |
| GitHub Search API | stars and stars per day for repos created this week |
| CoinGecko public API (CoinPaprika fallback) | 24h % move, market-cap rank, most-searched coins |
| Spaceflight News API v4, Launch Library 2 | headline topic, big-launch boost |
| USGS earthquakes, NOAA NWS alerts, FAA airport status (public domain) | magnitude/felt reports, alert counts/states, ground stops and delays |
| CPSC recalls, openFDA Class I food and drug recalls | units, big retailers/brands, hazard severity |
| Apple Music / Podcasts / App Store charts, Steam store charts | chart rank |
| CISA KEV (CC0) | active exploitation, ransomware use, major vendor |
| BLS, U.S. Treasury Fiscal Data, FRED (Freddie Mac 30-yr mortgage, 10-yr Treasury) | size of the move |
| SEC EDGAR S-1s, Federal Register (significant only), arXiv | capped low so routine filings never crowd the feed |

Only titles, names, numbers, dates and links are kept. Summary lines, scores and every post draft are written by this site.
Stories are classified into industries with keyword rules (industries.py) plus Wikipedia short descriptions for names.

## How it updates

`.github/workflows/refresh.yml` runs every 4 hours: `build.py` pulls every source in parallel, classifies and scores
stories, renders the static site into `dist/`, and publishes it as the release asset `current/site.zip`.
`markbabyname123/civic-sites` > `.github/workflows/trendpulse-deploy.yml` (which holds the Cloudflare token) deploys that
snapshot to the Cloudflare Pages project `trendpulse-studio` about 35 minutes after each refresh. No secrets live in this
repo. If a source fails, the rest still build; thin industries are topped up from matching Hacker News searches and then
from the last published build. If an industry would be empty or fewer than 10 sources respond, the build stops and the live
site keeps its last data.

Code: MIT (see LICENSE). All copy, post formulas, and design were written for this site.

# TrendPulse Studio

Live: https://trendpulse-studio.pages.dev

Owned by Daniel Vahab. Free, no registration, no paid APIs, no API keys.

Pick a fresh story from 10 industries, turn it into an X post with 12 original writing formulas, check the hook score,
and open it in X's composer (X Web Intents; nothing is posted by the site). Drafts can be saved in the browser.

## Data (all free and cleared for commercial use)

| Sector | Source | License |
|---|---|---|
| Tech & AI | arXiv API (cs.AI, cs.LG newest) | arXiv metadata CC0 1.0 |
| Business & Startups | SEC EDGAR latest S-1 filings; Federal Register (SBA) | U.S. government, public domain |
| Finance & Markets | Treasury Fiscal Data Debt to the Penny; Federal Register (SEC, CFPB, Treasury) | Public domain |
| Real Estate | Federal Register (HUD, FHFA) | Public domain |
| Legal & Policy | Federal Register significant rules + presidential documents | Public domain |
| Marketing & Creator | Federal Register (FTC, FCC) | Public domain |
| E-Commerce & Products | CPSC recalls API | Public domain |
| Cybersecurity | CISA KEV catalog (github.com/cisagov/kev-data) | CC0 1.0 |
| Health & Food | openFDA food enforcement | CC0 1.0 |
| Culture & Viral | Wikimedia pageviews API (top English Wikipedia articles; names and counts only) | CC0 1.0 |

## How it updates

`.github/workflows/refresh.yml` runs every 4 hours: `build.py` pulls each source, renders the static site into `dist/`,
and publishes it as the release asset `current/site.zip`. `markbabyname123/civic-sites` >
`.github/workflows/trendpulse-deploy.yml` (which holds the Cloudflare token) deploys that snapshot to the Cloudflare Pages
project `trendpulse-studio` shortly after each refresh. No secrets live in this repo. If a single source is down, that
sector keeps its last published items; if six or more sectors fail, the build stops and the live site is unchanged.

Code: MIT (see LICENSE). All copy, formulas, and design were written for this site.

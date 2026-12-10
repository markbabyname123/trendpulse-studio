#!/usr/bin/env python3
"""Builds TrendPulse Studio from free public data that allows commercial use.

Every source here is U.S. federal government work (public domain) or published under CC0.
Only titles, dates, links and short factual fields are used; no third-party prose is republished
except U.S. government text, which is public domain. If one source is down, that sector keeps the
items from the last published build so the site never goes blank.
"""
import datetime as dt, html, json, os, re, shutil, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

SITE_NAME = os.environ.get("SITE_NAME", "TrendPulse Studio")
SITE_URL = os.environ.get("SITE_URL", "https://trendpulse-studio.pages.dev").rstrip("/")
UA = "TrendPulseStudio/1.0 (+https://trendpulse-studio.pages.dev; daniel@drvstaffing.com)"
NOW = dt.datetime.now(dt.timezone.utc)
PER_SECTOR = 10


def get(url, tries=3, timeout=45):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # network hiccup or rate limit: wait and retry
            last = e
            time.sleep(4 * (i + 1))
    raise last


def getjson(url):
    return json.loads(get(url).decode("utf-8"))


def clean(s, n=None):
    s = re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()
    if n and len(s) > n:
        s = s[: n - 1].rsplit(" ", 1)[0].rstrip(",;:.-") + "…"
    return s


def item(title, url, source, date="", note=""):
    return {"title": clean(title, 160), "url": url, "source": source, "date": (date or "")[:10], "note": clean(note, 200)}


# ---------------------------------------------------------------- sources
BORING = re.compile(r"information collection|sunshine act|privacy act of 1974|system of records|meeting|paperwork reduction|"
                    r"submission for omb|agency forms|comment request|delegation of authority|correction$|hearing|"
                    r"self-regulatory organizations|petition for rulemaking of|federal advisory committee act|nominations|filing of |schedule of|notice of availability|termination of|forms? (under|submitted)", re.I)


def federal_register(agencies=None, significant=False, doc_type=None, n=PER_SECTOR, label="Federal Register"):
    q = [("per_page", "60"), ("order", "newest")]
    for f in ("title", "html_url", "publication_date", "type", "agencies"):
        q.append(("fields[]", f))
    for a in agencies or []:
        q.append(("conditions[agencies][]", a))
    if significant:
        q.append(("conditions[significant]", "1"))
    if doc_type:
        q.append(("conditions[type][]", doc_type))
    data = getjson("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(q))
    out = []
    for d in data.get("results", []):
        if BORING.search(d.get("title") or "") or len(out) >= n or any(o["title"] == clean(d["title"], 160) for o in out):
            continue
        ag = ", ".join(a.get("name") or "" for a in (d.get("agencies") or []) if a.get("name"))[:80]
        out.append(item(d["title"], d["html_url"], label, d.get("publication_date"), f"{d.get('type','Document')} · {ag}"))
    return out


def arxiv_ai():
    raw = get("https://export.arxiv.org/api/query?search_query=cat:cs.AI+OR+cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=%d" % PER_SECTOR)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(raw).findall("a:entry", ns):
        t = e.findtext("a:title", "", ns)
        link = e.findtext("a:id", "", ns).replace("http://", "https://")
        authors = [x.findtext("a:name", "", ns) for x in e.findall("a:author", ns)]
        note = f"New research paper · {len(authors)} author{'s' if len(authors) != 1 else ''}"
        out.append(item(t, link, "arXiv (metadata CC0)", e.findtext("a:published", "", ns), note))
    return out


def sec_s1():
    raw = get("https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=S-1&count=40&output=atom")
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out, seen = [], set()
    for e in ET.fromstring(raw).findall("a:entry", ns):
        t = e.findtext("a:title", "", ns)  # e.g. "S-1 - Company Name (0001234) (Filer)"
        m = re.match(r"(S-1(?:/A)?)\s*-\s*(.+?)\s*\(\d+\)", t)
        if not m:
            continue
        form, co = m.group(1), m.group(2).title()
        if co in seen:
            continue
        seen.add(co)
        link = (e.find("a:link", ns).attrib.get("href") if e.find("a:link", ns) is not None else "https://www.sec.gov/")
        verb = "files to go public" if form == "S-1" else "updates its IPO paperwork"
        out.append(item(f"{co} {verb} (Form {form})", link, "SEC EDGAR", e.findtext("a:updated", "", ns), "Registration statement filed with the SEC"))
        if len(out) >= 6:
            break
    return out


def treasury_debt():
    d = getjson("https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny?sort=-record_date&page%5Bsize%5D=1")["data"][0]
    tot = float(d["tot_pub_debt_out_amt"]) / 1e12
    return [item(f"U.S. national debt stands at {tot:,.2f} trillion dollars", "https://fiscaldata.treasury.gov/datasets/debt-to-the-penny/", "U.S. Treasury Fiscal Data", d["record_date"], "Total public debt outstanding, Debt to the Penny dataset")]


def cpsc_recalls():
    start = (NOW - dt.timedelta(days=45)).strftime("%Y-%m-%d")
    data = getjson(f"https://www.saferproducts.gov/RestWebServices/Recall?format=json&RecallDateStart={start}")
    data.sort(key=lambda r: r.get("RecallDate") or "", reverse=True)
    out = []
    for r in data[:PER_SECTOR]:
        hz = clean(((r.get("Hazards") or [{}])[0] or {}).get("Name"), 140)
        out.append(item(r.get("Title") or "Product recall", r.get("URL") or "https://www.cpsc.gov/Recalls", "U.S. CPSC", r.get("RecallDate"), ("Hazard: " + hz) if hz else "Consumer product recall"))
    return out


def cisa_kev():
    data = getjson("https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json")
    v = sorted(data["vulnerabilities"], key=lambda x: x.get("dateAdded", ""), reverse=True)[:PER_SECTOR]
    out = []
    for x in v:
        t = f"{x.get('vulnerabilityName') or (x['vendorProject'] + ' ' + x['product'] + ' flaw')} ({x['cveID']})"
        note = f"Added to CISA's exploited list · fix due {x.get('dueDate','')}"
        if (x.get("knownRansomwareCampaignUse") or "").lower() == "known":
            note += " · linked to ransomware"
        out.append(item(t, f"https://nvd.nist.gov/vuln/detail/{x['cveID']}", "CISA KEV (CC0)", x.get("dateAdded"), note))
    return out


def fda_food():
    data = getjson("https://api.fda.gov/food/enforcement.json?sort=report_date:desc&limit=%d" % PER_SECTOR)
    out = []
    for r in data.get("results", []):
        firm = clean(r.get("recalling_firm"), 60)
        if firm.isupper():
            firm = firm.title().replace("Llc", "LLC").replace("Inc", "Inc")
        why = clean(r.get("reason_for_recall"), 120)
        d = r.get("report_date", "")
        d = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else d
        out.append(item(f"{firm} recall: {why}", "https://www.fda.gov/safety/recalls-market-withdrawals-safety-alerts", "openFDA (CC0)", d, f"Class {r.get('classification','').replace('Class ','')} food recall · {clean(r.get('state'))}".strip(" ·")))
    return out


SKIP = re.compile(r"^(Main_Page|Special:|Wikipedia:|Portal:|File:|Help:|Talk:|Category:|Template:|User:|Deaths_in_|List_of_|Cleopatra|XXX|Pornhub|Xvideos|Bible|Google|YouTube|Facebook|ChatGPT$)", re.I)


def wiki_top():
    for back in (1, 2, 3):
        day = (NOW - dt.timedelta(days=back)).strftime("%Y/%m/%d")
        try:
            data = getjson(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{day}")
            break
        except Exception:
            data = None
    if not data:
        raise RuntimeError("no Wikimedia pageview data")
    arts = data["items"][0]["articles"]
    out = []
    for a in arts:
        name = a["article"]
        if SKIP.match(name) or a["views"] < 20000:
            continue
        title = name.replace("_", " ")
        out.append(item(title, "https://en.wikipedia.org/wiki/" + urllib.parse.quote(name), "Wikimedia pageviews (CC0)", day.replace("/", "-"), f"{a['views']:,} Wikipedia views in one day"))
        if len(out) >= PER_SECTOR:
            break
    return out


SECTORS = [
    ("tech", "Tech & AI", "New AI and machine learning research landing today.", [arxiv_ai]),
    ("business", "Business & Startups", "Companies filing to go public, plus federal small business rules.", [sec_s1, lambda: federal_register(["small-business-administration"], n=5)]),
    ("finance", "Finance & Markets", "Debt, securities, and consumer finance moves from Washington.", [treasury_debt, lambda: federal_register(["securities-and-exchange-commission", "consumer-financial-protection-bureau", "treasury-department"], n=9)]),
    ("realestate", "Real Estate", "Housing finance, HUD, and mortgage rule changes.", [lambda: federal_register(["housing-and-urban-development-department", "federal-housing-finance-agency"])]),
    ("legal", "Legal & Policy", "The most significant new federal rules and presidential actions.", [lambda: federal_register(significant=True, n=6), lambda: federal_register(doc_type="PRESDOCU", n=4)]),
    ("marketing", "Marketing & Creator", "Ad, endorsement, privacy, and platform rules from the FTC and FCC.", [lambda: federal_register(["federal-trade-commission", "federal-communications-commission"])]),
    ("ecommerce", "E-Commerce & Products", "Fresh consumer product recalls sellers and shoppers should know.", [cpsc_recalls]),
    ("cyber", "Cybersecurity", "Flaws attackers are exploiting right now, per CISA.", [cisa_kev]),
    ("health", "Health & Food", "Latest food recalls reported to the FDA.", [fda_food]),
    ("culture", "Culture & Viral", "What the internet is reading most on Wikipedia.", [wiki_top]),
]


def previous():
    try:
        return {s["key"]: s for s in getjson(SITE_URL + "/data/trends.json")["sectors"]}
    except Exception:
        return {}


def main():
    prev = previous()
    sectors, fresh = [], 0
    for key, label, blurb, fns in SECTORS:
        items, errs = [], []
        for fn in fns:
            try:
                items += fn()
            except Exception as e:
                errs.append(repr(e)[:160])
        status = "live"
        if not items and prev.get(key, {}).get("items"):
            items, status = prev[key]["items"], "kept from last update"
        if items:
            fresh += status == "live"
        print(f"{key:11s} {len(items):3d} items  {status}  {'; '.join(errs)}")
        sectors.append({"key": key, "label": label, "blurb": blurb, "status": status, "items": items[:PER_SECTOR]})
    empty = [s["key"] for s in sectors if not s["items"]]
    if empty or fresh < 6:
        sys.exit(f"Build stopped: empty sectors {empty}, only {fresh} sectors refreshed live. Site keeps its last published data.")
    data = {"site": SITE_NAME, "updated": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "sectors": sectors}
    render(data)


# ---------------------------------------------------------------- render
def esc(s):
    return html.escape(str(s or ""), quote=True)


def item_li(it, key, i):
    return (f'<li><a class="t" href="{esc(it["url"])}" rel="noopener" target="_blank">{esc(it["title"])}</a>'
            f'<span class="m">{esc(it["source"])}{" · " + esc(it["date"]) if it["date"] else ""}</span>'
            f'<a class="draft" href="/?s={key}&amp;i={i}">Draft a post</a></li>')


def render(data):
    if os.path.exists("dist"):
        shutil.rmtree("dist")
    shutil.copytree("site", "dist")
    os.makedirs("dist/data", exist_ok=True)
    with open("dist/data/trends.json", "w") as f:
        json.dump(data, f, separators=(",", ":"))
    upd = dt.datetime.strptime(data["updated"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    upd_txt = upd.strftime("%b %d, %Y %H:%M UTC")
    tpl = open("site/index.html").read()
    seo = "".join(f'<section class="seo-sec"><h2><a href="/{s["key"]}/">{esc(s["label"])}</a></h2><ol>' +
                  "".join(item_li(it, s["key"], i) for i, it in enumerate(s["items"][:5])) + "</ol></section>" for s in data["sectors"])
    page = (tpl.replace("{{UPDATED}}", esc(upd_txt)).replace("{{SEO_LISTS}}", seo)
               .replace("{{DATA}}", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
               .replace("{{SITE_URL}}", SITE_URL))
    open("dist/index.html", "w").write(page)
    sub = open("site/_sector.html").read()
    urls = [SITE_URL + "/", SITE_URL + "/sources/"]
    for s in data["sectors"]:
        os.makedirs(f"dist/{s['key']}", exist_ok=True)
        lis = "".join(item_li(it, s["key"], i) for i, it in enumerate(s["items"]))
        p = (sub.replace("{{LABEL}}", esc(s["label"])).replace("{{BLURB}}", esc(s["blurb"])).replace("{{KEY}}", s["key"])
                .replace("{{ITEMS}}", lis).replace("{{UPDATED}}", esc(upd_txt)).replace("{{SITE_URL}}", SITE_URL))
        open(f"dist/{s['key']}/index.html", "w").write(p)
        urls.append(f"{SITE_URL}/{s['key']}/")
    src = open("site/sources/index.html").read().replace("{{UPDATED}}", esc(upd_txt)).replace("{{SITE_URL}}", SITE_URL)
    open("dist/sources/index.html", "w").write(src)
    os.remove("dist/_sector.html")
    day = upd.strftime("%Y-%m-%d")
    open("dist/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' +
        "".join(f"<url><loc>{u}</loc><lastmod>{day}</lastmod></url>" for u in urls) + "</urlset>\n")
    open("dist/robots.txt", "w").write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print("built", sum(len(s["items"]) for s in data["sectors"]), "items,", len(urls), "pages")


if __name__ == "__main__":
    main()

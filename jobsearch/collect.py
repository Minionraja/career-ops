#!/usr/bin/env python3
"""Collect marketing jobs (last 14 days, India / Tamil Nadu focus) from many public sources.
Writes raw.json. Stdlib only."""
import json, re, time, html, random, sys, os, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
DAYS = int(os.environ.get("DAYS", 14))
CUTOFF = datetime.now(timezone.utc) - timedelta(days=DAYS)
jobs = {}  # key -> job


def get(url, timeout=25, tries=3, headers=None):
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    h.update(headers or {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (404, 400, 403):
                return None
            time.sleep(2 + i * 3 + random.random())
        except Exception:
            time.sleep(1 + i * 2)
    return None


def strip(s):
    s = re.sub(r"<(br|/p|/li|/h\d)[^>]*>", "\n", s or "", flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t]+", " ", html.unescape(s)).strip()


def parse_dt(s):
    if not s:
        return None
    try:
        s = s.replace("Z", "+00:00")
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        try:
            return datetime.fromtimestamp(float(s) / (1000 if float(s) > 1e11 else 1), timezone.utc)
        except Exception:
            return None


def add(source, title, company, location, url, posted, desc="", extra=None):
    if not title or not url:
        return
    d = parse_dt(posted) if isinstance(posted, str) or isinstance(posted, (int, float)) else posted
    if d and d < CUTOFF:
        return
    key = re.sub(r"\W+", "", (title + company).lower())[:80]
    j = jobs.get(key)
    rec = dict(source=source, title=title.strip(), company=(company or "").strip(), location=(location or "").strip(),
               url=url, posted=d.date().isoformat() if d else "", desc=desc or "")
    if extra:
        rec.update(extra)
    if j:
        j.setdefault("also", []).append({"source": source, "url": url})
        if len(rec["desc"]) > len(j["desc"]):
            j["desc"] = rec["desc"]
        return
    jobs[key] = rec


# ---------------------------------------------------------------- LinkedIn
LI_QUERIES = [
    "demand generation", "account based marketing", "ABM manager", "growth marketing", "B2B marketing",
    "B2B SaaS marketing", "marketing operations", "marketing automation", "email marketing",
    "SEO", "content marketing", "performance marketing", "digital marketing", "lead generation",
    "inbound marketing", "pipeline marketing", "event marketing", "field marketing", "HubSpot marketing",
    "Zoho marketing", "campaign manager marketing", "growth manager", "marketing manager",
    "senior marketing executive", "head of marketing", "product marketing", "CRM marketing",
    "paid media", "website conversion optimization", "marketing analyst", "revenue marketing",
    "outbound marketing", "SaaS growth", "digital marketing manager", "marketing lead",
]
LI_LOCS = [
    ("Chennai, Tamil Nadu, India", 9), ("Coimbatore, Tamil Nadu, India", 3), ("Madurai, Tamil Nadu, India", 2),
    ("Tiruchirappalli, Tamil Nadu, India", 2), ("Tamil Nadu, India", 6), ("India", 7),
    ("Bengaluru, Karnataka, India", 2), ("Hyderabad, Telangana, India", 2), ("Pune, Maharashtra, India", 1),
    ("Mumbai, Maharashtra, India", 1), ("Delhi, India", 1),
]


def li_search(q, loc, pages, remote=False):
    out = []
    for p in range(pages):
        url = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?" +
               urllib.parse.urlencode({"keywords": q, "location": loc, "f_TPR": f"r{DAYS*86400}", "start": p * 10,
                                       **({"f_WT": "2"} if remote else {})}))
        t = get(url)
        if not t:
            break
        cards = re.findall(r"<li>(.*?)</li>", t, flags=re.S)
        if not cards:
            break
        for c in cards:
            m = re.search(r'href="(https://[a-z.]*linkedin.com/jobs/view/[^"?]*-(\d+))', c)
            ti = re.search(r'base-search-card__title[^>]*>\s*(.*?)\s*</h3>', c, re.S)
            co = re.search(r'base-search-card__subtitle[^>]*>(.*?)</h4>', c, re.S)
            lo = re.search(r'job-search-card__location[^>]*>\s*(.*?)\s*</span>', c, re.S)
            dt = re.search(r'datetime="([^"]+)"', c)
            if m and ti:
                out.append(dict(id=m.group(2), url=m.group(1), title=strip(ti.group(1)),
                                company=strip(co.group(1)) if co else "", location=strip(lo.group(1)) if lo else "",
                                posted=dt.group(1) if dt else ""))
        time.sleep(0.4 + random.random() * 0.4)
        if len(cards) < 8:
            break
    return out


def li_detail(j):
    t = get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{j['id']}", tries=2)
    if not t:
        return j, ""
    m = re.search(r'show-more-less-html__markup[^>]*>(.*?)</div>', t, re.S)
    return j, strip(m.group(1)) if m else ""


def linkedin():
    tasks = []
    for q in LI_QUERIES:
        for loc, pages in LI_LOCS:
            tasks.append((q, loc, pages, False))
        tasks.append((q, "India", 3, True))  # remote India
    found = {}
    with ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(li_search, *t) for t in tasks]
        for n, f in enumerate(as_completed(futs)):
            try:
                for r in f.result():
                    found.setdefault(r["id"], r)
            except Exception as e:
                print("li err", e, file=sys.stderr)
            if n % 40 == 0:
                print(f"linkedin searches {n}/{len(tasks)} unique={len(found)}", flush=True)
    print("linkedin unique", len(found), flush=True)
    return list(found.values())


# ------------------------------------------------------------- ATS boards
SLUGS = """freshworks chargebee zoho kissflow uniphore zuora gupshup yellowai haptik darwinbox leadsquared
mindtickle whatfix browserstack postman razorpay cleartax clevertap moengage webengage netcore sprinklr zenoti
zendesk hubspot salesforce atlassian twilio sendgrid mailchimp intercom gitlab elastic hashicorp datadog
okta stripe notion figma canva airtable asana monday miro loom gong outreach salesloft apollo zoominfo
6sense demandbase rollworks terminus drift qualified clari highspot seismic showpad uberflip
paypal coursera udemy upgrad simplilearn vedantu byjus unacademy phonepe cred groww zerodha meesho
swiggy zomato nykaa lenskart urbancompany freshdesk bounce ather ola cars24 spinny dream11 mpl
pepperfry mobikwik paytm juspay setu slice jupiter open fi navi cashfree pinelabs zeta
amagi zeotap qubole icertis druva nutanix sumologic thoughtspot cohesity rubrik netskope
sigmoid fractal tigeranalytics latentview mu-sigma tredence thoughtworks publicissapient epam
hashedin kaleyra exotel ozonetel knowlarity servetel myoperator lensa interviewbit scaler
zeta draup observe-ai gainsight chargebee vymo capillary maropost unbxd wizrocket
bigcommerce shopify squarespace wix webflow contentful sanity strapi automattic""".split()


def gh(slug):
    t = get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true", tries=1)
    if not t:
        return 0
    n = 0
    for x in json.loads(t).get("jobs", []):
        loc = (x.get("location") or {}).get("name", "")
        if india_or_remote(loc):
            add("Greenhouse", x["title"], slug, loc, x["absolute_url"], x.get("updated_at") or x.get("first_published"),
                strip(html.unescape(x.get("content", ""))))
            n += 1
    return n


def lever(slug):
    t = get(f"https://api.lever.co/v0/postings/{slug}?mode=json", tries=1)
    if not t:
        return 0
    n = 0
    try:
        data = json.loads(t)
    except Exception:
        return 0
    for x in data if isinstance(data, list) else []:
        loc = (x.get("categories") or {}).get("location", "") or ""
        if india_or_remote(loc):
            add("Lever", x["text"], slug, loc, x["hostedUrl"], x.get("createdAt"), x.get("descriptionPlain", ""))
            n += 1
    return n


def ashby(slug):
    t = get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=false", tries=1)
    if not t:
        return 0
    n = 0
    for x in json.loads(t).get("jobs", []):
        loc = x.get("location", "") or ""
        secondary = " ".join(s.get("location", "") for s in x.get("secondaryLocations", []) or [])
        if india_or_remote(loc + " " + secondary):
            add("Ashby", x["title"], slug, loc, x["jobUrl"], x.get("publishedAt"), x.get("descriptionPlain", ""))
            n += 1
    return n


def smartrec(slug):
    t = get(f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&country=in", tries=1)
    if not t:
        return 0
    n = 0
    for x in json.loads(t).get("content", []):
        loc = x.get("location", {})
        l = ", ".join(filter(None, [loc.get("city"), loc.get("region"), loc.get("country", "").upper()]))
        add("SmartRecruiters", x["name"], x["company"]["name"], l,
            f"https://jobs.smartrecruiters.com/{slug}/{x['id']}", x.get("releasedDate"), "")
        n += 1
    return n


def india_or_remote(loc):
    l = (loc or "").lower()
    return any(k in l for k in ["india", "chennai", "tamil", "coimbatore", "bengaluru", "bangalore", "hyderabad",
                                "mumbai", "pune", "delhi", "gurgaon", "gurugram", "noida", "remote", "anywhere",
                                "apac", "kolkata", "kochi", "madurai", "trichy"])


def ats():
    slugs = sorted(set(SLUGS))
    res = {}
    with ThreadPoolExecutor(10) as ex:
        futs = {ex.submit(fn, s): (fn.__name__, s) for s in slugs for fn in (gh, lever, ashby, smartrec)}
        for f in as_completed(futs):
            try:
                n = f.result()
                if n:
                    res[futs[f]] = n
            except Exception:
                pass
    print("ATS boards with India/remote jobs:", len(res), "total jobs:", sum(res.values()), flush=True)


# ------------------------------------------------------- remote job boards
def remote_boards():
    t = get("https://remotive.com/api/remote-jobs?category=marketing")
    for x in (json.loads(t).get("jobs", []) if t else []):
        add("Remotive", x["title"], x["company_name"], x.get("candidate_required_location", ""), x["url"],
            x.get("publication_date"), strip(x.get("description", "")))
    for cat in ("marketing", "sales"):
        t = get(f"https://jobicy.com/api/v2/remote-jobs?count=100&industry={cat}")
        for x in (json.loads(t).get("jobs", []) if t else []):
            add("Jobicy", x["jobTitle"], x["companyName"], x.get("jobGeo", ""), x["url"], x.get("pubDate", "").replace(" ", "T"),
                strip(x.get("jobDescription", "")))
    for p in range(1, 4):
        t = get(f"https://himalayas.app/jobs/api?limit=100&offset={(p-1)*100}")
        for x in (json.loads(t).get("jobs", []) if t else []):
            add("Himalayas", x["title"], x.get("companyName", ""), ", ".join(x.get("locationRestrictions") or ["Worldwide"]),
                x.get("applicationLink") or x.get("guid"), x.get("pubDate"), strip(x.get("description", "")))
    for p in range(1, 6):
        t = get(f"https://www.arbeitnow.com/api/job-board-api?page={p}")
        for x in (json.loads(t).get("data", []) if t else []):
            add("Arbeitnow", x["title"], x["company_name"], x.get("location", "") + (" remote" if x.get("remote") else ""),
                x["url"], x.get("created_at"), strip(x.get("description", "")))
    t = get("https://weworkremotely.com/categories/remote-sales-and-marketing-jobs.rss")
    for it in re.findall(r"<item>(.*?)</item>", t or "", re.S):
        g = lambda tag: (re.search(rf"<{tag}>(.*?)</{tag}>", it, re.S) or [None, ""])[1]
        ti = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", g("title")))
        co, _, ti2 = ti.partition(": ")
        try:
            d = datetime.strptime(g("pubDate"), "%a, %d %b %Y %H:%M:%S %z")
        except Exception:
            d = None
        add("WeWorkRemotely", ti2 or ti, co, re.sub(r"<!\[CDATA\[|\]\]>", "", g("region")) or "Remote",
            g("link"), d, strip(re.sub(r"<!\[CDATA\[|\]\]>", "", g("description"))))
    print("remote boards done, total", len(jobs), flush=True)


def main():
    remote_boards()
    ats()
    li = linkedin()
    # description fetch for LinkedIn, in parallel
    with ThreadPoolExecutor(6) as ex:
        for n, (j, desc) in enumerate(ex.map(li_detail, li)):
            add("LinkedIn", j["title"], j["company"], j["location"], j["url"], j["posted"], desc)
            if n % 200 == 0:
                print(f"details {n}/{len(li)}", flush=True)
    json.dump(list(jobs.values()), open("raw.json", "w"))
    print("TOTAL", len(jobs))


if __name__ == "__main__":
    main()

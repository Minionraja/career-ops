#!/usr/bin/env python3
"""Discover company career boards (ATS APIs + careers-page crawl) and pull recent jobs. -> raw_sites.json, companies_resolved.json"""
import json, re, sys, html, os
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlparse
os.environ.setdefault("DAYS", "21")
import collect
from collect import get, add, strip, india_or_remote

comps = json.load(open("companies.json"))


def slugs(name):
    n = re.sub(r"\b(pvt|private|ltd|limited|inc|llc|technologies|technology|solutions|systems|india|global|corporation|corp|group|services)\b\.?", "", name.lower())
    n = re.sub(r"[^a-z0-9 ]", " ", n).split()
    out = []
    if n:
        out += ["".join(n), "-".join(n), n[0]] if len(n) > 1 else [n[0]]
    full = re.sub(r"[^a-z0-9]", "", name.lower())
    out += [full]
    return list(dict.fromkeys(s for s in out if len(s) > 2))


def j(t):
    try:
        return json.loads(t) if t else None
    except Exception:
        return None


def p_gh(s, c):
    d = j(get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true", tries=1))
    n = 0
    for x in (d or {}).get("jobs", []):
        loc = (x.get("location") or {}).get("name", "")
        if india_or_remote(loc):
            add("Company site (Greenhouse)", x["title"], c, loc, x["absolute_url"], x.get("first_published") or x.get("updated_at"), strip(html.unescape(x.get("content", "")))); n += 1
    return "greenhouse", n, (d is not None)


def p_lever(s, c):
    d = j(get(f"https://api.lever.co/v0/postings/{s}?mode=json", tries=1))
    n = 0
    for x in d if isinstance(d, list) else []:
        loc = (x.get("categories") or {}).get("location", "") or ""
        if india_or_remote(loc):
            add("Company site (Lever)", x["text"], c, loc, x["hostedUrl"], x.get("createdAt"), x.get("descriptionPlain", "")); n += 1
    return "lever", n, isinstance(d, list)


def p_ashby(s, c):
    d = j(get(f"https://api.ashbyhq.com/posting-api/job-board/{s}", tries=1))
    n = 0
    for x in (d or {}).get("jobs", []):
        loc = (x.get("location") or "") + " " + " ".join(z.get("location", "") for z in x.get("secondaryLocations") or [])
        if india_or_remote(loc):
            add("Company site (Ashby)", x["title"], c, x.get("location", ""), x["jobUrl"], x.get("publishedAt"), x.get("descriptionPlain", "")); n += 1
    return "ashby", n, d is not None


def p_sr(s, c):
    d = j(get(f"https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=100&country=in", tries=1))
    n = 0
    for x in (d or {}).get("content", []):
        l = x.get("location", {})
        add("Company site (SmartRecruiters)", x["name"], x["company"]["name"], ", ".join(filter(None, [l.get("city"), l.get("region"), l.get("country", "").upper()])),
            f"https://jobs.smartrecruiters.com/{s}/{x['id']}", x.get("releasedDate"), ""); n += 1
    return "smartrecruiters", n, bool(d and d.get("totalFound"))


def p_workable(s, c):
    d = j(get(f"https://apply.workable.com/api/v1/widget/accounts/{s}?details=true", tries=1))
    n = 0
    for x in (d or {}).get("jobs", []):
        loc = ", ".join(filter(None, [x.get("city"), x.get("state"), x.get("country")]))
        if india_or_remote(loc) or x.get("telecommuting"):
            add("Company site (Workable)", x["title"], c, loc, x.get("url") or x.get("shortlink"), x.get("published_on") or x.get("created_at"), strip(x.get("description", ""))); n += 1
    return "workable", n, d is not None


def p_recruitee(s, c):
    d = j(get(f"https://{s}.recruitee.com/api/offers/", tries=1))
    n = 0
    for x in (d or {}).get("offers", []):
        loc = x.get("location") or ", ".join(filter(None, [x.get("city"), x.get("country")]))
        if india_or_remote(loc) or x.get("remote"):
            add("Company site (Recruitee)", x["title"], c, loc, x["careers_url"], x.get("published_at") or x.get("created_at"), strip(x.get("description", ""))); n += 1
    return "recruitee", n, d is not None


PROBES = [p_gh, p_lever, p_ashby, p_sr, p_workable, p_recruitee]
ATS_RE = [
    ("greenhouse", r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([a-z0-9_-]+)", p_gh),
    ("lever", r"jobs\.lever\.co/([a-z0-9_-]+)", p_lever),
    ("ashby", r"jobs\.ashbyhq\.com/([a-z0-9_.-]+)", p_ashby),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([A-Za-z0-9_-]+)", p_sr),
    ("workable", r"apply\.workable\.com/([a-z0-9_-]+)", p_workable),
    ("recruitee", r"([a-z0-9-]+)\.recruitee\.com", p_recruitee),
]
OTHER_ATS = {"freshteam": r"[a-z0-9-]+\.freshteam\.com", "zoho recruit": r"[a-z0-9-]+\.zohorecruit\.(?:com|in)|careers\.zohocorp\.com", "keka": r"[a-z0-9-]+\.keka\.com/careers",
             "darwinbox": r"[a-z0-9-]+\.darwinbox\.(?:in|com)", "workday": r"[a-z0-9-]+\.wd\d\.myworkdayjobs\.com", "oracle hcm": r"[a-z0-9-]+\.oraclecloud\.com/hcmUI", "icims": r"[a-z0-9-]+\.icims\.com",
             "successfactors": r"successfactors\.(?:com|eu)", "jobvite": r"jobs\.jobvite\.com", "bamboohr": r"[a-z0-9-]+\.bamboohr\.com", "teamtailor": r"[a-z0-9-]+\.teamtailor\.com", "pinpoint": r"[a-z0-9-]+\.pinpointhq\.com"}


def resolve(c):
    name = c["name"]; res = dict(c, ats=[], domain=None, careers_url=None, other_ats=None, jobs=0)
    # 1. ATS APIs by name guess
    for s in slugs(name)[:3]:
        for fn in PROBES:
            try:
                kind, n, exists = fn(s, name)
            except Exception:
                continue
            if exists:
                res["ats"].append(f"{kind}:{s}"); res["jobs"] += n
        if res["ats"]:
            break
    # 2. domain + careers page crawl
    first = slugs(name)[0] if slugs(name) else ""
    home = None
    for dom in ([name.lower().replace(" ", "")] if "." in name else []) + [f"{s}.{tld}" for s in slugs(name)[:2] for tld in ("com", "in", "io", "ai", "co")]:
        if "." in name and dom != name.lower().replace(" ", ""):
            pass
        t = get(f"https://www.{dom}/", timeout=8, tries=1) or get(f"https://{dom}/", timeout=8, tries=1)
        if t and first[:5] in re.sub(r"[^a-z0-9]", "", t.lower()[:6000]):
            home = (dom, t); break
    if home:
        dom, t = home; res["domain"] = dom
        links = re.findall(r'href="([^"#]+)"[^>]*>\s*(?:<[^>]+>\s*)*(?:careers?|jobs?|join us|work with us|we.?re hiring|openings)\b', t, re.I)
        cands = [urljoin(f"https://{dom}/", l) for l in links[:2]] or [f"https://{dom}/careers", f"https://www.{dom}/careers"]
        for cu in cands:
            pg = get(cu, timeout=10, tries=1)
            if not pg:
                continue
            res["careers_url"] = cu
            for kind, rx, fn in ATS_RE:
                for slug in dict.fromkeys(re.findall(rx, pg)):
                    if slug in ("embed", "api", "v1") or f"{kind}:{slug}" in res["ats"]:
                        continue
                    try:
                        k, n, ex = fn(slug, name)
                    except Exception:
                        continue
                    if ex:
                        res["ats"].append(f"{k}:{slug}"); res["jobs"] += n
            for o, rx in OTHER_ATS.items():
                if re.search(rx, pg, re.I):
                    res["other_ats"] = o
            for blk in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', pg, re.S):
                d = j(blk)
                for x in (d if isinstance(d, list) else [d]):
                    if isinstance(x, dict) and x.get("@type") == "JobPosting":
                        loc = x.get("jobLocation"); loc = loc[0] if isinstance(loc, list) and loc else loc
                        a = (loc or {}).get("address", {}) if isinstance(loc, dict) else {}
                        add("Company site (careers page)", x.get("title", ""), name, f"{a.get('addressLocality','')}, {a.get('addressCountry','')}", x.get("url") or cu, x.get("datePosted"), strip(x.get("description", ""))); res["jobs"] += 1
            break
    return res


def main():
    out = []
    with ThreadPoolExecutor(24) as ex:
        futs = [ex.submit(resolve, c) for c in comps]
        for n, f in enumerate(as_completed(futs)):
            try:
                out.append(f.result())
            except Exception as e:
                print("err", e, file=sys.stderr)
            if n % 50 == 0:
                print(f"{n}/{len(comps)} jobs so far {len(collect.jobs)}", flush=True)
    json.dump(out, open("companies_resolved.json", "w"), indent=0)
    json.dump(list(collect.jobs.values()), open("raw_sites.json", "w"))
    print("resolved w/ ATS:", sum(1 for o in out if o["ats"]), "w/ careers page:", sum(1 for o in out if o["careers_url"]), "jobs:", len(collect.jobs))


if __name__ == "__main__":
    main()

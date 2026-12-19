#!/usr/bin/env python3
"""Shine.com public search API -> raw_shine.json"""
import json, os, re, sys, urllib.parse, html
os.environ.setdefault("DAYS", "21")
from concurrent.futures import ThreadPoolExecutor
import collect
from collect import get, add, strip

QS = ["demand generation", "account based marketing", "abm", "growth marketing", "b2b marketing", "saas marketing", "marketing operations",
      "marketing automation", "email marketing", "seo", "content marketing", "performance marketing", "digital marketing", "lead generation",
      "inbound marketing", "event marketing", "field marketing", "hubspot", "zoho crm marketing", "campaign manager", "growth manager",
      "marketing manager", "senior marketing executive", "product marketing", "crm marketing", "paid media", "social media marketing",
      "marketing lead", "brand marketing", "marketing analyst"]
LOCS = ["chennai", "coimbatore", "madurai", "tiruchirappalli", "salem", "bangalore", "hyderabad", "mumbai", "pune", "delhi", "noida", "gurgaon",
        "ahmedabad", "kochi", "kolkata", "jaipur", "indore", "chandigarh", "thiruvananthapuram", "work from home"]


def run(q, loc):
    out = []
    pages = 5 if loc in ("chennai", "coimbatore") else 2
    for p in range(1, pages + 1):
        t = get("https://www.shine.com/api/v2/search/simple/?" + urllib.parse.urlencode({"q": q, "loc": loc, "page": p}), tries=2)
        try:
            d = json.loads(t)
        except Exception:
            break
        r = d.get("results") or []
        out += r
        if not d.get("next") or not r:
            break
    return out


def main():
    tasks = [(q, l) for q in QS for l in LOCS]
    n = 0
    with ThreadPoolExecutor(8) as ex:
        for res in ex.map(lambda a: run(*a), tasks):
            n += 1
            for x in res:
                locs = x.get("jLoc") or []
                add("Shine", x.get("jJT", ""), x.get("jCName", ""), ", ".join(locs[:3]) if isinstance(locs, list) else str(locs),
                    "https://www.shine.com/jobs/" + x.get("jSlug", ""), x.get("jPDate"), x.get("jJD", ""), {"exp": x.get("jExp", "")})
            if n % 60 == 0:
                print(f"shine {n}/{len(tasks)} jobs={len(collect.jobs)}", flush=True)
    json.dump(list(collect.jobs.values()), open("raw_shine.json", "w"))
    print("TOTAL", len(collect.jobs))


if __name__ == "__main__":
    main()

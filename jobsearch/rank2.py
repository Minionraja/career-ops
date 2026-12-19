#!/usr/bin/env python3
"""Rank raw.json against Gokula's resume -> ranked.json (top 1000)."""
import json, re
from datetime import date


# (regex, weight) built from the resume
SKILLS = [
    (r"demand gen", 6), (r"account[- ]based|\babm\b", 6), (r"b2b", 4), (r"saas", 4), (r"pipeline", 4),
    (r"growth marketing|growth (manager|executive|lead)", 5), (r"inbound", 3), (r"outbound", 2),
    (r"marketing operations|marketing ops|revops|revenue operations", 4), (r"marketing automation", 4),
    (r"email marketing|email campaign|nurtur", 3), (r"\bseo\b|search engine optim", 4), (r"content (marketing|strategy)", 3),
    (r"performance marketing|paid (ads|media|search|social)|ppc|google ads|linkedin ads", 3),
    (r"event marketing|webinar|field marketing", 2), (r"\bcrm\b", 3), (r"\bmql\b|\bsql\b|lead scoring", 3),
    (r"hubspot|zoho|brevo|marketo|pardot|salesforce", 3), (r"wordpress|landing page|\bcro\b|conversion rate", 3),
    (r"icp|ideal customer", 3), (r"lead gen", 4), (r"campaign", 2), (r"c-?level|stakeholder", 1),
    (r"cross[- ]functional", 1), (r"analytics|reporting|attribution|ga4|google analytics", 2),
]
TITLE_TERMS = [
    (r"demand gen", 30), (r"account[- ]based|\babm\b", 30), (r"growth", 24), (r"marketing operations|marketing ops|revops", 24),
    (r"marketing automation|email marketing|crm marketing|lifecycle", 22), (r"\bseo\b", 18), (r"content", 14),
    (r"performance|paid|ppc|sem\b", 15), (r"lead gen", 22), (r"digital marketing", 20), (r"b2b", 14), (r"saas", 10),
    (r"inbound|outbound|pipeline", 16), (r"field marketing|event", 12), (r"campaign", 14), (r"marketing", 18),
    (r"product marketing", 10),
]
NON_MARKETING = r"(software|developer|engineer|devops|data scientist|java|python|react|designer|ui/ux|accountant|nurse|driver|" \
                r"recruiter|hr |human resources|customer support|customer success|support engineer|sales (executive|representative|development)|" \
                r"business development|bdr\b|sdr\b|telecaller|tele-?sales|relationship manager|field sales|qa\b|tester|analyst, (data|financ)|" \
                r"video editor|graphic|content writer intern|intern\b|trainee|teacher|faculty|counsel)"
MARKETING_GATE = r"(marketing|growth|demand|abm|seo|lead gen|campaign|content|brand|revops|digital|performance)"
SENIOR_OK = r"(senior|sr\.?|lead|manager|specialist|executive|associate manager|strategist|owner|principal)"
TOO_SENIOR = r"(vice president|\bvp\b|chief|\bcmo\b|director|head of|svp|general manager)"
TOO_JUNIOR = r"(intern|trainee|fresher|junior|entry|jr\.?)"

TN = ["chennai", "tamil nadu", "coimbatore", "madurai", "tiruchirappalli", "trichy", "salem", "hosur", "tirunelveli", "vellore", "erode", "tiruppur"]
IN = ["india", "bengaluru", "bangalore", "hyderabad", "mumbai", "pune", "delhi", "gurgaon", "gurugram", "noida", "kolkata", "kochi", "ahmedabad"]



import glob, sys
from collections import Counter

REMOTE_OK = ["remote", "work from home", "wfh", "anywhere", "pan india"]
CHENNAI = ["chennai", "madras"]
BH = ["bengaluru", "bangalore", "hyderabad", "secunderabad"]


def locinfo(job):
    l = (job["location"] + " " + job["title"]).lower()
    remote = any(k in l for k in REMOTE_OK)
    indian = "india" in l or any(k in l for k in TN + IN + ["haryana", "karnataka", "telangana", "maharashtra", "uttar pradesh", "gujarat", "kerala", "rajasthan", "west bengal"])
    if any(k in l for k in CHENNAI):
        return 1, 17, "Chennai"
    if remote and (indian or "apac" in l or "asia" in l or "worldwide" in l or "anywhere" in l or "global" in l) and not re.search(r"(united states|usa|uk\b|united kingdom|europe|canada|germany|emea|latam)", l.replace("india","")):
        return 1, 12, "Remote"
    if any(k in l for k in BH):
        return 2, 8, "Bengaluru/Hyderabad"
    if any(k in l for k in TN):
        return 3, 14, "Other Tamil Nadu"
    if indian:
        return 3, 5, "Other India"
    return None


def score(j, adjacent_ok=False):
    li = locinfo(j)
    if not li:
        return None
    tier, ls, region = li
    title = j["title"].lower()
    desc = (j["desc"] or "").lower()[:6000]
    if re.search(NON_MARKETING, title) and not re.search(r"marketing|growth|demand|abm|seo", title):
        return None
    if not re.search(MARKETING_GATE, title):
        return None
    tt = [w for p, w in TITLE_TERMS if re.search(p, title)]
    t = min(40, max(tt or [0]) + 0.15 * sum(tt))
    hits = [(p, w) for p, w in SKILLS if re.search(p, desc)]
    d_raw = sum(w for p, w in hits)
    d = 35 * min(1, d_raw / 38) if desc else 12
    if re.search(TOO_JUNIOR, title):
        sen = -6
    elif re.search(TOO_SENIOR, title):
        sen = 2
    elif re.search(SENIOR_OK, title):
        sen = 10
    else:
        sen = 6
    ex = j.get("exp", "")
    m = re.search(r"(\d+)\s*(?:\+|-|to|–)?\s*(\d+)?\s*(?:\+)?\s*(?:years|yrs)", desc + " " + ex)
    yrs = ""
    if m:
        lo = int(m.group(1)); hi = int(m.group(2)) if m.group(2) else lo
        yrs = f"{lo}-{hi}y" if hi != lo else f"{lo}y+"
        if lo <= 6 <= max(hi, lo + 3):
            sen += 3
        elif lo >= 10:
            sen -= 5
    age = (date.today() - date.fromisoformat(j["posted"])).days if j["posted"] else 10
    rec = max(0, 5 - age * 0.25)
    direct = 3 if j["source"].startswith("Company site") else 0
    total = min(100, t + d + sen + ls + rec + direct)
    why = [re.sub(r"\\b|\(.*", "", p)[:18] for p, w in sorted(hits, key=lambda x: -x[1])[:5]]
    return dict(score=round(total, 1), tier=tier, region=region, yrs=yrs, matched=[h for h in why if h])


def load():
    merged = {}
    for f in ("raw.json", "raw_li.json", "raw_sites.json", "raw_shine.json"):
        try:
            data = json.load(open(f))
        except FileNotFoundError:
            print("missing", f); continue
        for j in data:
            if not j["posted"] or (date.today() - date.fromisoformat(j["posted"])).days > 21:
                continue
            key = re.sub(r"\W+", "", (j["title"] + j["company"]).lower())[:80]
            k = merged.get(key)
            if k:
                k.setdefault("also", []).append({"source": j["source"], "url": j["url"]})
                if j["source"].startswith("Company site") and not k["source"].startswith("Company site"):
                    k["also"].append({"source": k["source"], "url": k["url"]}); k["source"], k["url"] = j["source"], j["url"]
                if len(j["desc"]) > len(k["desc"]):
                    k["desc"] = j["desc"]
                k.setdefault("exp", j.get("exp", ""))
            else:
                merged[key] = j
    return list(merged.values())


raw = load()
out = []
for j in raw:
    s = score(j)
    if not s:
        continue
    if s["tier"] in (1, 2) and s["score"] < 60:
        continue
    j = {k: v for k, v in j.items() if k != "desc"} | s | {"snippet": (j["desc"] or "")[:280]}
    out.append(j)
out.sort(key=lambda x: (x["tier"], -x["score"]))
LIMIT = 3000
top = out[:LIMIT]
for i, j in enumerate(top, 1):
    j["rank"] = i
json.dump(top, open("ranked.json", "w"))
json.dump(top, open("public/ranked.json", "w"))
print("merged", len(raw), "kept", len(out), "listed", len(top))
print("tiers", Counter(j["tier"] for j in top)); print("regions", Counter(j["region"] for j in top))
print("sources", Counter(j["source"] for j in top))
for j in top[:10]:
    print(j["rank"], j["tier"], j["score"], j["title"], "|", j["company"], "|", j["location"], "|", j["source"])

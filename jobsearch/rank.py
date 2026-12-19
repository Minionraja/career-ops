#!/usr/bin/env python3
"""Rank raw.json against Gokula's resume -> ranked.json (top 1000)."""
import json, re
from datetime import date

raw = json.load(open("raw.json"))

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


def loc_score(job):
    l = job["location"].lower() + " " + job["title"].lower()
    if any(k in l for k in TN):
        return (17 if "chennai" in l else 16), "Tamil Nadu"
    if "remote" in l and ("india" in l or any(k in l for k in IN)):
        return 11, "Remote India"
    if any(k in l for k in IN):
        return 6, "India (other)"
    if any(k in l for k in ["anywhere", "worldwide", "apac", "asia", "global"]):
        return 4, "Remote (global/APAC)"
    return 0, "Other"


def score(j):
    title = j["title"].lower()
    desc = (j["desc"] or "").lower()[:6000]
    ls, region = loc_score(j)
    if region == "Other":
        return None
    if re.search(NON_MARKETING, title) and not re.search(r"marketing|growth|demand|abm|seo", title):
        return None
    if not re.search(MARKETING_GATE, title):
        return None
    t = min(40, max([w for p, w in TITLE_TERMS if re.search(p, title)] or [0]) + 0.15 * sum(w for p, w in TITLE_TERMS if re.search(p, title)))
    hits = [(p, w) for p, w in SKILLS if re.search(p, desc)]
    d_raw = sum(w for p, w in hits)
    d = 35 * min(1, d_raw / 38) if desc else 12  # no description -> neutral-low
    sen = 0
    if re.search(TOO_JUNIOR, title):
        sen = -6
    elif re.search(TOO_SENIOR, title):
        sen = 1 if "head of" in title or "director" in title else -4
        sen = 2
    elif re.search(SENIOR_OK, title):
        sen = 10
    else:
        sen = 6
    # years of experience fit (resume: 6 yrs)
    m = re.search(r"(\d+)\s*(?:\+|-|to|–)?\s*(\d+)?\s*(?:\+)?\s*(?:years|yrs)", desc)
    yrs = ""
    if m:
        lo = int(m.group(1)); hi = int(m.group(2)) if m.group(2) else lo
        yrs = f"{lo}-{hi}y" if hi != lo else f"{lo}y+"
        if lo <= 6 <= max(hi, lo + 3):
            sen += 3
        elif lo >= 10:
            sen -= 5
    age = (date.today() - date.fromisoformat(j["posted"])).days if j["posted"] else 7
    rec = max(0, 5 - age * 0.35)
    total = t + d + sen + ls + rec
    why = [re.sub(r"\\b|\(.*", "", p)[:18] for p, w in sorted(hits, key=lambda x: -x[1])[:5]]
    return dict(score=round(min(100, total), 1), region=region, yrs=yrs, matched=[h for h in why if h])


out = []
for j in raw:
    s = score(j)
    if s:
        j = {k: v for k, v in j.items() if k != "desc"} | s | {"snippet": (j["desc"] or "")[:280]}
        out.append(j)
out.sort(key=lambda x: -x["score"])
top = out[:1000]
for i, j in enumerate(top, 1):
    j["rank"] = i
json.dump(top, open("ranked.json", "w"))
from collections import Counter
print("raw", len(raw), "relevant", len(out), "shortlisted", len(top))
print(Counter(j["region"] for j in top)); print(Counter(j["source"] for j in top))
for j in top[:15]:
    print(j["rank"], j["score"], j["title"], "|", j["company"], "|", j["location"], "|", j["source"])

"""Find a likely hiring manager and a recruiter for top jobs, using Hunter's free plan
(50 credits/month; a credit is spent only when an email is found). Results go to the
Contacts tab and to the Contact column of each matching job.
Free extra: emails written inside Hacker News posts are added without using credits."""
import os
import re
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo
import requests

API = "https://api.hunter.io/v2"
NY = ZoneInfo("America/New_York")
ATS_HOSTS = ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "linkedin.com", "indeed.com",
             "myworkdayjobs.com", "smartrecruiters.com", "icims.com", "jobvite.com", "google.com",
             "ycombinator.com", "paylocity.com", "bamboohr.com", "rippling.com", "breezy.hr", "dover.com")
# who is most likely the hiring manager for AI / FDE / SDE roles, best first
MANAGER_HINTS = ["head of ai", "ai", "machine learning", "ml", "forward deployed", "solutions",
                 "engineering manager", "head of engineering", "vp engineering", "vp of engineering",
                 "director of engineering", "cto", "chief technology", "founder", "co-founder", "engineering"]
RECRUITER_HINTS = ["technical recruit", "recruit", "talent", "people"]


def _rank(position, hints):
    p = (position or "").lower()
    for i, h in enumerate(hints):
        if re.search(r"(?<![a-z])" + re.escape(h) + r"(?![a-z])", p):
            return i
    return len(hints)


def company_domain(url):
    host = (urlparse(url or "").hostname or "").lower()
    if not host or any(host.endswith(h) for h in ATS_HOSTS):
        return None
    parts = host.split(".")
    return ".".join(parts[-3:]) if len(parts) > 2 and parts[-2] in ("co", "com") and len(parts[-1]) == 2 else ".".join(parts[-2:])


def credits_left(key):
    """Free call. Returns None if the answer can't be read; Hunter itself refuses calls past the limit."""
    try:
        req = requests.get(f"{API}/account", params={"api_key": key}, timeout=20).json()["data"]["requests"]
        c = req.get("credits") or req.get("searches")
        return float(c["available"]) - float(c["used"])
    except Exception:
        return None


def domain_search(key, domain, company, **filters):
    params = {"api_key": key, "type": "personal", "limit": filters.pop("limit", 2), **filters}
    params.update({"domain": domain} if domain else {"company": company})
    r = requests.get(f"{API}/domain-search", params=params, timeout=30)
    if not r.ok:
        print(f"hunter: domain-search {params.get('domain') or params.get('company')} -> {r.status_code} {r.text[:150]}")
        return [], None, None
    d = r.json().get("data") or {}
    return d.get("emails") or [], d.get("pattern"), d.get("domain")


def _person(e, kind):
    name = " ".join(x for x in (e.get("first_name"), e.get("last_name")) if x)
    ver = (e.get("verification") or {}).get("status") or ""
    return {"name": name or "(no name)", "role": e.get("position") or kind, "email": e.get("value", ""),
            "verified": f"{ver or 'unverified'} ({e.get('confidence', '?')}%)",
            "linkedin": e.get("linkedin") or "", "kind": kind}


def find_for_company(key, company, url):
    domain = company_domain(url)
    people, pattern = [], None
    # Hunter departments: "it" holds engineering; "executive" catches founders/CTOs at startups.
    found, pattern, domain = domain_search(key, domain, company, department="it",
                                           seniority="senior,executive", limit=2)
    found += domain_search(key, domain, company, department="executive", limit=1)[0]
    found.sort(key=lambda e: _rank(e.get("position"), MANAGER_HINTS))
    if found:
        people.append(_person(found[0], "Hiring manager (likely)"))
    rec, p2, _ = domain_search(key, domain, company, department="hr", limit=1)
    rec.sort(key=lambda e: _rank(e.get("position"), RECRUITER_HINTS))
    if rec:
        people.append(_person(rec[0], "Recruiter"))
    return people, pattern or p2, domain


def run(sh, min_score=8, per_run=2):
    """Look up contacts for the best jobs that don't have one yet."""
    jobs_ws, contacts_ws = sh.worksheet("Jobs"), sh.worksheet("Contacts")
    rows = jobs_ws.get_all_values()
    have = {r[0].strip().lower() for r in contacts_ws.get_all_values()[1:] if r}
    todo = {}
    for i, r in enumerate(rows[1:], start=2):
        r += [""] * (16 - len(r))
        company, title, url, score, status, contact = r[3], r[4], r[8], r[9], r[10], r[12]
        try:
            score = float(score)
        except ValueError:
            continue
        if contact or status not in ("New", "Applied") or score < min_score or company.lower() in have:
            continue
        todo.setdefault(company, {"title": title, "url": url, "rows": [], "score": score})["rows"].append(i)
    key = os.environ.get("HUNTER_API_KEY")
    if not key:
        print("hunter: HUNTER_API_KEY not set — skipping contact lookup")
        return
    if not todo:
        print(f"hunter: no jobs need a contact (score >= {min_score}, status New/Applied, no contact yet)")
        return
    now = datetime.now(NY).strftime("%Y-%m-%d")
    for company, info in sorted(todo.items(), key=lambda kv: -kv[1]["score"])[:per_run]:
        left = credits_left(key)
        if left is not None and left < 4:
            print("hunter: monthly credits used up, stopping")
            break
        print(f"hunter: looking up {company} (credits left: {left if left is not None else 'unknown'})")
        people, pattern, domain = find_for_company(key, company, info["url"])
        note = f"Email pattern: {pattern}@{domain}" if pattern and domain else ""
        if people:
            contacts_ws.append_rows([[company, info["title"], p["name"], p["role"], p["email"], p["verified"],
                                      "Hunter", p["linkedin"], "", "", note] for p in people],
                                    value_input_option="RAW")
            summary = "; ".join(f"{p['name']} ({p['role']}) {p['email']}" for p in people)
        else:
            contacts_ws.append_row([company, info["title"], "", "", "", "", "Hunter", "", "", "",
                                    (note + ". " if note else "") + "No names found — look up the AI/engineering "
                                    "lead on LinkedIn and use the pattern."], value_input_option="RAW")
            summary = "Not found — see Contacts tab"
        jobs_ws.batch_update([{"range": f"M{r}", "values": [[summary]]} for r in info["rows"]])
        print(f"hunter: {company}: {summary} (checked {now})")


def add_free(sh, company, title, emails, source):
    """Contacts that came for free inside a post (e.g. Hacker News)."""
    if emails:
        sh.worksheet("Contacts").append_rows(
            [[company, title, "", "Contact in job post", e, "from the post", source, "", "", "", ""] for e in emails],
            value_input_option="RAW")

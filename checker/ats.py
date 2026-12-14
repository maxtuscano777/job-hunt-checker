"""Read public job-board feeds (Greenhouse, Lever, Ashby, Workable). No login, no scraping:
these are the JSON feeds each ATS publishes for companies' own career pages."""
import re
from datetime import datetime, timezone
import requests

UA = {"User-Agent": "job-hunt-checker (personal job search)"}
TIMEOUT = 20


def _iso(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def greenhouse(slug):
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", headers=UA, timeout=TIMEOUT)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    out = []
    for j in r.json().get("jobs", []):
        out.append({
            "id": f"gh:{slug}:{j['id']}", "title": j.get("title", ""),
            "company": j.get("company_name") or slug,
            "locations": [(j.get("location") or {}).get("name", "")], "countries": [],
            "posted": _iso(j.get("first_published")) or _iso(j.get("updated_at")),
            "url": j.get("absolute_url"), "remote": "remote" in str(j.get("location")).lower(),
            "description": None, "source": "Greenhouse", "detail": (slug, j["id"]),
        })
    return out


def greenhouse_description(slug, job_id):
    r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{job_id}", headers=UA, timeout=TIMEOUT)
    if not r.ok:
        return None
    return re.sub(r"<[^>]+>|&[a-z]+;", " ", r.json().get("content", ""))


def lever(slug):
    r = requests.get(f"https://api.lever.co/v0/postings/{slug}?mode=json", headers=UA, timeout=TIMEOUT)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    out = []
    for j in r.json():
        cat = j.get("categories") or {}
        locs = cat.get("allLocations") or [cat.get("location", "")]
        out.append({
            "id": f"lv:{slug}:{j['id']}", "title": j.get("text", ""), "company": slug,
            "locations": locs, "countries": [j.get("country")],
            "posted": datetime.fromtimestamp(j["createdAt"] / 1000, timezone.utc) if j.get("createdAt") else None,
            "url": j.get("hostedUrl"), "remote": j.get("workplaceType") == "remote",
            "description": j.get("descriptionPlain", "") + " " + " ".join(
                l.get("content", "") for l in j.get("lists", [])),
            "source": "Lever",
        })
    return out


def ashby(slug):
    r = requests.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}", headers=UA, timeout=TIMEOUT)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    data = r.json()
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location", "")] + [s.get("location", "") for s in j.get("secondaryLocations", [])]
        country = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry")
        out.append({
            "id": f"ab:{slug}:{j.get('id')}", "title": j.get("title", ""),
            "company": data.get("organizationName") or slug,
            "locations": locs, "countries": [country],
            "posted": _iso(j.get("publishedAt")), "url": j.get("jobUrl"),
            "remote": bool(j.get("isRemote")) or j.get("workplaceType") == "Remote",
            "description": j.get("descriptionPlain", ""), "source": "Ashby",
        })
    return out


def workable(slug):
    r = requests.get(f"https://apply.workable.com/api/v1/widget/accounts/{slug}", headers=UA, timeout=TIMEOUT)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    data = r.json()
    out = []
    for j in data.get("jobs", []):
        locs = [", ".join(x for x in (l.get("city"), l.get("region"), l.get("country")) if x)
                for l in j.get("locations", [])] or [j.get("city", "")]
        out.append({
            "id": f"wk:{slug}:{j.get('shortcode')}", "title": j.get("title", ""),
            "company": data.get("name") or slug, "locations": locs,
            "countries": [l.get("countryCode") for l in j.get("locations", [])] + [j.get("country")],
            "posted": _iso(j.get("published_on")), "url": j.get("url") or j.get("shortlink"),
            "remote": bool(j.get("telecommuting")), "description": None, "source": "Workable",
        })
    return out


FETCHERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby, "workable": workable}

# URL patterns used to discover new boards from any job link we see.
BOARD_URL_RE = [
    ("greenhouse", re.compile(r"(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_app\?for=)?([A-Za-z0-9_-]+)")),
    ("lever", re.compile(r"jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9_.-]+)")),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9_.%-]+)")),
    ("workable", re.compile(r"apply\.workable\.com/([A-Za-z0-9_-]+)")),
]
SKIP_SLUGS = {"embed", "api", "j", "jobs", "v1"}


def boards_in_text(text):
    found = set()
    for ats, rx in BOARD_URL_RE:
        for slug in rx.findall(text or ""):
            if slug.lower() not in SKIP_SLUGS:
                found.add((ats, slug))
    return found

"""Hacker News 'Ask HN: Who is hiring?' via the official Algolia HN API (free, no key).
Posts are free-form, usually 'Company | Role(s) | Location | Remote | ...' on the first line.
Many include a hiring email, which becomes a free contact."""
import html
import re
from datetime import datetime, timezone
import requests

API = "https://hn.algolia.com/api/v1"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+(?:@| at | \[at\] |\(at\))[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LINK_RE = re.compile(r'href="([^"]+)"')


def _text(h):
    h = re.sub(r"<p>", "\n", h or "")
    return html.unescape(re.sub(r"<[^>]+>", "", h))


URL_RE = re.compile(r"https?://\S+|www\.\S+")
LOC_WORDS = re.compile(r"remote|onsite|on-site|hybrid|in-office|office|\b[A-Z]{2}\b|united states|usa|\bus\b|nyc|"
                       r"san francisco|new york|sf\b|bay area|europe|canada|uk|london|berlin|anywhere|timezone|\bcet\b|\best\b|\bpst\b",
                       re.I)
CITIZEN_RE = re.compile(r"u\.?s\.? citizen|citizenship required|security clearance|clearance required|ts/sci", re.I)
APPLY_HINTS = ("career", "jobs", "apply", "greenhouse", "lever.co", "ashbyhq", "workable", "grnh.se", "hiring", "join")


def clean_company(seg):
    seg = URL_RE.sub("", seg)
    seg = re.split(r"\s+--?\s+|\s+—\s+|\(", seg)[0]
    return seg.strip(" -—:|,") or "HN post"


def clean_role(line):
    return URL_RE.sub("", line).strip(" :-—|,")


def latest_thread():
    r = requests.get(f"{API}/search_by_date", params={"tags": "story,author_whoishiring", "hitsPerPage": 10}, timeout=30)
    r.raise_for_status()
    for hit in r.json()["hits"]:
        if hit.get("title", "").lower().startswith("ask hn: who is hiring"):
            return int(hit["objectID"])
    return None


def run(max_age_days=14):
    try:
        story = latest_thread()
    except Exception as e:
        print(f"hn: thread lookup failed: {e}")
        return []
    if not story:
        return []
    since = int(datetime.now(timezone.utc).timestamp()) - max_age_days * 86400
    out, page = [], 0
    while True:
        r = requests.get(f"{API}/search_by_date", timeout=30, params={
            "tags": f"comment,story_{story}", "numericFilters": f"created_at_i>{since}",
            "hitsPerPage": 1000, "page": page})
        if not r.ok:
            break
        data = r.json()
        for c in data["hits"]:
            if c.get("parent_id") != story or not c.get("comment_text"):
                continue                      # replies, not job posts
            raw = c["comment_text"]
            text = _text(raw)
            first = text.strip().split("\n")[0]
            segs = [s.strip() for s in first.split("|") if s.strip()]
            links = [html.unescape(l) for l in LINK_RE.findall(raw) if "ycombinator.com" not in l]
            links.sort(key=lambda l: not any(h in l.lower() for h in APPLY_HINTS))   # apply-looking links first
            emails = sorted({e.replace(" at ", "@").replace(" [at] ", "@").replace("(at)", "@")
                             for e in EMAIL_RE.findall(text)})
            lines = segs[1:] + [l.strip("•-* ") for l in text.split("\n")[1:] if 0 < len(l) < 90]
            # one segment often lists several roles: "AI Engineer, Senior Backend Engineer"
            role_lines = [clean_role(r) for l in lines for r in re.split(r"[,;&]|\band\b", l) if clean_role(r)]
            loc_segs = [URL_RE.sub("", sg).strip() for sg in segs[1:] if LOC_WORDS.search(sg)]
            out.append({
                "id": f"hn:{c['objectID']}", "company": clean_company(segs[0])[:60] if segs else "HN post",
                "title_candidates": role_lines, "title": "",
                "locations": loc_segs or [URL_RE.sub("", first)], "countries": [],
                "first_line": first, "citizenship": bool(CITIZEN_RE.search(text)),
                "posted": datetime.fromtimestamp(c["created_at_i"], timezone.utc),
                "url": links[0] if links else f"https://news.ycombinator.com/item?id={c['objectID']}",
                "hn_url": f"https://news.ycombinator.com/item?id={c['objectID']}",
                "remote": "remote" in first.lower(), "description": None,   # multi-role posts: skip years check
                "source": "Hacker News", "emails": emails, "max_age": max_age_days * 24,
            })
        if page + 1 >= data.get("nbPages", 1):
            break
        page += 1
    return out

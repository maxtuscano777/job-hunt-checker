"""Turn a LinkedIn job into the company's own apply link.
Logged-out LinkedIn job pages carry the external apply URL in <code id="applyUrl">.
Jobs without it are LinkedIn Easy Apply only."""
import random
import re
import time
from urllib.parse import parse_qs, unquote, urlparse, urlencode, urlunparse
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
APPLY_RE = re.compile(r'<code id="applyUrl"[^>]*>\s*<!--"(.*?)"-->', re.S)
DESC_RE = re.compile(r'show-more-less-html__markup[^>]*>(.*?)</div>', re.S)
TRACKING = {"utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "trk", "refId", "trackingId", "src", "source"}


def clean(url):
    p = urlparse(url)
    q = {k: v for k, v in parse_qs(p.query).items() if k not in TRACKING}
    return urlunparse(p._replace(query=urlencode(q, doseq=True)))


def linkedin(job_url):
    """Returns (company_url or None, description text or None)."""
    r = None
    for attempt in range(3):                       # LinkedIn answers 429 when hit too fast: slow down
        time.sleep(random.uniform(4, 8) * (attempt + 1) ** 2)
        try:
            r = requests.get(job_url, headers=UA, timeout=20)
        except Exception:
            r = None
            continue
        if r.status_code != 429:
            break
    if r is None or not r.ok or "/jobs/view/" not in r.url:
        return None, None
    desc = DESC_RE.search(r.text)
    desc = re.sub(r"<[^>]+>", " ", desc.group(1)) if desc else None
    m = APPLY_RE.search(r.text)
    if not m:
        return None, desc
    apply = m.group(1).replace("&amp;", "&")
    target = parse_qs(urlparse(apply).query).get("url", [None])[0]
    return (clean(unquote(target)) if target else None), desc

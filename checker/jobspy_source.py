"""Broad search across Indeed and LinkedIn (logged-out) for jobs posted in the last few hours.
LinkedIn rate-limits quickly, so it gets fewer, smaller searches."""

SEARCHES = ["AI engineer", "AI application engineer", "generative AI engineer", "LLM engineer",
            "forward deployed engineer", "AI solutions engineer", "junior software engineer",
            "new grad software engineer", "entry level AI engineer", "associate software engineer"]


import os
import time

LINKEDIN = os.environ.get("USE_LINKEDIN", "1") == "1"   # off in GitHub Actions: LinkedIn blocks cloud IPs (429)
GOOGLE = os.environ.get("USE_GOOGLE", "0") == "1"       # off: JobSpy's Google search returns no data (Dec 2026)
INDEED = os.environ.get("USE_INDEED", "1") == "1"       # off on the Mac: GitHub already covers Indeed


def run(hours_old=3):
    try:
        from jobspy import scrape_jobs
    except ImportError:
        print("jobspy not installed, skipping")
        return []
    out = []
    for i, term in enumerate(SEARCHES):
        sites = (["indeed"] if INDEED else []) + (["linkedin"] if (i < 5 and LINKEDIN) else [])
        if not sites:
            continue
        try:
            df = scrape_jobs(site_name=sites, search_term=f'"{term}"', location="United States",
                             country_indeed="USA", hours_old=hours_old,
                             results_wanted=40 if INDEED else 25,   # LinkedIn: 1 page, it blocks page 2
                             linkedin_fetch_description=False, verbose=0)
        except Exception as e:  # one failed search shouldn't stop the run
            print(f"jobspy '{term}' failed: {e}")
            continue
        finally:
            if "linkedin" in sites:
                time.sleep(20)                     # spacing between LinkedIn searches
        for row in df.to_dict("records"):
            # LinkedIn/Indeed only give a date, but the hours_old filter guarantees the
            # posting is at most `hours_old` hours old, so that bound is what we record.
            posted = None
            loc = row.get("location") if isinstance(row.get("location"), str) else ""
            url = row.get("job_url_direct") if isinstance(row.get("job_url_direct"), str) else row.get("job_url")
            out.append({
                "id": f"js:{row.get('site')}:{row.get('id')}", "title": row.get("title") or "",
                "company": row.get("company") or "", "locations": [loc],
                "countries": [],
                "posted": posted, "url": url, "remote": bool(row.get("is_remote")),
                "description": row.get("description") if isinstance(row.get("description"), str) else None,
                "source": f"JobSpy/{row.get('site')}", "age_bound": hours_old, "raw_urls": f"{row.get('job_url')} {row.get('job_url_direct')}",
            })
    if GOOGLE:
        out += google(hours_old)
    return out


GOOGLE_SEARCHES = ["AI engineer", "AI application developer", "generative AI engineer",
                   "forward deployed engineer", "junior AI engineer"]


def google(hours_old):
    """Google Jobs collects postings from company career sites. It only filters by day,
    so these rows are marked as up to 24h old. Google may block cloud runners; then this returns []."""
    try:
        from jobspy import scrape_jobs
    except ImportError:
        return []
    out = []
    for term in GOOGLE_SEARCHES:
        try:
            df = scrape_jobs(site_name=["google"], google_search_term=f"{term} jobs in United States since yesterday",
                             results_wanted=30, verbose=0)
        except Exception as e:
            print(f"google '{term}' failed: {e}")
            continue
        for row in df.to_dict("records"):
            out.append({
                "id": f"js:google:{row.get('id') or row.get('job_url')}", "title": row.get("title") or "",
                "company": row.get("company") or "",
                "locations": [row.get("location") if isinstance(row.get("location"), str) else ""],
                "countries": [], "posted": None, "url": row.get("job_url"),
                "remote": bool(row.get("is_remote")),
                "description": row.get("description") if isinstance(row.get("description"), str) else None,
                "source": "Google Jobs", "age_bound": 24, "raw_urls": str(row.get("job_url")),
            })
    print(f"google: {len(out)} postings")
    return out

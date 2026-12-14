"""Broad search across Indeed and LinkedIn (logged-out) for jobs posted in the last few hours.
LinkedIn rate-limits quickly, so it gets fewer, smaller searches."""
from datetime import datetime, timezone

SEARCHES = ["AI engineer", "AI application engineer", "generative AI engineer", "LLM engineer",
            "forward deployed engineer", "AI solutions engineer", "junior software engineer",
            "new grad software engineer", "entry level AI engineer", "associate software engineer"]


def run(hours_old=3):
    try:
        from jobspy import scrape_jobs
    except ImportError:
        print("jobspy not installed, skipping")
        return []
    out = []
    for i, term in enumerate(SEARCHES):
        sites = ["indeed", "linkedin"] if i < 5 else ["indeed"]
        try:
            df = scrape_jobs(site_name=sites, search_term=f'"{term}"', location="United States",
                             country_indeed="USA", hours_old=hours_old, results_wanted=40,
                             linkedin_fetch_description=False, verbose=0)
        except Exception as e:  # one failed search shouldn't stop the run
            print(f"jobspy '{term}' failed: {e}")
            continue
        for row in df.to_dict("records"):
            posted = row.get("date_posted")
            posted = datetime(posted.year, posted.month, posted.day, tzinfo=timezone.utc) if hasattr(posted, "year") else None
            loc = row.get("location") if isinstance(row.get("location"), str) else ""
            url = row.get("job_url_direct") if isinstance(row.get("job_url_direct"), str) else row.get("job_url")
            out.append({
                "id": f"js:{row.get('site')}:{row.get('id')}", "title": row.get("title") or "",
                "company": row.get("company") or "", "locations": [loc],
                "countries": [],
                "posted": posted, "url": url, "remote": bool(row.get("is_remote")),
                "description": row.get("description") if isinstance(row.get("description"), str) else None,
                "source": f"JobSpy/{row.get('site')}", "raw_urls": f"{row.get('job_url')} {row.get('job_url_direct')}",
            })
    return out

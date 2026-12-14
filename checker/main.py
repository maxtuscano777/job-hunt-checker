"""One run: refresh boards, pull new postings, keep US-only matches, append them to the sheet."""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from . import ats, boards as B, contacts, filters as F, hn_source, jobspy_source, notify, resolve, seed, sheet

SEEN = os.path.join(os.path.dirname(__file__), "..", "data",
                    "seen_local.json" if os.environ.get("RUN_LOCAL") == "1" else "seen.json")
NY = ZoneInfo("America/New_York")
MAX_AGE_HOURS = float(os.environ.get("MAX_AGE_HOURS", 72))   # ignore postings older than this
ALERT_SCORE = int(os.environ.get("ALERT_SCORE", 10))
CONTACT_MIN_SCORE = int(os.environ.get("CONTACT_MIN_SCORE", 9))   # only look up contacts for strong matches
CONTACTS_PER_RUN = int(os.environ.get("CONTACTS_PER_RUN", 1))      # Hunter free plan: ~12 companies/month


def load_seen():
    return json.load(open(SEEN)) if os.path.exists(SEEN) else {}


def save_seen(seen):
    cutoff = datetime.now(timezone.utc).timestamp() - 60 * 86400   # keep 60 days
    json.dump({k: v for k, v in seen.items() if v > cutoff}, open(SEEN, "w"))


def watchlist_boards(rows, boards):
    tiers = {}
    for r in rows:
        if len(r) < 9 or r[8].strip().lower() != "yes":
            continue
        company, tier, ats_name, slug = r[0], r[1], r[3].strip().lower(), r[4].strip()
        tiers[company.lower()] = tier
        if ats_name in ats.FETCHERS and slug:
            B.add(boards, ats_name, slug, origin="watchlist", tier=tier, company=company)
    return tiers


def fetch_board(b):
    try:
        jobs = ats.FETCHERS[b["ats"]](b["slug"])
        return b, jobs, None
    except Exception as e:
        return b, [], str(e)[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", action="store_true", help="also pull boards from GitHub lists")
    ap.add_argument("--no-jobspy", action="store_true")
    ap.add_argument("--no-hn", action="store_true")
    ap.add_argument("--local", action="store_true",
                    help="Mac run: LinkedIn + Google only; hands new boards to GitHub via the sheet")
    args = ap.parse_args()
    local = args.local

    now = datetime.now(timezone.utc)
    sh = sheet.open_sheet()
    rules = F.rules_from_rows(sheet.read_tab(sh, "Keywords")[1:])
    boards = B.load()
    tiers = watchlist_boards(sheet.read_tab(sh, "Watchlist")[1:], boards)
    found_boards = set()                      # boards discovered this run (Mac hands these over)
    if not local:
        for a, slug in sheet.take_queued_boards(sh):
            B.add(boards, a, slug, origin="mac")
        if args.seed or not boards:
            seed.run(boards)

    # 1. company boards, in parallel
    postings = []
    with ThreadPoolExecutor(max_workers=24) as pool:
        for b, jobs, err in pool.map(fetch_board, [] if local else B.active(boards)):
            if jobs is None:                       # 404: board name wrong or gone
                b["fails"] += 1
                b["status"] = "dead" if b["fails"] >= 3 else "not found"
            elif err:
                print(f"{b['ats']}:{b['slug']} error: {err}")
            else:
                b["status"], b["fails"] = "ok", 0
                for j in jobs:
                    j["tier"] = b.get("tier", "")
                    if b.get("company"):
                        j["company"] = b["company"]
                postings += jobs
    if not local:
        print(f"boards: {len(B.active(boards))} checked, {len(postings)} postings")

    # 2. broad search; any board link it reveals joins the registry
    if not args.no_jobspy:
        js = jobspy_source.run(hours_old=int(os.environ.get("JOBSPY_HOURS", 3)))
        for j in js:
            for a, slug in ats.boards_in_text(j.get("raw_urls", "")):
                if B.add(boards, a, slug, origin="discovered"):
                    found_boards.add((a, slug))
            j["tier"] = tiers.get(j["company"].lower(), "")
        postings += js
        print(f"jobspy + google: {len(js)} postings")

    # 3. Hacker News "Who is hiring?" (monthly thread, so posts up to 14 days old count)
    if not args.no_hn and not local:
        hn = hn_source.run(max_age_days=int(os.environ.get("HN_MAX_AGE_DAYS", 14)))
        for j in hn:
            j["tier"] = tiers.get(j["company"].lower(), "")
        postings += hn
        print(f"hacker news: {len(hn)} posts")

    # 4. filter
    seen, links = load_seen(), sheet.existing_links(sh)
    keys = sheet.existing_keys(sh, F.dedupe_key)
    new_rows, alerts, stats, by_key, upgrades = [], [], {}, {}, []
    for j in postings:
        if j["id"] in seen or not j.get("url") or j["url"] in links:
            continue
        age = (now - j["posted"]).total_seconds() / 3600 if j.get("posted") else j.get("age_bound")
        if age is not None and age > j.get("max_age", MAX_AGE_HOURS):   # old postings are skipped cheaply, not stored
            stats["too old"] = stats.get("too old", 0) + 1
            continue
        seen[j["id"]] = now.timestamp()
        j["company"] = F.pretty_company(j["company"])
        if F.excluded_company(j["company"], rules):
            stats["company"] = stats.get("company", 0) + 1
            continue
        if j.get("title_candidates"):                    # HN post: pick its best-matching role
            j["title"], family, early = F.best_title(j["title_candidates"], rules)
            if family and F.post_is_senior_only(j.get("first_line", ""), rules):
                family = None
        else:
            family, early, why = F.classify_title(j["title"], rules)
        if not family:
            stats["title"] = stats.get("title", 0) + 1
            continue
        loc = F.location_status(j["locations"], j.get("countries", []))
        if loc == "non-us":
            stats["non-US"] = stats.get("non-US", 0) + 1
            continue
        where = "; ".join(l for l in j["locations"] if l)[:80] or "Remote"
        if loc == "unclear":
            where += " (check it's US)"
        links.add(j["url"])
        k = F.dedupe_key(j["company"], j["title"])
        if k in keys:                                    # already in the sheet
            row, old_link = keys[k]
            if F.is_aggregator_link(old_link) and not F.is_aggregator_link(j["url"]):
                upgrades.append((row, j["source"], j["url"]))   # better link for the same job
                keys[k] = (row, j["url"])
            stats["duplicate"] = stats.get("duplicate", 0) + 1
            continue
        if k in by_key:                                  # same job, another city: merge the location
            row = by_key[k]
            if where not in row[6]:
                row[6] = (row[6] + "; " + where)[:120]
            stats["duplicate"] = stats.get("duplicate", 0) + 1
            continue
        # company's own apply link instead of the LinkedIn page
        note, desc = "", j.get("description")
        if j["source"] == "JobSpy/linkedin":
            direct, li_desc = resolve.linkedin(j["url"])
            desc = desc or li_desc
            note = f"Found on LinkedIn: {j['url']}"
            if direct:
                j["url"] = direct
                for a, slug in ats.boards_in_text(direct):
                    if B.add(boards, a, slug, origin="discovered"):
                        found_boards.add((a, slug))
            elif li_desc is None:
                note = f"Couldn't read the LinkedIn page — open it for the company link: {j['url']}"
            else:
                note = f"LinkedIn Easy Apply only (no company link): {j['url']}"
        elif j["source"] == "JobSpy/indeed" and "indeed.com" in (j["url"] or ""):
            note = "Indeed listing — company link not given"
        elif j["source"] == "Hacker News":
            note = f"HN post: {j['hn_url']}" + (" — says US citizenship/clearance required" if j.get("citizenship") else "")
        if desc is None and j["source"] == "Greenhouse":
            desc = ats.greenhouse_description(*j["detail"])
        if F.too_much_experience(desc, rules):
            stats["experience"] = stats.get("experience", 0) + 1
            continue
        sc = F.score(family, early, age, j.get("tier", ""), loc, j.get("remote"))
        contact = ", ".join(j.get("emails", []))
        if contact:
            contacts.add_free(sh, j["company"], j["title"], j["emails"], j["source"])
        new_rows.append([now.astimezone(NY).strftime("%Y-%m-%d %H:%M"),
                         j["posted"].astimezone(NY).strftime("%Y-%m-%d %H:%M") if j.get("posted") else "",
                         (f"≤{age:g}" if j.get("age_bound") else round(age, 1)) if age is not None else "",
                         j["company"], j["title"], family,
                         where, j["source"], j["url"], sc, "New", "", contact, "", "", note])
        by_key[k] = new_rows[-1]
        alerts.append({"score": sc, "title": j["title"], "company": j["company"], "location": where,
                       "age": round(age, 1) if age is not None else "?", "url": j["url"]})

    new_rows.sort(key=lambda r: -r[9])
    sheet.upgrade_links(sh, upgrades)
    sheet.append_jobs(sh, new_rows)
    if not local:
        removed = sheet.remove_duplicates(sh, F.dedupe_key)   # safety net for Mac/GitHub overlap
        if removed:
            print(f"removed {removed} duplicate rows")
    if upgrades:
        print(f"upgraded {len(upgrades)} rows to the company's own link")
    notify.email_top(alerts, ALERT_SCORE)
    save_seen(seen)
    if local:
        sheet.queue_boards(sh, found_boards)              # GitHub adds them on its next run
        print(f"mac: handed {len(found_boards)} new boards to GitHub")
    else:
        B.save(boards)
        try:                                              # 5. contacts for the best new jobs
            contacts.run(sh, min_score=CONTACT_MIN_SCORE, per_run=CONTACTS_PER_RUN)
        except Exception as e:
            print(f"contacts step failed: {e}")
    print(f"added {len(new_rows)} jobs; skipped {stats}")


if __name__ == "__main__":
    main()

"""The board registry (data/boards.json). It starts from the Watchlist tab and the GitHub
new-grad lists, and grows every time a job link points to a board we haven't seen."""
import json
import os
from datetime import datetime, timezone

PATH = os.path.join(os.path.dirname(__file__), "..", "data", "boards.json")


def load():
    if os.path.exists(PATH):
        with open(PATH) as f:
            return json.load(f)
    return {}


def save(boards):
    with open(PATH, "w") as f:
        json.dump(dict(sorted(boards.items())), f, indent=1)


def key(ats, slug):
    return f"{ats}:{slug}"


def add(boards, ats, slug, origin, tier="", company=""):
    k = key(ats, slug)
    if k not in boards:
        boards[k] = {"ats": ats, "slug": slug, "origin": origin, "tier": tier, "company": company,
                     "status": "unverified", "fails": 0,
                     "added": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
        return True
    if tier and not boards[k].get("tier"):
        boards[k]["tier"] = tier
    return False


def active(boards):
    return [b for b in boards.values() if b["status"] != "dead"]

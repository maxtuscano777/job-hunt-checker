"""Grow the board list from public GitHub job lists (their links point at company boards)."""
import requests
from . import ats, boards as B

LISTS = [
    "https://raw.githubusercontent.com/SimplifyJobs/New-Grad-Positions/dev/README.md",
    "https://raw.githubusercontent.com/speedyapply/2027-AI-College-Jobs/main/README.md",
    "https://raw.githubusercontent.com/speedyapply/2027-SWE-College-Jobs/main/README.md",
]


def run(boards):
    added = 0
    for url in LISTS:
        try:
            text = requests.get(url, timeout=30).text
        except Exception as e:
            print(f"seed {url} failed: {e}")
            continue
        for a, slug in ats.boards_in_text(text):
            added += B.add(boards, a, slug, origin="github-list")
    print(f"seed: {added} new boards from GitHub lists")
    return added

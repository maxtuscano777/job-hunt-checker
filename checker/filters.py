"""Title, experience and US-location rules. The rules come from the sheet's Keywords tab."""
import re
from dataclasses import dataclass, field

# ---------- keyword rules ----------

@dataclass
class Rules:
    include: dict = field(default_factory=dict)      # group name -> [terms]
    early: list = field(default_factory=list)          # early-career flag terms
    exclude_title: list = field(default_factory=list)
    exclude_company: list = field(default_factory=list)
    max_years: int = 5                                  # "5+ years" in description -> excluded


def _split(cell):
    return [t.strip() for t in str(cell).split(";") if t.strip()]


def rules_from_rows(rows):
    """rows = Keywords tab values without the header: [Rule, Group, Terms, Note]."""
    r = Rules()
    for row in rows:
        if len(row) < 3:
            continue
        rule, group, terms = row[0].strip().lower(), row[1].strip(), _split(row[2])
        if rule == "include":
            if group.lower().startswith("early"):
                r.early = terms
            else:
                r.include[group] = terms
        elif rule == "exclude company":
            r.exclude_company += [t.lower() for t in terms]
        elif rule == "exclude":
            r.exclude_title += terms
        elif rule.startswith("exclude") and "description" in rule:
            nums = [int(n) for t in terms for n in re.findall(r"\d+", t)]
            if nums:
                r.max_years = min(nums)
    return r


def _term_regex(term):
    t = term.strip()
    if t.lower().startswith("i (level"):            # "Software Engineer I"
        return re.compile(r"\bI\b(?![./-])")
    if t.isdigit():                                    # level numbers: "AI Engineer 5", not "GPT-4"/"Web3"
        return re.compile(r"(?<![\w\-.])" + t + r"(?![\w.+%])")
    if t in ("II", "III", "IV"):                      # case-sensitive level marks
        return re.compile(r"(?<![A-Za-z])" + t + r"(?![A-Za-z])")
    esc = re.escape(t.lower()).replace(r"\ ", r"[\s\-]+")
    return re.compile(r"(?<![a-z0-9])" + esc + r"(?![a-z0-9])", re.I)


def _has(title, terms):
    return [t for t in terms if _term_regex(t).search(title)]


def post_is_senior_only(first_line, rules):
    """HN posts often state the level for every role on the first line, e.g. 'Sr-Staff'."""
    fl = re.sub(r"\bsr\s*-\s*staff\b", "senior staff", first_line or "", flags=re.I)
    return bool(_has(fl, [t for t in rules.exclude_title if t.lower() in ("senior", "sr", "sr.", "staff", "principal")])) \
        and not _has(fl, rules.early) and not re.search(r"\ball levels\b|\bany level\b|\bjunior\b|\bnew grad", fl, re.I)


def best_title(candidates, rules):
    """For free-form posts listing several roles: the role that matches best."""
    best = (None, None, False)
    order = list(rules.include)
    for c in candidates:
        fam, early, _ = classify_title(c, rules)
        if fam and (best[1] is None or [g.split(" (")[0] for g in order].index(fam) <
                    [g.split(" (")[0] for g in order].index(best[1])):
            best = (c.strip()[:100], fam, early)
    return best


def classify_title(title, rules):
    """Returns (role_family or None, early_flag, reason)."""
    if _has(title, rules.exclude_title):
        return None, False, "excluded title: " + ", ".join(_has(title, rules.exclude_title))
    early = bool(_has(title, rules.early))
    for group, terms in rules.include.items():
        needs_early = "needs early" in group.lower()
        if _has(title, terms) and (early or not needs_early):
            return group.split(" (")[0], early, "ok"
    return None, early, "no include match"


YEARS_RE = re.compile(r"\b(\d{1,2})\s*\+?\s*(?:(?:-|–|to)\s*\d{1,2}\s*\+?\s*)?(?:years|yrs)\b", re.I)


def too_much_experience(description, rules):
    if not description:
        return False
    for m in YEARS_RE.finditer(description):
        n = int(m.group(1))
        if rules.max_years <= n <= 20:
            return True
    return False

def excluded_company(company, rules):
    c = (company or "").lower()
    return any(t in c for t in rules.exclude_company)


COMPANY_NOISE = r"\b(inc|llc|l\.l\.c|ltd|limited|corp|corporation|co|company|plc|gmbh|the)\b\.?"
TITLE_NOISE = r"\b(full[\s-]?time|fulltime|fte|part[\s-]?time|remote|hybrid|on[\s-]?site|in[\s-]?office|contract|w2|permanent|urgent|hiring|now)\b"


def dedupe_key(company, title):
    """One key per real job, so the same job never gets two rows.
    Ignores: 'Inc/LLC', ' - Campus Recruiting' style suffixes on the company, anything in
    parentheses, text after ' : ' or ' | ' (usually location or job type), and words like
    'Full-time', 'Remote', 'Hybrid', 'FTE'."""
    c = re.split(r"\s+[-|:–—]\s+|:", (company or "").lower())[0]
    c = re.sub(COMPANY_NOISE, " ", c)
    t = (title or "").lower()
    t = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", t)
    t = re.split(r"\s+[:|]\s+|\s+[:|]|[:|]\s+", t)[0]
    t = re.sub(TITLE_NOISE, " ", t)
    return (re.sub(r"[^a-z0-9]", "", c), re.sub(r"[^a-z0-9]", "", t))


AGGREGATOR_HOSTS = ("linkedin.com", "indeed.com", "ziprecruiter.com", "glassdoor.com", "news.ycombinator.com")


def is_aggregator_link(url):
    return any(h in (url or "").lower() for h in AGGREGATOR_HOSTS)


def pretty_company(name):
    name = (name or "").strip()
    if name and name == name.lower() and " " not in name:      # a bare board slug
        name = re.sub(r"[-_]+", " ", name).title()
    return name

# ---------- US location ----------

US_STATES = {
    "AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california",
    "CO": "colorado", "CT": "connecticut", "DE": "delaware", "FL": "florida", "GA": "georgia",
    "HI": "hawaii", "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas",
    "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland", "MA": "massachusetts",
    "MI": "michigan", "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana",
    "NE": "nebraska", "NV": "nevada", "NH": "new hampshire", "NJ": "new jersey", "NM": "new mexico",
    "NY": "new york", "NC": "north carolina", "ND": "north dakota", "OH": "ohio", "OK": "oklahoma",
    "OR": "oregon", "PA": "pennsylvania", "RI": "rhode island", "SC": "south carolina",
    "SD": "south dakota", "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont",
    "VA": "virginia", "WA": "washington", "WV": "west virginia", "WI": "wisconsin", "WY": "wyoming",
    "DC": "district of columbia",
}
US_CITIES = ["san francisco", "new york", "nyc", "seattle", "austin", "boston", "chicago",
             "los angeles", "san jose", "palo alto", "mountain view", "menlo park", "sunnyvale",
             "denver", "atlanta", "miami", "jersey city", "washington, d.c", "washington dc",
             "bay area", "silicon valley", "brooklyn", "manhattan", "philadelphia", "pittsburgh",
             "san diego", "dallas", "houston", "phoenix", "portland", "salt lake city",
             "minneapolis", "detroit", "raleigh", "nashville", "charlotte", "columbus", "boulder"]
US_WORDS = ["united states", "usa", "u.s.", "u.s.a", "us-remote", "remote-us", "remote us",
            "us remote", "remote (us)", "remote - us", "remote, us", "us only", "nationwide",
            "anywhere in the us", "americas"]
NON_US = ["canada", "toronto", "vancouver", "montreal", "ontario", "united kingdom", "uk",
          "london", "england", "ireland", "dublin", "india", "bangalore", "bengaluru", "hyderabad",
          "pune", "mumbai", "chennai", "gurgaon", "gurugram", "noida", "delhi", "germany", "berlin",
          "munich", "france", "paris", "netherlands", "amsterdam", "spain", "madrid", "barcelona",
          "portugal", "lisbon", "poland", "warsaw", "krakow", "sweden", "stockholm", "switzerland",
          "zurich", "italy", "milan", "israel", "tel aviv", "singapore", "japan", "tokyo", "korea",
          "seoul", "china", "shanghai", "beijing", "hong kong", "taiwan", "australia", "sydney",
          "melbourne", "new zealand", "mexico", "brazil", "são paulo", "sao paulo", "argentina",
          "buenos aires", "colombia", "bogota", "chile", "philippines", "manila", "vietnam",
          "indonesia", "malaysia", "uae", "dubai", "saudi", "egypt", "nigeria", "kenya",
          "south africa", "romania", "ukraine", "serbia", "czech", "prague", "hungary", "greece",
          "turkey", "istanbul", "pakistan", "emea", "apac", "latam", "europe", "european", "asia",
          "cet", "cest", "eet", "gmt+1", "utc+1", "utc+2", "uk hours"]
NON_US_RE = re.compile(r"\b(?:" + "|".join(re.escape(n) for n in NON_US) + r")\b")
STATE_ABBR_RE = re.compile(r"(?:,|\s-)\s*(" + "|".join(US_STATES) + r")\b(?!\s*[a-z])")
COUNTRY_US = {"us", "usa", "united states", "united states of america"}


def location_status(locations, countries=()):
    """locations: list of strings; countries: ISO codes/names from the ATS when available.
    Returns 'us', 'unclear' (e.g. bare 'Remote') or 'non-us'. A job with several
    locations counts as US if any one of them is in the US."""
    countries = [str(c).strip().lower() for c in countries if c and str(c).strip()]
    if any(c in COUNTRY_US for c in countries):
        return "us"
    unclear = False
    for loc in locations:
        if not loc:
            continue
        raw = " " + str(loc) + " "
        low = raw.lower()
        if any(w in low for w in US_WORDS) \
                or any(re.search(r"\b" + re.escape(s) + r"\b", low) for s in US_STATES.values()) \
                or any(c in low for c in US_CITIES):
            return "us"                      # "New Mexico" contains "mexico": US checked first
        if NON_US_RE.search(low):
            continue                         # checked before ", IN" so Hyderabad, IN stays non-US
        if STATE_ABBR_RE.search(raw):
            return "us"
        if "remote" in low or "anywhere" in low or "distributed" in low:
            unclear = True
    if countries:                     # the ATS named only non-US countries
        return "non-us"
    return "unclear" if unclear or not any(locations) else "non-us"

# ---------- score ----------

def score(family, early, hours_old, tier, location_state, is_remote):
    s = {"AI app": 6, "FDE / client-facing": 4}.get(family, 3)    # AI app ranked above FDE
    s += 3 if early else 0
    s += {"A": 2, "B": 1}.get(tier, 0)
    if hours_old is not None and hours_old <= 6:
        s += 2
    if is_remote:
        s += 1
    if location_state == "unclear":
        s -= 2
    return s

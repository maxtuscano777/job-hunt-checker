from checker import filters as F

ROWS = [
 ["Include","AI app","AI engineer; AI application engineer; AI developer; applied AI engineer; GenAI engineer; generative AI engineer; LLM engineer; AI software engineer; agent engineer; AI solutions engineer",""],
 ["Include","FDE / client-facing","forward deployed; deployed engineer; solutions engineer; customer engineer; implementation engineer; AI solutions architect; field engineer; client solutions",""],
 ["Include","Early-career flag","junior; associate; new grad; early career; entry level; graduate; university grad; I (level 1); residency",""],
 ["Include","SDE (needs early-career flag)","software engineer; software developer; full stack engineer; backend engineer; SDE; machine learning engineer; ML engineer; AI/ML engineer; MLOps engineer",""],
 ["Exclude","Seniority","senior; sr.; sr; staff; principal; lead; manager; director; head of; AVP; VP; vice president; II; III; IV; 3; 4; 5; 6",""],
 ["Exclude","Wrong track","research scientist; ML scientist; data scientist; PhD; intern; internship",""],
 ["Exclude","Contract type","C2C; corp-to-corp; 1099",""],
 ["Exclude company","Staffing","Jobs via; Uplers; Storm2",""],
 ["Exclude (description)","Experience","5+ years; 6+ years; 7+ years; 8+ years; 10+ years",""],
]
R = F.rules_from_rows(ROWS)

def fam(t): return F.classify_title(t, R)[0]

def test_titles():
    assert fam("AI Engineer") == "AI app"
    assert fam("Forward Deployed Engineer, New York") == "FDE / client-facing"
    assert fam("Forward-Deployed Engineer") == "FDE / client-facing"
    assert fam("Software Engineer, New Grad 2027") == "SDE"
    assert fam("Software Engineer I") == "SDE"
    assert fam("Junior Software Engineer - Rokt Residency") == "SDE"
    assert fam("Machine Learning Engineer, Early Career") == "SDE"
    assert fam("Software Engineer") is None              # no early flag
    assert fam("Machine Learning Engineer") is None
    assert fam("Senior AI Engineer") is None
    assert fam("AI Engineer II") is None
    assert fam("Staff Forward Deployed Engineer") is None
    assert fam("Engineering Manager, AI") is None
    assert fam("AI Research Scientist") is None
    assert fam("Software Engineer Intern") is None
    assert fam("Sr. Solutions Engineer") is None
    assert fam("Associate AI Engineer") == "AI app"
    assert fam("Lead Generation Specialist") is None

def test_experience():
    assert F.too_much_experience("Requires 5+ years of Python", R)
    assert F.too_much_experience("7-10 years experience", R)
    assert not F.too_much_experience("0-2 years of experience", R)
    assert not F.too_much_experience("3+ years preferred", R)
    assert not F.too_much_experience(None, R)

def test_location():
    L = F.location_status
    assert L(["San Francisco, CA"]) == "us"
    assert L(["New York, NY"]) == "us"
    assert L(["Remote - US"]) == "us"
    assert L(["Remote (United States)"]) == "us"
    assert L(["Toronto, Canada"]) == "non-us"
    assert L(["London, UK"]) == "non-us"
    assert L(["Bengaluru, India"]) == "non-us"
    assert L(["Remote - Canada"]) == "non-us"
    assert L(["Remote - EMEA"]) == "non-us"
    assert L(["London", "New York"]) == "us"             # any US location keeps it
    assert L(["Remote"]) == "unclear"
    assert L(["Remote"], ["US"]) == "us"
    assert L(["Remote"], ["GB"]) == "non-us"
    assert L(["Albuquerque, New Mexico"]) == "us"
    assert L(["Mexico City, Mexico"]) == "non-us"
    assert L(["Hyderabad, IN"]) == "non-us"
    assert L(["Indianapolis, IN"]) == "us"

def test_board_discovery():
    from checker import ats
    t = "apply https://job-boards.greenhouse.io/anthropic/jobs/123 and https://jobs.ashbyhq.com/ramp/abc https://jobs.lever.co/palantir/x"
    assert ats.boards_in_text(t) == {("greenhouse","anthropic"),("ashby","ramp"),("lever","palantir")}

def test_new_rules():
    assert fam("AI/ML Engineer - Sr Associate/Consultant") is None
    assert fam("AVP AI Software Engineer") is None
    assert fam("MVP Builder AI Engineer") == "AI app"
    assert F.excluded_company("Jobs via eFinancialCareers", R)
    assert not F.excluded_company("Cohere", R)
    a = F.dedupe_key("DMC Engineering", "Entry Level Software Engineer (Mines Spring 2027)")
    b = F.dedupe_key("DMC Engineering ", "Entry Level Software Engineer (UIUC Spring 2027)")
    assert a == b
    assert F.dedupe_key("Chalk", "Forward Deployed Engineer - New Grad") != F.dedupe_key("Chalk", "Forward Deployed Engineer")
    assert F.pretty_company("graymatter-robotics") == "Graymatter Robotics"
    assert F.pretty_company("Cohere") == "Cohere"

def test_level_numbers():
    assert fam("AI Engineer 5 (MLX, Agentic AI)") is None
    assert fam("GPT-4 AI Engineer") == "AI app"
    assert fam("Web3 AI Engineer") == "AI app"
    assert fam("Software Engineer, New Grad 2027") == "SDE"

def test_dedupe_key_variants():
    k = F.dedupe_key
    assert k("DMC Engineering - Campus Recruiting ", "Entry Level Software Engineer (Mines Spring 2027)") == \
           k("DMC Engineering", "Entry Level Software Engineer (UIUC Spring 2027)")
    assert k("BeaconFire Inc.", "Fulltime Junior AI Engineer") == k("BeaconFire", "Junior AI Engineer")
    assert k("AceStack", "GenAI / Agentic AI Engineer :  Jersey City, NJ (Hybrid) : FTE") == \
           k("AceStack LLC", "GenAI / Agentic AI Engineer")
    assert k("OpenAI", "Applied AI Engineer, Plugins") == k("OpenAI", "Applied AI Engineer, Plugins (Remote)")
    assert k("Chalk", "Forward Deployed Engineer - New Grad") != k("Chalk", "Forward Deployed Engineer")
    assert k("Nebius", "Forward Deployed Engineer") != k("Monday.Com", "Forward Deployed Engineer")
    assert F.is_aggregator_link("https://www.linkedin.com/jobs/view/1")
    assert not F.is_aggregator_link("https://jobs.ashbyhq.com/openai/1")

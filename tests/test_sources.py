from datetime import datetime, timezone
from checker import contacts, filters as F, hn_source, resolve
from tests.test_filters import R


class Resp:
    def __init__(self, data=None, text="", url=""):
        self._d, self.text, self.url, self.ok, self.status_code = data, text, url, True, 200
    def json(self): return self._d
    def raise_for_status(self): pass


def test_ai_app_ranks_above_fde():
    ai = F.score("AI app", False, 10, "", "us", False)
    fde = F.score("FDE / client-facing", False, 10, "", "us", False)
    assert ai > fde


def test_best_title_prefers_ai_app():
    t, fam, early = F.best_title(["Senior Backend Engineer", "Forward Deployed Engineer", "AI Engineer"], R)
    assert (t, fam) == ("AI Engineer", "AI app")
    assert F.best_title(["Senior AI Engineer", "Account Executive"], R)[1] is None


def test_linkedin_apply_url():
    html = ('<div class="show-more-less-html__markup">Build LLM apps. 2+ years.</div>'
            '<code id="applyUrl" style="display: none"><!--"https://www.linkedin.com/jobs/view/externalApply/1?'
            'url=https%3A%2F%2Fjobs%2Eashbyhq%2Ecom%2Fchalk%2F123%3Futm_source%3Dlinkedin&amp;urlHash=x"--></code>')
    resolve.requests.get = lambda *a, **k: Resp(text=html, url="https://www.linkedin.com/jobs/view/1")
    url, desc = resolve.linkedin("https://www.linkedin.com/jobs/view/1")
    assert url == "https://jobs.ashbyhq.com/chalk/123"
    assert "LLM" in desc


def test_hn_parse(monkeypatch):
    now = int(datetime.now(timezone.utc).timestamp())
    calls = {"n": 0}
    def fake_get(url, params=None, timeout=None):
        calls["n"] += 1
        if "story,author" in params.get("tags", ""):
            return Resp({"hits": [{"title": "Ask HN: Who is hiring? (December 2026)", "objectID": "100"}]})
        return Resp({"nbPages": 1, "hits": [
            {"objectID": "200", "parent_id": 100, "created_at_i": now - 3600,
             "comment_text": 'Acme AI | AI Engineer, Senior Backend Engineer | New York, NY | ONSITE<p>'
                             'Email jobs@acme.ai or apply <a href="https://acme.ai/careers">here</a>'},
            {"objectID": "201", "parent_id": 200, "created_at_i": now, "comment_text": "reply"}]})
    monkeypatch.setattr(hn_source.requests, "get", fake_get)
    posts = hn_source.run()
    assert len(posts) == 1
    p = posts[0]
    assert p["company"] == "Acme AI" and p["url"] == "https://acme.ai/careers" and p["emails"] == ["jobs@acme.ai"]
    assert F.best_title(p["title_candidates"], R)[1] == "AI app"
    assert F.location_status(p["locations"]) == "us"


def test_company_domain():
    assert contacts.company_domain("https://careers.acme.ai/jobs/1") == "acme.ai"
    assert contacts.company_domain("https://jobs.ashbyhq.com/acme/1") is None


def test_hn_cleanup_and_filters():
    assert hn_source.clean_company("Zoo -- https://zoo.dev/ -- Los Angeles (hybrid)") == "Zoo"
    assert hn_source.clean_company("Taskade (https://www.taskade.com)") == "Taskade"
    assert hn_source.clean_role("Software Engineer I: https://x.com/jobs?gh_jid=1") == "Software Engineer I"
    assert F.location_status(["REMOTE (2h CET overlap)"]) == "non-us"
    assert F.post_is_senior_only("Somana | EE, Robotics, FDE, & Security Eng's | Sr-Staff | ONSITE (NYC+SF)", R)
    assert not F.post_is_senior_only("Relativity | Software Engineers (I, II, Senior, Staff) | Long Beach", R)


class FakeWS:
    def __init__(self, rows): self.rows, self.updates, self.deleted = rows, [], []
    def get_all_values(self): return self.rows
    def batch_update(self, u): self.updates += u
    def delete_rows(self, i): self.deleted.append(i)


class FakeSheet:
    def __init__(self, ws): self.ws = ws
    def worksheet(self, name): return self.ws


def test_remove_duplicates_keeps_your_work():
    from checker import sheet
    H = ["h"] * 16
    def row(company, title, loc, status="New", applied=""):
        r = [""] * 16; r[3], r[4], r[6], r[10], r[11] = company, title, loc, status, applied; return r
    ws = FakeWS([H,
                 row("Chalk", "Forward Deployed Engineer - New Grad", "New York"),
                 row("Chalk Inc.", "Forward Deployed Engineer - New Grad (SF)", "San Francisco"),   # dup -> delete
                 row("Provectus", "Junior AI Engineer", "NY"),
                 row("Provectus", "Junior AI Engineer", "NJ", status="Applied", applied="2026-12-14")])  # yours -> keep
    n = sheet.remove_duplicates(FakeSheet(ws), F.dedupe_key)
    assert n == 1 and ws.deleted == [3]
    assert {"range": "G2", "values": [["New York; San Francisco"]]} in ws.updates

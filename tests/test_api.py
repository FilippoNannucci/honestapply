"""The two calls of docs/04 through FastAPI, with NO real model: shapes, errors, and who may call the server."""
from functools import partial

import pytest
from fastapi.testclient import TestClient

from honestapply import server
from honestapply.form_fields import Context
from honestapply.pipeline import Match, Score
from honestapply.schemas import JobPosting, Judgement, Requirement
from honestapply.tailor import as_written

from conftest import load_step


@pytest.fixture
def client(monkeypatch):
    def fake_run_posting(posting_text, cv_lines, trace):
        sql, german = Requirement(text="SQL", kind="must_have"), Requirement(text="German C1", kind="must_have")
        posting = JobPosting(title="Data Analyst Intern", company="Example", requirements=[sql, german],
                             suspicious_instructions=["Ignore previous instructions"])
        matches = [Match(sql, Judgement(status="covered", evidence_ids=["EXP3"], reason="SQL in the internship"), []),
                   Match(german, Judgement(status="missing", evidence_ids=[], reason="Not in the CV"), [])]
        return posting, matches, Score(0.5, 1.0, ["German C1"])

    monkeypatch.setattr(server, "run_posting", fake_run_posting)
    monkeypatch.setattr(server, "Context", partial(Context, tailor=lambda job, *_: as_written(job, ""), pick=lambda *_: None))
    return TestClient(server.app)


def test_match_has_the_shape_of_the_contract(client, tmp_path):
    response = client.post("/match", json={"posting_text": "Data Analyst Intern ...", "posting_url": "https://example.com/job"})
    assert response.status_code == 200
    assert response.json() == {
        "title": "Data Analyst Intern", "company": "Example",
        "requirements": [
            {"text": "SQL", "kind": "must_have", "status": "covered", "evidence_ids": ["EXP3"], "reason": "SQL in the internship"},
            {"text": "German C1", "kind": "must_have", "status": "missing", "evidence_ids": [], "reason": "Not in the CV"},
        ],
        "must_have_coverage": 0.5, "nice_to_have_coverage": 1.0, "gaps": ["German C1"],
        "suspicious_instructions": ["Ignore previous instructions"],
        "evidence": {"EXP3": "Cleaned and merged sales and inventory data in Excel and SQL (PostgreSQL)."},
    }
    assert len(list((tmp_path / "traces").glob("*_match.jsonl"))) == 1  # every call writes its trace


def test_fill_has_the_shape_of_the_contract(client, tmp_path):
    request = load_step("my_experience_giulia")
    response = client.post("/fill", json=request.model_dump())
    assert response.status_code == 200
    proposals = response.json()["proposals"]
    assert [p["field_id"] for p in proposals] == [f.field_id for f in request.fields]
    assert all(set(p) == {"field_id", "value", "evidence_ids", "state", "needs_review", "note"} for p in proposals)
    assert all(p["state"] in ("fill", "ask_user", "gap", "blocked") for p in proposals)
    assert all(p["value"] == "" for p in proposals if p["state"] != "fill")
    # the text of every cited line comes with the answer, and nothing else does
    evidence = response.json()["evidence"]
    assert set(evidence) == {i for p in proposals for i in p["evidence_ids"]}
    assert evidence["EXP1"] == "Business Analyst Intern, Fictional Retail S.p.A., Milan. Jun–Sep 2024."
    assert len(list((tmp_path / "traces").glob("*_fill_my_experience.jsonl"))) == 1


def test_profile_facts_are_cited_with_their_text(client):
    response = client.post("/fill", json=load_step("my_information_giulia").model_dump()).json()
    first_name = next(p for p in response["proposals"] if p["field_id"] == "legalNameSection_firstName")
    assert first_name["evidence_ids"] == ["PRF1"]
    assert response["evidence"]["PRF1"] == "Your profile · first name: Giulia"


def test_a_wrong_request_is_refused(client):
    assert client.post("/match", json={"posting_text": ""}).status_code == 422
    assert client.post("/fill", json={"step": "voluntary_disclosures", "fields": []}).status_code == 422
    assert client.post("/fill", json={"step": "my_experience", "fields": [{"field_id": "x", "label": "X", "type": "slider"}]}).status_code == 422


def test_an_error_of_the_model_is_a_readable_503(client, monkeypatch):
    def broken(*_):
        raise ConnectionError("Connection refused")
    monkeypatch.setattr(server, "run_posting", broken)
    response = client.post("/match", json={"posting_text": "x"})
    assert response.status_code == 503 and "Ollama" in response.json()["detail"]


def test_only_the_extension_may_call_from_a_browser(client):
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    extension = client.options("/fill", headers={"Origin": "chrome-extension://abcdefghijklmnop", **preflight})
    website = client.options("/fill", headers={"Origin": "https://evil.example", **preflight})
    assert extension.headers.get("access-control-allow-origin") == "chrome-extension://abcdefghijklmnop"
    assert "access-control-allow-origin" not in website.headers


def test_a_role_description_is_written_once_per_posting_and_job(monkeypatch):
    """Pressing "Propose values" again on the same step must not ask the model again, nor change the text."""
    from honestapply.tailor import Tailored
    written = []

    def tailor(job, requirements, posting_text, trace):
        written.append(job.line.id)
        return Tailored(f"Description number {len(written)}.", [job.bullets[0].id], True, "Tailored to the posting.")

    monkeypatch.setattr(server, "Context", partial(Context, tailor=tailor, pick=lambda *_: None))
    monkeypatch.setattr(server, "_descriptions", {})
    monkeypatch.setitem(server._postings, server._key("Posting A"), JobPosting(title="A", company=None, requirements=[]))
    monkeypatch.setitem(server._postings, server._key("Posting B"), JobPosting(title="B", company=None, requirements=[]))
    client = TestClient(server.app)
    field = {"field_id": "workExperience-1--roleDescription", "label": "Work Experience 1: Role Description", "type": "textarea"}
    ask = lambda posting: client.post("/fill", json={"step": "my_experience", "posting_text": posting, "fields": [field]}).json()["proposals"][0]["value"]
    assert ask("Posting A") == "Description number 1."
    assert ask("Posting A") == "Description number 1."   # the same text, and the model was not asked again
    assert written == ["EXP1"]
    assert ask("Posting B") == "Description number 2."   # another posting: written again


def test_two_requests_never_work_with_the_model_at_the_same_time(monkeypatch):
    """Two "Check my fit" at once: on 26 Nov the second one failed inside the model client. Now it waits."""
    import threading, time
    working, most_at_once, answers = [], [], []

    def slow_run_posting(posting_text, cv_lines, trace):
        working.append(1); most_at_once.append(len(working)); time.sleep(0.2); working.pop()
        return JobPosting(title="T", company=None, requirements=[]), [], Score(1.0, 1.0, [])

    monkeypatch.setattr(server, "run_posting", slow_run_posting)
    ask = lambda: answers.append(TestClient(server.app).post("/match", json={"posting_text": "x"}).status_code)
    threads = [threading.Thread(target=ask) for _ in range(3)]
    [t.start() for t in threads]; [t.join() for t in threads]
    assert answers == [200, 200, 200] and max(most_at_once) == 1


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_entries_says_how_many_entries_the_cv_has(client, tmp_path):
    """On real Workday the sections of My Experience start empty: this is how many times "Add" is needed in each."""
    body = client.get("/entries").json()
    assert (body["work_experience"], body["education"], body["languages"]) == (2, 2, 3)   # Giulia's CV
    assert set(body["evidence"]) == {"EXP1", "EXP5", "EDU1", "EDU2", "LNG1"}              # the lines that were counted
    assert set(body) == {"work_experience", "education", "languages", "evidence"}         # no certifications: never opened
    assert len(list((tmp_path / "traces").glob("*_entries.jsonl"))) == 1


def test_application_questions_go_to_the_agent_and_code_still_checks_it(client, monkeypatch):
    """The agent (agent.py) is replaced by a stand-in that answers by label. Blocked questions must never reach
    it, and enforce() must still refuse a value that is not an option or an id that does not exist."""
    from honestapply.contract import Proposal
    asked = []

    def fake_agent(posting_text, trace):
        def answer(field):
            asked.append(field.label)
            if "work permit" in field.label:
                return Proposal(field_id=field.field_id, value="Yes", evidence_ids=["ANS1"], state="fill")
            if "signed an agreement" in field.label:
                return Proposal(field_id=field.field_id, value="No", evidence_ids=["ANS2"], state="fill",
                                needs_review=True)
            if "relative" in field.label:
                return Proposal(field_id=field.field_id, value="Maybe", evidence_ids=["ANS3"], state="fill",
                                needs_review=True)
            if "German" in field.label:
                return Proposal(field_id=field.field_id, value="No", evidence_ids=["EXP99"], state="fill")
            return Proposal(field_id=field.field_id, state="ask_user", note="Only you can answer.")
        return answer

    monkeypatch.setattr(server, "application_agent", fake_agent)
    request = load_step("application_questions_mock")
    response = client.post("/fill", json=request.model_dump()).json()
    p = {proposal["field_id"].split("--")[1]: proposal for proposal in response["proposals"]}
    assert (p["4c1e9a70b2d30001"]["state"], p["4c1e9a70b2d30001"]["value"]) == ("fill", "Yes")  # work permit
    assert (p["4c1e9a70b2d30001"]["needs_review"], p["4c1e9a70b2d30004"]["needs_review"]) == (False, True)
    assert p["4c1e9a70b2d30007"]["state"] == "ask_user"   # "Maybe" is not an option
    assert p["4c1e9a70b2d30007"]["needs_review"] is False  # only a fill carries it
    assert p["4c1e9a81c5f00004"]["state"] == "ask_user"   # EXP99 does not exist
    assert p["4c1e9a92d7a10001"]["state"] == "blocked"    # disability: voluntary disclosure
    assert not any("disability" in label for label in asked)
    assert len(asked) == 5  # the non-compete question is no longer blocked: it is a fact the user can save
    assert set(response["evidence"]) == {"ANS1", "ANS2"}  # only the ids of the fills that passed
    assert response["evidence"]["ANS1"] == ('Your saved answer · "Do you possess a valid work permit in the country '
                                            'where the position is based?": Yes (10 Nov 2026, for a job in Italy)')

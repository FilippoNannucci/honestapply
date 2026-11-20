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
    }
    assert len(list((tmp_path / "traces").glob("*_match.jsonl"))) == 1  # every call writes its trace


def test_fill_has_the_shape_of_the_contract(client, tmp_path):
    request = load_step("my_experience_giulia")
    response = client.post("/fill", json=request.model_dump())
    assert response.status_code == 200
    proposals = response.json()["proposals"]
    assert [p["field_id"] for p in proposals] == [f.field_id for f in request.fields]
    assert all(set(p) == {"field_id", "value", "evidence_ids", "state", "note"} for p in proposals)
    assert all(p["state"] in ("fill", "ask_user", "gap", "blocked") for p in proposals)
    assert all(p["value"] == "" for p in proposals if p["state"] != "fill")
    assert len(list((tmp_path / "traces").glob("*_fill_my_experience.jsonl"))) == 1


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


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"

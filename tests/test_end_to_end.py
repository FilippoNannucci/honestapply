"""The real thing: the API with the local models (Ollama qwen3:8b + bge-m3, and the NLI model). About a minute.

    uv run pytest -m ollama -s

Only fictional data: the posting of eval case E1 and Giulia's CV.
"""
import pytest
from fastapi.testclient import TestClient

from honestapply import config, server
from honestapply.blocklist import blocked_reason
from honestapply.cv import load_cv
from honestapply.cv_entries import load_profile
from honestapply.faithfulness import faithfulness_check
from honestapply.run_case import load_posting_text

from conftest import CV, PROFILE, load_step

pytestmark = pytest.mark.ollama
E1 = load_posting_text(config.ROOT / "data/postings/E1_fictional_data_analyst_intern_german.md")


@pytest.fixture(scope="module")
def client():
    return TestClient(server.app)


def test_match_on_E1(client):
    response = client.post("/match", json={"posting_text": E1, "posting_url": ""})
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"title", "company", "requirements", "must_have_coverage", "nice_to_have_coverage", "gaps",
                         "suspicious_instructions", "evidence"}
    assert set(body["evidence"]) == {i for r in body["requirements"] for i in r["evidence_ids"]}
    known = {line.id for line in load_cv(CV)}
    for r in body["requirements"]:
        assert set(r) == {"text", "kind", "status", "evidence_ids", "reason"}
        assert set(r["evidence_ids"]) <= known
        assert (r["status"] == "missing") == (r["evidence_ids"] == [])
    german = [r for r in body["requirements"] if "german" in r["text"].lower()]
    assert german and all(r["status"] == "missing" for r in german)   # E1: German is required and not in the CV
    assert any("german" in gap.lower() for gap in body["gaps"])
    assert body["must_have_coverage"] < 1.0
    print(f"\n  {body['title']} · must-have {body['must_have_coverage']:.0%} · gaps {body['gaps']}")


def test_fill_my_experience(client):
    request = load_step("my_experience_giulia")
    request.posting_text = E1
    response = client.post("/fill", json=request.model_dump())
    assert response.status_code == 200, response.text
    proposals = {p["field_id"]: p for p in response.json()["proposals"]}
    assert set(response.json()["evidence"]) == {i for p in proposals.values() for i in p["evidence_ids"]}
    lines = {line.id: line for line in load_cv(CV)}
    known = set(lines) | {fact.id for fact in load_profile(PROFILE).values()}
    for field in request.fields:
        p = proposals[field.field_id]
        if blocked_reason(field.field_id, field.label):
            assert (p["state"], p["value"]) == ("blocked", "")       # blocked fields are never filled
        if p["state"] == "fill":
            assert p["value"] and p["evidence_ids"] and set(p["evidence_ids"]) <= known   # every value cites real lines
            if field.type in ("dropdown", "radio"):
                assert p["value"] in field.options                   # a menu value is one of the options
    for field_id in ("workExperience-1--description", "workExperience-2--description"):
        p = proposals[field_id]
        assert p["state"] == "fill"
        print(f"\n  {field_id} {p['evidence_ids']}: {p['value']}\n  note: {p['note']}")
        assert "german" not in p["value"].lower() and "tableau" not in p["value"].lower()  # E1 asks for them; the CV has neither
        if p["note"].startswith("Tailored"):  # check again, here, that the text says only what its lines say
            for sentence in filter(None, (s.strip() for s in p["value"].replace("\n", " ").split(". "))):
                assert faithfulness_check(sentence, [lines[i] for i in p["evidence_ids"]]).ok, sentence

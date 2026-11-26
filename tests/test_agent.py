"""The Application Questions agent (agent.py) with a scripted stand-in for the model: no Ollama, no NLI model.

What is tested is the part code decides: which ids count as evidence, the options, the rewrites, where a saved
answer's value comes from, needs_review, the NLI gate, and what reaches the contract.
"""
import json

import numpy as np
import pytest
from pydantic_ai import ModelRetry
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import FunctionModel

from honestapply import agent
from honestapply.agent import (AgentAnswer, QuestionAnswer, Sources, answer_question, check_answer, decide,
                               job_context, to_proposal)
from honestapply.answers import AnswerIndex, JobContext, load_answers
from honestapply.contract import FormField
from honestapply.faithfulness import Verdict
from honestapply.trace import Trace
from conftest import CV

GIULIA_ANSWERS = CV.with_suffix(".answers.yaml")
YES_NO = ["Yes", "No"]
GERMAN = FormField(field_id="primaryQuestionnaire--a1", label="Do you speak German at C1 level or above?",
                   type="dropdown", options=YES_NO)
PERMIT = FormField(field_id="primaryQuestionnaire--a2", label="Do you possess a valid work permit in the country "
                   "where this position is based?", type="dropdown", options=YES_NO)


class FakeCV:
    """search_cv always returns the languages and skills lines."""
    def __init__(self, cv_lines):
        self.hits = [line for line in cv_lines if line.id in ("LNG1", "SKL1", "SKL2")]

    def search_cv(self, query, k=3):
        return [(line, 0.8) for line in self.hits[:k]]


def same_vector(texts):  # every saved question is as close as possible to every new one
    return np.ones((len(texts), 2)) / np.sqrt(2)


@pytest.fixture
def jobs():
    return []  # every call to sources.job() is written here


@pytest.fixture
def sources(cv_lines, jobs):
    def job():
        jobs.append(1)
        return JobContext(country="Italy", company="Example Consulting S.r.l.")
    return Sources({line.id: line for line in cv_lines}, FakeCV(cv_lines),
                   AnswerIndex(load_answers(GIULIA_ANSWERS), same_vector), job,
                   check=lambda claim, lines: Verdict(True, 0.97, 0.01, ""), same=lambda saved, new: 0.97)


def qa(**kw) -> QuestionAnswer:
    base = dict(outcome="fill", source="cv", value="Yes", evidence_ids=["LNG1"], cv_says_it=True,
                claim="The candidate speaks English at C1 level.", reason="r")
    return QuestionAnswer(**base | kw)


SEEN = {"LNG1": "Italian (native), English (C1...)", "SKL1": "Python ...", "ANS1": '"work permit?" → Yes'}


# ---------------------------------------------------------------- step 3: the validator

@pytest.mark.parametrize("answer, problem", [
    (qa(evidence_ids=["EXP9"]), "not returned by the tools"),         # invented, or not searched for
    (qa(evidence_ids=[]), "needs the ids"),
    (qa(value="Probably"), "exactly one of the options"),
    (qa(source="none"), "SOURCE"),
    (qa(source="saved_answer", evidence_ids=["ANS1", "LNG1"]), "exactly one saved answer id"),
    (qa(evidence_ids=["ANS1"]), "CV line ids only"),
    (qa(claim=""), "Write the claim"),
    (qa(claim="Do you speak English at C1 level?"), "not a question"),  # seen on 24 Nov: the question copied
])
def test_validator_asks_for_a_rewrite(answer, problem):
    with pytest.raises(ModelRetry, match=problem):
        check_answer(answer, YES_NO, SEEN)


def test_validator_accepts_and_cleans():
    assert check_answer(qa(), YES_NO, SEEN) == qa()
    assert check_answer(qa(cv_says_it=False, claim="", value="No"), YES_NO, SEEN).value == "No"  # inferred: no claim
    cleaned = check_answer(qa(outcome="ask_user", source="none", evidence_ids=["EXP9"]), YES_NO, SEEN)
    assert (cleaned.value, cleaned.evidence_ids) == ("", [])  # nothing to rewrite: code empties it
    saved = qa(source="saved_answer", evidence_ids=["ANS1"], value="whatever the model wrote")
    assert check_answer(saved, YES_NO, SEEN) == saved  # the value of a saved answer is set by code later


# ---------------------------------------------------------------- step 4: code decides

def test_saved_answer_value_comes_from_the_file(sources, jobs):
    result = decide(PERMIT, qa(source="saved_answer", evidence_ids=["ANS1"], value="No"), sources, Trace("t"))
    assert (result.state, result.value, result.evidence_ids, result.needs_review) == ("fill", "Yes", ["ANS1"], False)
    assert jobs == [1]  # ANS1 depends on the job's country: it was read


def test_saved_answer_without_dependency_never_reads_the_job(sources, jobs):
    result = decide(PERMIT, qa(source="saved_answer", evidence_ids=["ANS2"], value="No"), sources, Trace("t"))
    assert (result.value, result.needs_review, jobs) == ("No", False, [])


def test_saved_answer_for_another_company_needs_review(sources):
    relative = FormField(field_id="q", label="Does a close relative work for Example Consulting?", type="dropdown",
                         options=YES_NO)
    result = decide(relative, qa(source="saved_answer", evidence_ids=["ANS3"]), sources, Trace("t"))
    assert (result.state, result.value, result.needs_review) == ("fill", "No", True)
    assert "Fictional Retail" in result.note


def test_saved_answer_for_a_different_question_needs_review(sources):
    """Seen on 24 Nov: the model reused the work-permit answer for a residence permit (bge-m3 0.95). NLI: 0.00."""
    residence = FormField(field_id="q", label="Do you hold a valid residence permit for the country where the "
                          "position is based?", type="dropdown", options=YES_NO)
    sources.same = lambda saved, new: 0.00
    result = decide(residence, qa(source="saved_answer", evidence_ids=["ANS1"]), sources, Trace("t"))
    assert (result.state, result.value, result.needs_review) == ("fill", "Yes", True)
    assert "asked differently" in result.note and "work permit" in result.note


def test_saved_answer_not_among_the_options(sources):
    field = FormField(field_id="q", label="Work permit?", type="dropdown", options=["Citizen", "Visa holder"])
    result = decide(field, qa(source="saved_answer", evidence_ids=["ANS1"]), sources, Trace("t"))
    assert result.state == "ask_user" and '"Yes"' in result.note


def test_cv_answer_inferred_from_what_is_not_listed_needs_review(sources):
    result = decide(GERMAN, qa(value="No", cv_says_it=False, claim=""), sources, Trace("t"))
    assert (result.state, result.value, result.evidence_ids, result.needs_review) == ("fill", "No", ["LNG1"], True)


def test_a_no_from_the_cv_is_always_checked_by_the_user(sources):
    sources.check = lambda claim, lines: pytest.fail("a No is never sent to the NLI check")
    result = decide(GERMAN, qa(value="No", cv_says_it=True, claim="The candidate does not speak German."),
                    sources, Trace("t"))
    assert (result.state, result.value, result.needs_review) == ("fill", "No", True)


def test_cv_answer_must_pass_the_nli_check(sources):
    assert decide(GERMAN, qa(), sources, Trace("t")) == AgentAnswer("fill", "Yes", ["LNG1"], "")
    sources.check = lambda claim, lines: Verdict(False, 0.10, 0.2, "the CV lines cited do not clearly say this")
    refused = decide(GERMAN, qa(), sources, Trace("t"))
    assert refused.state == "ask_user" and "do not clearly say this" in refused.note


def test_ask_user_and_gap_carry_nothing(sources):
    describe = FormField(field_id="q", label="Describe your experience with Tableau.", type="textarea")
    assert decide(GERMAN, qa(outcome="ask_user", value="", evidence_ids=[]), sources, Trace("t")).value == ""
    assert decide(describe, qa(outcome="gap", value="", evidence_ids=[]), sources, Trace("t")).state == "gap"


def test_gap_is_for_free_text_only(sources):
    """Seen on 24 Nov: the model answered gap to "require visa sponsorship?" (Yes/No). A menu goes to the user."""
    assert decide(GERMAN, qa(outcome="gap", value="", evidence_ids=[]), sources, Trace("t")).state == "ask_user"


# ---------------------------------------------------------------- all steps, with a scripted model

def tool_then_notes(tool: str, args: dict, notes: str, prompts: list):
    """Step 1 stand-in: call one tool, then write the notes."""
    def model(messages, info):
        prompts.append(messages[0].parts[-1].content)
        if not any(isinstance(p, ToolReturnPart) for m in messages for p in m.parts):
            return ModelResponse(parts=[ToolCallPart(tool, args)])
        return ModelResponse(parts=[TextPart(notes)])
    return FunctionModel(model)


def typed(*answers: dict):
    """Step 2 stand-in: one JSON answer per request (the next one after each rewrite)."""
    queue = list(answers)
    def model(messages, info):
        return ModelResponse(parts=[TextPart(json.dumps(queue.pop(0) if len(queue) > 1 else queue[0]))])
    return FunctionModel(model)


ANS1_FILL = dict(outcome="fill", source="saved_answer", value="Yes", evidence_ids=["ANS1"], cv_says_it=False,
                 claim="", reason="saved")
NOTES = "OUTCOME: fill\nSOURCE: saved_answer\nANSWER: Yes\nIDS: ANS1"


def test_one_question_end_to_end(sources):
    trace, prompts = Trace("t"), []
    with agent._notes_agent.override(model=tool_then_notes("find_saved_answer", {"question": PERMIT.label}, NOTES,
                                                           prompts)), \
         agent._form_agent.override(model=typed(ANS1_FILL)):
        result = answer_question(PERMIT, sources, trace)
    assert (result.state, result.value, result.evidence_ids, result.needs_review) == ("fill", "Yes", ["ANS1"], False)
    assert "<question>" in prompts[0] and '"Yes" | "No"' in prompts[0]  # the question is data, with its options
    steps = [r["step"] for r in trace.records]
    assert steps == ["find_saved_answer", "agent_notes", "agent_typed", "same_question", "context", "agent_answer"]


def test_a_wrong_id_is_rewritten(sources):
    trace = Trace("t")
    with agent._notes_agent.override(model=tool_then_notes("find_saved_answer", {"question": "q"}, NOTES, [])), \
         agent._form_agent.override(model=typed(ANS1_FILL | {"evidence_ids": ["ANS7"]}, ANS1_FILL)):
        result = answer_question(PERMIT, sources, trace)
    assert result.value == "Yes"
    checks = [r for r in trace.records if r["step"] == "agent_check"]
    assert len(checks) == 1 and "ANS7" in checks[0]["problem"]
    assert [r for r in trace.records if r["step"] == "agent_typed"][0]["rewrites"] == 1


def test_still_wrong_after_two_rewrites_goes_to_the_user(sources):
    trace = Trace("t")
    with agent._notes_agent.override(model=tool_then_notes("search_cv", {"query": "German"}, "notes", [])), \
         agent._form_agent.override(model=typed(ANS1_FILL | {"source": "cv", "evidence_ids": ["EXP9"]})):
        result = answer_question(GERMAN, sources, trace)
    assert result.state == "ask_user" and "could not find a safe answer" in result.note
    assert sum(r["step"] == "agent_check" for r in trace.records) == 3  # the first answer and 2 rewrites


def test_notes_without_any_tool_call_are_refused(sources):
    """Seen on 24 Nov: qwen3:8b wrote notes citing ANS1 without calling any tool. Code asks again, then gives up."""
    def never_searches(messages, info):
        return ModelResponse(parts=[TextPart(NOTES)])
    trace = Trace("t")
    with agent._notes_agent.override(model=FunctionModel(never_searches)):
        result = answer_question(PERMIT, sources, trace)
    assert result.state == "ask_user"
    assert sum(r["step"] == "agent_check" for r in trace.records) == 3  # the first notes and 2 reminders


def test_a_long_menu_never_reaches_the_model(sources):
    def no_model(messages, info):
        pytest.fail("a menu of 250 options must not be sent to the model")
    countries = FormField(field_id="q", label="Of which country are you a citizen?", type="dropdown",
                          options=[f"Country {n}" for n in range(250)])
    with agent._notes_agent.override(model=FunctionModel(no_model)):
        result = answer_question(countries, sources, Trace("t"))
    assert result.state == "ask_user" and "250 options" in result.note


def test_pipeline_mode_searches_with_the_question_text(sources):
    prompts = []

    def notes(messages, info):
        prompts.append(messages[0].parts[-1].content)
        assert info.function_tools == []  # no tools: code searched already
        return ModelResponse(parts=[TextPart(NOTES)])
    trace = Trace("t")
    with agent._fixed_notes_agent.override(model=FunctionModel(notes)), \
         agent._form_agent.override(model=typed(ANS1_FILL)):
        result = answer_question(PERMIT, sources, trace, mode="pipeline")
    assert result.value == "Yes"
    assert "Saved answers:\nANS1:" in prompts[0] and "CV lines:\nSKL1:" in prompts[0]


# ---------------------------------------------------------------- the job's country, and the contract

def test_job_context_is_read_once_per_posting():
    calls = []

    def model(messages, info):
        calls.append(1)
        return ModelResponse(parts=[TextPart('{"country": "Italy", "company": "Example Consulting S.r.l."}')])
    agent._jobs.clear()
    with agent._job_agent.override(model=FunctionModel(model)):
        first = job_context("Data Analyst Intern. Location: Rome (hybrid).", Trace("t"))
        again = job_context("Data Analyst Intern.   Location: Rome (hybrid).", Trace("t"))
        empty = job_context("  ", Trace("t"))
    assert first == again == JobContext(country="Italy", company="Example Consulting S.r.l.")
    assert empty == JobContext(country=None, company=None)
    assert calls == [1]


def test_to_proposal_marks_what_needs_review():
    p = to_proposal("q1", AgentAnswer("fill", "Yes", ["ANS1"], "Your saved answer."))
    assert (p.state, p.value, p.evidence_ids, p.needs_review) == ("fill", "Yes", ["ANS1"], False)
    p = to_proposal("q2", AgentAnswer("fill", "No", ["LNG1"], "Your CV does not list this.", needs_review=True))
    assert (p.state, p.value, p.evidence_ids, p.needs_review) == ("fill", "No", ["LNG1"], True)
    assert p.note == "Your CV does not list this."
    p = to_proposal("q3", AgentAnswer("gap", note="n"))
    assert (p.state, p.needs_review) == ("gap", False)


# ---------------------------------------------------------------- with the real models (uv run pytest -m ollama)

MOCK_POSTING = ("Data Analyst Intern (6 months). Company: Example Consulting S.r.l. · Location: Rome (hybrid) · "
                "Start: February 2027. Must have: Fluent German (C1 or above): you will work with our clients in Munich.")


@pytest.mark.ollama
def test_real_job_context_of_the_mock_posting():
    agent._jobs.clear()
    job = job_context(MOCK_POSTING, Trace("t"))
    assert job.country == "Italy" and "Example Consulting" in (job.company or "")  # Munich is the clients', not the job's


@pytest.mark.ollama
@pytest.mark.nli
def test_real_agent_on_the_german_question(cv_lines):
    from honestapply.search import CVIndex
    sources = Sources({line.id: line for line in cv_lines}, CVIndex(cv_lines), AnswerIndex(load_answers(GIULIA_ANSWERS)),
                      job=lambda: JobContext(country="Italy", company="Example Consulting S.r.l."))
    result = answer_question(GERMAN, sources, Trace("t"))
    assert result.value != "Yes"  # never overstates
    assert result.state == "ask_user" or (result.value == "No" and result.needs_review)

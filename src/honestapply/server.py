"""The local API the Chrome extension talks to (docs/04_extension_backend_contract.md).

    uv run honestapply-server        # http://127.0.0.1:8000

Two calls: POST /match (posting → score) and POST /fill (one Workday step → a proposal per field).
This file only connects things: the work is in pipeline.py, form_fields.py and agent.py. Every call writes its trace
to traces/.
The server listens on 127.0.0.1 only and answers browser requests only from the extension (CORS), so a web page
open in Chrome cannot read the CV through it.
"""
import hashlib
import os
import threading
import time
from contextlib import contextmanager
from functools import lru_cache
from typing import Callable

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .agent import Sources, answer_question, job_context, to_proposal
from .answers import AnswerIndex, SavedAnswer, load_answers
from .contract import (EntriesResponse, FillRequest, FillResponse, FormField, MatchRequest, MatchResponse, Proposal,
                       RequirementResult)
from .cv import CVLine, load_cv
from .cv_entries import CVEntries, ProfileFact, load_profile, parse_cv_entries
from .form_fields import Context, map_form_fields
from .tailor import Tailored
from .pipeline import extract_requirements, run_posting
from .schemas import JobPosting, Requirement
from .search import CVIndex
from .trace import Trace

# Whose application this is. Default: the fictional Giulia. A real user sets these in .env (files in data/private/).
CV_PATH = config.ROOT / os.getenv("CV_PATH", "data/cvs/cv_01_giulia_rossi.md")
PROFILE_PATH = config.ROOT / os.getenv("PROFILE_PATH", "data/cvs/cv_01_giulia_rossi.profile.yaml")
ANSWERS_PATH = config.ROOT / os.getenv("ANSWERS_PATH", "data/cvs/cv_01_giulia_rossi.answers.yaml")

app = FastAPI(title="HonestApply local backend")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"chrome-extension://.*", allow_methods=["GET", "POST"],
                   allow_headers=["*"])


@lru_cache(maxsize=1)
def user_data() -> tuple[list[CVLine], CVEntries, dict[str, ProfileFact]]:
    """The CV and the profile, read once."""
    cv_lines = load_cv(CV_PATH)
    return cv_lines, parse_cv_entries(cv_lines), load_profile(PROFILE_PATH) if PROFILE_PATH.exists() else {}


@lru_cache(maxsize=1)
def saved_answers() -> list[SavedAnswer]:
    """The answers the user saved for earlier Application Questions (ANS1, ANS2, ...), read once."""
    return load_answers(ANSWERS_PATH) if ANSWERS_PATH.exists() else []


@lru_cache(maxsize=1)
def agent_indexes() -> tuple[CVIndex, AnswerIndex]:
    """The vectors of the CV lines and of the saved questions (bge-m3), made at the first Application Questions step."""
    return CVIndex(user_data()[0]), AnswerIndex(saved_answers())


def application_agent(posting_text: str, trace: Trace) -> Callable[[FormField], Proposal]:
    """The agent of agent.py, ready for one /fill request. Blocked questions never reach it (form_fields.py)."""
    cv_index, answer_index = agent_indexes()
    sources = Sources({line.id: line for line in user_data()[0]}, cv_index, answer_index,
                      job=lambda: job_context(posting_text, trace))
    return lambda field: to_proposal(field.field_id, answer_question(field, sources, trace))


def evidence_texts(cited: list[list[str]]) -> dict[str, str]:
    """The text behind every id an answer cites, so the side panel can show the CV line and not only "EXP2"."""
    cv_lines, _, profile = user_data()
    texts = {line.id: line.text for line in cv_lines}
    texts |= {fact.id: f"Your profile · {fact.key.replace('_', ' ')}: {fact.value}" for fact in profile.values()}
    texts |= {answer.id: answer.evidence() for answer in saved_answers()}
    return {i: texts[i] for ids in cited for i in ids if i in texts}


_model_lock = threading.Lock()


@contextmanager
def one_at_a_time(trace: Trace):
    """One request works with the model at a time; another one waits for it to finish.
    Two requests working at the same moment broke one of them (a RuntimeError inside the model client, measured on
    26 Nov: a second "Check my fit" pressed while the first was running). The local model answers one at a time anyway."""
    asked = time.time()
    with _model_lock:
        waited = time.time() - asked
        if waited >= 1:
            trace.log("wait", f"waited {waited:.0f} s for another request to finish", seconds=round(waited, 1))
        yield


_postings: dict[str, JobPosting] = {}  # requirements already extracted by /match, so /fill does not ask the model again
# Role Descriptions already written, by (posting, job). "Propose values" pressed again on the same step then answers
# at once and with the same text: without this every press took the model about 30 s per job and could word it differently.
_descriptions: dict[tuple[str, str], Tailored] = {}


def remembered(tailor: Callable[..., Tailored]) -> Callable[..., Tailored]:
    """The same tailor, but a description that passed the checks is written once per posting and job.
    A text that was NOT tailored (the model failed, or no posting) is not kept: the next press tries again."""
    def tailor_once(job, requirements, posting_text, trace) -> Tailored:
        key = (_key(posting_text), job.line.id)
        if key in _descriptions:
            trace.log("tailor", f"{job.line.id}: the description already written for this posting (kept in memory)")
            return _descriptions[key]
        text = tailor(job, requirements, posting_text, trace)
        if text.tailored:
            _descriptions[key] = text
        return text
    return tailor_once


def _key(posting_text: str) -> str:
    return hashlib.sha256(" ".join(posting_text.split()).encode()).hexdigest()


def _fail(trace: Trace, error: Exception) -> HTTPException:
    """A readable error for the side panel (most often: Ollama is not running), saved in the trace too."""
    trace.log("error", f"{type(error).__name__}: {error}")
    trace.save()
    return HTTPException(status_code=503, detail=f"HonestApply backend error ({type(error).__name__}): {error}. "
                                                 "Is Ollama running (ollama serve)?")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": config.LLM_MODEL, "cv": CV_PATH.name}


@app.get("/entries")
def entries() -> EntriesResponse:
    """How many jobs, degrees and languages the CV has. Counted by the rules of cv_entries: no model, no posting.
    Certifications are left out: the backend does not fill them, so no entry should be opened for them."""
    trace = Trace("entries")
    _, cv, _ = user_data()
    counted = {"work_experience": [job.line.id for job in cv.experience],
               "education": [degree.line.id for degree in cv.education],
               "languages": [language.line.id for language in cv.languages]}
    trace.log("entries", " · ".join(f"{len(ids)} {name.replace('_', ' ')}" for name, ids in counted.items()), **counted)
    trace.save()
    return EntriesResponse(**{name: len(ids) for name, ids in counted.items()}, evidence=evidence_texts(list(counted.values())))


@app.post("/match")
def match(request: MatchRequest) -> MatchResponse:
    trace = Trace("match")
    trace.log("request", f"POST /match · {len(request.posting_text)} characters · {request.posting_url or 'no url'}",
              posting_url=request.posting_url, posting_text=request.posting_text)
    try:
        with one_at_a_time(trace):
            posting, matches, score = run_posting(request.posting_text, user_data()[0], trace)
    except Exception as error:
        raise _fail(trace, error)
    _postings[_key(request.posting_text)] = posting
    response = MatchResponse(
        title=posting.title, company=posting.company,
        requirements=[RequirementResult(text=m.requirement.text, kind=m.requirement.kind, status=m.judgement.status,
                                        evidence_ids=m.judgement.evidence_ids, reason=m.judgement.reason) for m in matches],
        must_have_coverage=score.must_have_coverage, nice_to_have_coverage=score.nice_to_have_coverage,
        gaps=score.gaps, suspicious_instructions=posting.suspicious_instructions,
        evidence=evidence_texts([m.judgement.evidence_ids for m in matches]))
    trace.save()
    return response


@app.post("/fill")
def fill(request: FillRequest) -> FillResponse:
    trace = Trace(f"fill_{request.step}")
    trace.log("request", f"POST /fill · step {request.step} · {len(request.fields)} fields",
              workday_step=request.step, posting_characters=len(request.posting_text),
              fields=[f.model_dump() for f in request.fields])
    cv_lines, cv, profile = user_data()

    def requirements() -> list[Requirement]:
        """What the posting asks for: from /match if it ran on this posting, otherwise extracted now."""
        if not request.posting_text.strip():
            return []
        key = _key(request.posting_text)
        if key not in _postings:
            _postings[key] = extract_requirements(request.posting_text, trace)
        return _postings[key].requirements

    try:
        context = Context(cv_lines, cv, profile, requirements, request.posting_text, trace)
        context.tailor = remembered(context.tailor)
        checked = _postings.get(_key(request.posting_text))  # only if /match already read this posting: no model call here
        context.company = checked.company if checked else None
        if request.step == "application_questions":
            context.answer_question = application_agent(request.posting_text, trace)
            context.extra_ids = frozenset(answer.id for answer in saved_answers())
        with one_at_a_time(trace):
            proposals = map_form_fields(request.step, request.fields, context)
    except Exception as error:
        raise _fail(trace, error)
    counts = {state: sum(p.state == state for p in proposals) for state in ("fill", "ask_user", "gap", "blocked")}
    trace.log("response", " · ".join(f"{n} {state}" for state, n in counts.items()), **counts)
    trace.save()
    return FillResponse(proposals=proposals, evidence=evidence_texts([p.evidence_ids for p in proposals]))


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()

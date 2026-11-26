"""Shared pieces for the tests: Giulia's fictional CV and profile, the sample Workday steps, and stand-ins for the model."""
import json
from pathlib import Path

import pytest

from honestapply import config
from honestapply.contract import FillRequest
from honestapply.cv import load_cv
from honestapply.cv_entries import load_profile, parse_cv_entries
from honestapply.form_fields import Context
from honestapply.tailor import as_written
from honestapply.trace import Trace

FIXTURES = Path(__file__).parent / "fixtures"
CV = config.ROOT / "data/cvs/cv_01_giulia_rossi.md"
PROFILE = config.ROOT / "data/cvs/cv_01_giulia_rossi.profile.yaml"


def load_step(name: str) -> FillRequest:
    return FillRequest(**json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8")))


@pytest.fixture(autouse=True)
def traces_in_tmp(tmp_path, monkeypatch):
    """Tests never write into the real traces/ folder."""
    monkeypatch.setattr(config, "TRACE_DIR", tmp_path / "traces")


@pytest.fixture
def cv_lines():
    return load_cv(CV)


@pytest.fixture
def calls():
    """Every time a test's stand-in model is called, it is written here."""
    return []


@pytest.fixture
def context(cv_lines, calls):
    """A Context with NO real model: the Role Description is the CV bullets, and the option picker finds nothing."""
    def tailor(job, requirements, posting_text, trace):
        calls.append(("tailor", job.line.id))
        return as_written(job, "stand-in for the model")

    def pick(label, cv_fact, options, trace):
        calls.append(("pick", label))
        return None

    def closest(text, options, k):
        calls.append(("closest", text))
        return []   # the stand-in search finds nothing; a test that needs a shortlist sets context.closest itself

    def pick_closest(label, cv_fact, options, trace):
        calls.append(("pick_closest", label))
        return None

    return Context(cv_lines, parse_cv_entries(cv_lines), load_profile(PROFILE), lambda: [], "", Trace("test"),
                   tailor=tailor, pick=pick, closest=closest, pick_closest=pick_closest)

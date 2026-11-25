"""The extension ↔ backend contract as Pydantic models, one to one with docs/04_extension_backend_contract.md.

FastAPI validates every request against these models and every response before it leaves the laptop,
so a wrong shape is an error here and never reaches the form.
"""
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .schemas import Status

# ---------------------------------------------------------------- call 1: POST /match


class MatchRequest(BaseModel):
    posting_text: str = Field(min_length=1)
    posting_url: str = ""


class RequirementResult(BaseModel):
    text: str
    kind: Literal["must_have", "nice_to_have"]
    status: Status
    evidence_ids: list[str]
    reason: str


class MatchResponse(BaseModel):
    title: str
    company: str | None
    requirements: list[RequirementResult]
    must_have_coverage: float     # 0..1, computed by code
    nice_to_have_coverage: float  # 0..1, computed by code
    gaps: list[str]               # must-haves that are missing
    suspicious_instructions: list[str]
    evidence: dict[str, str] = {}  # the text of every CV line cited above, e.g. {"EXP2": "Built weekly ..."}


# ---------------------------------------------------------------- call 2: POST /fill

Step = Literal["my_information", "my_experience", "application_questions"]
FieldType = Literal["text", "textarea", "dropdown", "date", "checkbox", "radio"]
State = Literal["fill", "ask_user", "gap", "blocked"]


class FormField(BaseModel):
    field_id: str            # Workday's data-automation-id; repeated sections: "workExperience-1--jobTitle"
    label: str
    type: FieldType
    options: list[str] = []  # only for dropdown and radio
    required: bool = False
    current_value: str = ""  # what is in the form now (e.g. what Workday's autofill wrote)


class FillRequest(BaseModel):
    step: Step
    posting_text: str = ""
    fields: list[FormField]


class Proposal(BaseModel):
    field_id: str
    value: str = ""
    evidence_ids: list[str] = []
    state: State
    needs_review: bool = False  # a fill the user must check (e.g. a "No" inferred from the CV): shown unticked
    note: str = ""

    @model_validator(mode="after")
    def _only_fill_carries_a_value(self) -> "Proposal":
        """The type itself keeps the promise: ask_user, gap and blocked can never carry a value."""
        if self.state != "fill":
            self.value, self.evidence_ids, self.needs_review = "", [], False
        return self


class FillResponse(BaseModel):
    proposals: list[Proposal]
    evidence: dict[str, str] = {}  # the text of every CV line or profile fact cited by the proposals


# ---------------------------------------------------------------- GET /entries

class EntriesResponse(BaseModel):
    """How many entries of each kind the CV has. On a real Workday form the sections of My Experience start empty,
    with an "Add" button each: this is how many entries each section needs before /fill can propose their values."""
    work_experience: int
    education: int
    languages: int
    evidence: dict[str, str] = {}  # the CV lines that were counted

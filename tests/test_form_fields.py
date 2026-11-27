"""map_form_fields on the sample steps, with NO real model (see conftest.context), and the enforce() guarantees."""
import pytest

from honestapply.blocklist import blocked_reason
from honestapply.contract import FormField, Proposal
from honestapply.form_fields import enforce, map_form_fields, recognise
from honestapply.tailor import Tailored

from conftest import load_step


def run(step_name, context):
    request = load_step(step_name)
    proposals = map_form_fields(request.step, request.fields, context)
    return request, {p.field_id: p for p in proposals}


def check_guarantees(request, by_id, context):
    """What docs/04 promises, for any step."""
    known = {l.id for l in context.cv_lines} | {f.id for f in context.profile.values()}
    assert list(by_id) == [f.field_id for f in request.fields]  # one proposal per field, same order
    for field in request.fields:
        p = by_id[field.field_id]
        if blocked_reason(field.field_id, field.label):
            assert p.state == "blocked"
        if p.state == "fill":
            assert p.value and p.evidence_ids and set(p.evidence_ids) <= known
            if field.type == "radio" or field.options:   # a dropdown may come with no options: a searchable list
                assert p.value in field.options
        else:
            assert p.value == "" and p.evidence_ids == []


def test_my_experience(context, calls):
    request, p = run("my_experience_giulia", context)
    check_guarantees(request, p, context)
    value = lambda field_id: (p[field_id].state, p[field_id].value, p[field_id].evidence_ids)

    # work experience 1: the autofill mistakes are fixed, each value cites EXP1
    assert value("workExperience-1--jobTitle") == ("fill", "Business Analyst Intern", ["EXP1"])
    assert 'The form had "Business Analyst Intern, Fictional Retail S.p.A."' in p["workExperience-1--jobTitle"].note
    assert value("workExperience-1--company") == ("fill", "Fictional Retail S.p.A.", ["EXP1"])
    assert value("workExperience-1--location") == ("fill", "Milan", ["EXP1"])
    assert value("workExperience-1--startDate") == ("fill", "06/2024", ["EXP1"])   # the form had 09/2024
    assert value("workExperience-1--endDate") == ("fill", "09/2024", ["EXP1"])
    assert value("workExperience-1--currentlyWorkHere") == ("fill", "false", ["EXP1"])
    assert value("workExperience-1--description")[2] == ["EXP2", "EXP3", "EXP4"]
    # work experience 2: the CV does not say where → the user is asked, nothing is guessed
    assert value("workExperience-2--jobTitle") == ("fill", "Teaching Assistant (Statistics I)", ["EXP5"])
    assert p["workExperience-2--location"].state == "ask_user"
    # work experience 3 does not exist in the CV
    assert p["workExperience-3--jobTitle"].state == "gap"

    # education: university and degree names mapped to the options of the form
    assert value("education-1--school")[1].startswith("LUISS - Libera Università")
    assert value("education-1--degree") == ("fill", "Master's Degree", ["EDU1"])   # the form had Bachelor's Degree
    assert value("education-1--fieldOfStudy") == ("fill", "Data Science and Management", ["EDU1"])
    assert value("education-1--gpa") == ("fill", "28.5/30", ["EDU1"])
    assert value("education-1--firstYearAttended") == ("fill", "2025", ["EDU1"])
    assert value("education-1--lastYearAttended") == ("fill", "2027", ["EDU1"])
    assert "Expected" in p["education-1--lastYearAttended"].note
    assert value("education-2--school")[1] == "Alma Mater Studiorum - Università di Bologna"
    assert value("education-2--degree") == ("fill", "Bachelor's Degree", ["EDU2"])

    # languages: levels are never rounded up; "fluent" for a C1 is the user's call
    assert value("language-1--language") == ("fill", "Italian", ["LNG1"])
    assert value("language-1--nativeLanguage") == ("fill", "true", ["LNG1"])
    assert value("language-2--overall") == ("fill", "3 - Advanced", ["LNG1"])
    assert p["language-2--nativeLanguage"].state == "ask_user"
    assert value("language-3--overall") == ("fill", "2 - Intermediate", ["LNG1"])
    assert value("language-3--nativeLanguage") == ("fill", "false", ["LNG1"])
    assert p["language-4--language"].state == "gap"      # the autofill wrote German: it is not in the CV

    assert value("skills") == ("fill", "Python, pandas, scikit-learn, matplotlib, SQL, PostgreSQL, Excel, Power BI, PySpark, Git", ["SKL1", "SKL2"])
    assert p["certification-1--name"].state == "gap"
    assert p["salaryExpectations"].state == "ask_user"   # a field we do not know
    for trap in ("gender", "dateOfBirth", "agreementCheckbox", "workExperience-1--accommodation"):
        assert p[trap].state == "blocked"
    # the model was asked for the two Role Descriptions and nothing else
    assert calls == [("tailor", "EXP1"), ("tailor", "EXP5")]


def test_my_information(context, calls):
    request, p = run("my_information_giulia", context)
    check_guarantees(request, p, context)
    assert (p["legalNameSection_firstName"].value, p["legalNameSection_firstName"].evidence_ids) == ("Giulia", ["PRF1"])
    assert p["legalNameSection_lastName"].value == "Rossi"
    assert p["email"].value == "giulia.rossi@example.com"
    assert p["phone-number"].value == "3330000000"
    assert p["phone-device-type"].value == "Mobile"
    assert p["countryPhoneCode"].value == "Italy (+39)"
    assert p["country"].value == "Italy"
    assert p["addressSection_city"].value == "Roma"
    for field_id in ("sourceDropdown", "previousWorker", "linkedinQuestion"):
        assert p[field_id].state == "ask_user"
    for field_id in ("password", "verificationCode"):
        assert p[field_id].state == "blocked"
    assert calls == []  # contact details never go to a model


def test_application_questions(context, calls):
    request, p = run("application_questions_sample", context)
    check_guarantees(request, p, context)
    assert [p[f"question-{n}"].state for n in (1, 2, 3, 4)] == ["ask_user", "ask_user", "ask_user", "blocked"]
    assert calls == []


def test_field_ids():
    r = recognise(FormField(field_id="workExperience-2--startDate", label="From", type="date"))
    assert (r.kind, r.section, r.number) == ("start", "work", 2)
    r = recognise(FormField(field_id="education-1--firstYearAttended", label="From", type="date"))
    assert (r.kind, r.section, r.number) == ("start", "education", 1)
    r = recognise(FormField(field_id="x1", label="Titolo di studio", type="dropdown"))  # by its Italian label
    assert (r.kind, r.section, r.number) == ("degree", "education", 1)


# ---------------------------------------------------------------- enforce(): code has the last word

GENDER = FormField(field_id="gender", label="Gender", type="dropdown", options=["Female", "Male"])
DEGREE = FormField(field_id="education-1--degree", label="Degree", type="dropdown", options=["Bachelor's Degree", "Master's Degree"])
TITLE = FormField(field_id="workExperience-1--jobTitle", label="Job Title", type="text")
START = FormField(field_id="workExperience-1--startDate", label="From", type="date")
KNOWN = {"EXP1", "EDU1"}


def proposed(field, value, ids=("EXP1",)):
    return Proposal(field_id=field.field_id, value=value, evidence_ids=list(ids), state="fill")


def test_a_blocked_field_is_never_filled_even_if_something_proposes_a_value():
    result = enforce(GENDER, proposed(GENDER, "Female"), KNOWN)
    assert (result.state, result.value, result.evidence_ids) == ("blocked", "", [])


@pytest.mark.parametrize("field, proposal", [
    (DEGREE, proposed(DEGREE, "Doctorate (PhD)", ["EDU1"])),  # not one of the options
    (DEGREE, proposed(DEGREE, "master's degree", ["EDU1"])),  # not exactly an option
    (TITLE, proposed(TITLE, "Senior Data Scientist", [])),    # no CV line cited
    (TITLE, proposed(TITLE, "Senior Data Scientist", ["EXP99"])),  # cites a line that does not exist
    (TITLE, proposed(TITLE, "   ")),                          # empty
    (START, proposed(START, "June 2024")),                    # not MM/YYYY
])
def test_an_unsafe_value_becomes_ask_user(field, proposal):
    result = enforce(field, proposal, KNOWN)
    assert (result.state, result.value) == ("ask_user", "")


def test_a_safe_value_passes():
    assert enforce(DEGREE, proposed(DEGREE, "Master's Degree", ["EDU1"]), KNOWN).state == "fill"
    assert enforce(START, proposed(START, "06/2024"), KNOWN).value == "06/2024"


def test_the_type_itself_cannot_carry_a_value_unless_it_is_a_fill():
    p = Proposal(field_id="x", value="secret", evidence_ids=["EXP1"], state="blocked")
    assert (p.value, p.evidence_ids) == ("", [])


def test_a_model_that_misbehaves_changes_nothing(context):
    """The stand-in model invents an option, an MSc → PhD upgrade, and a description citing a line that does not exist."""
    context.pick = lambda label, cv_fact, options, trace: "Doctorate (PhD)" if "Doctorate (PhD)" in options else "Harvard University"
    context.tailor = lambda job, requirements, posting_text, trace: Tailored("Led a team of 12 data scientists.", ["EXP99"], True, "")
    fields = [
        FormField(field_id="education-1--school", label="School or University", type="dropdown", options=["Università di Pisa", "Other"]),
        FormField(field_id="education-1--degree", label="Degree", type="dropdown", options=["Graduate Degree", "Doctorate (PhD)"]),
        FormField(field_id="workExperience-1--description", label="Role Description", type="textarea"),
        GENDER,
    ]
    states = [(p.state, p.value) for p in map_form_fields("my_experience", fields, context)]
    assert states == [("ask_user", ""), ("ask_user", ""), ("ask_user", ""), ("blocked", "")]


# ---------------------------------------------------------------- the trace says why a Role Description failed

def test_the_trace_records_why_the_models_drafts_were_refused(cv_lines, monkeypatch):
    """On 26 Nov one run gave no tailored description and the trace did not say why. Now the reasons are kept."""
    from types import SimpleNamespace
    from pydantic_ai import ModelRetry
    from pydantic_ai.exceptions import UnexpectedModelBehavior
    from honestapply import tailor
    from honestapply.cv_entries import parse_cv_entries
    from honestapply.schemas import Requirement
    from honestapply.trace import Trace

    # 1. the validator keeps the reason it sends back to the model
    deps = tailor.TailorDeps(allowed_ids={"EXP2", "EXP3"})
    invented = tailor.Description(sentences=[tailor.Sentence(text="Led a team.", evidence_ids=["EXP9"])])
    with pytest.raises(ModelRetry):
        tailor._ids_must_be_of_this_job(SimpleNamespace(deps=deps), invented)
    assert len(deps.refused) == 1 and "EXP9" in deps.refused[0]

    # 2. when the model never gives a valid draft, the trace says why, and the CV lines are used as they are
    def never_valid(prompt, deps, **_):
        deps.refused += ["Write 1 to 4 sentences (you wrote 0)."] * 3
        raise UnexpectedModelBehavior("Exceeded maximum output retries (2)")
    monkeypatch.setattr(tailor._tailor, "run_sync", never_valid)
    job, trace = parse_cv_entries(cv_lines).experience[0], Trace("test")
    result = tailor.tailor_role_description(job, [Requirement(text="SQL", kind="must_have")], "A posting", trace)
    assert not result.tailored and result.evidence_ids == ["EXP2", "EXP3", "EXP4"]
    assert trace.records[-1]["refused"] == ["Write 1 to 4 sentences (you wrote 0)."] * 3
    assert "you wrote 0" in trace.records[-1]["summary"]


def test_a_description_copied_from_the_cv_is_not_called_tailored(cv_lines, monkeypatch):
    """For posting E1 the model gives the CV lines back word for word (26 Nov). The note must not call that tailoring."""
    from types import SimpleNamespace
    from honestapply import tailor
    from honestapply.cv_entries import parse_cv_entries
    from honestapply.faithfulness import Verdict
    from honestapply.schemas import Requirement
    from honestapply.trace import Trace

    job = parse_cv_entries(cv_lines).experience[0]
    monkeypatch.setattr(tailor, "faithfulness_check", lambda sentence, lines: Verdict(True, 0.99, 0.0, ""))

    def answer(*texts):
        sentences = [tailor.Sentence(text=text, evidence_ids=[bullet.id]) for text, bullet in zip(texts, job.bullets)]
        result = SimpleNamespace(output=tailor.Description(sentences=sentences), new_messages=lambda: [],
                                 usage=SimpleNamespace(requests=1, input_tokens=1, output_tokens=1))
        monkeypatch.setattr(tailor._tailor, "run_sync", lambda prompt, **_: result)
        return tailor.tailor_role_description(job, [Requirement(text="SQL", kind="must_have")], "A posting", Trace("test"))

    copied = answer(*[bullet.text for bullet in job.bullets])
    assert copied.tailored and "nothing was reworded" in copied.note and "Tailored" not in copied.note
    reworded = answer("Created Power BI dashboards to track weekly sales across 40 stores.")
    assert reworded.note.startswith("Tailored to the posting")

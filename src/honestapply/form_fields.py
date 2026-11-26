"""map_form_fields: a proposal for every field of one Workday step.

For each field, in this order:
  1. blocklist   blocked fields stop here: no rule and no model ever sees them
  2. rules       recognise the field (job title, start date, degree, ...) and read its value from the CV entries
                 or from the profile; dates, degree names, universities and language levels are fixed by normalize.py
  3. LLM         only where rules are not enough: the Role Description (tailor.py), choosing an option of a
                 menu when the rules cannot decide (pick_option), and the Application Questions (the agent, agent.py)
  4. enforce()   the last word is code: whatever happened above, a blocked field stays empty, a menu value is one of
                 the options, and a filled value cites lines that exist. Anything else becomes ask_user.

States (docs/04): fill · ask_user (the user knows it, the CV doesn't say it) · gap (the form asks for something the
CV doesn't show; never invented) · blocked.
"""
import re
from dataclasses import dataclass
from typing import Callable

import numpy as np
from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, NativeOutput, RunContext

from .blocklist import blocked_reason, words
from .contract import FormField, Proposal, Step
from .cv import CVLine
from .cv_entries import CVEntries, Education, Experience, ProfileFact, split_commas
from .llm import chat_model, settings_for
from .normalize import (choose_country_option, choose_degree_option, choose_level_option, choose_option,
                        choose_phone_code_option, choose_school_option, choose_subject_option, degree_level,
                        degree_name, level_rank, mentions_company, month_year, names, near_option, same_country,
                        same_phone_code, simplify, subjects)
from .schemas import Requirement
from .search import embed
from .tailor import Tailored, tailor_role_description
from .trace import Trace

# ---------------------------------------------------------------- recognising a field

# A repeated section numbers its fields: "workExperience-1--jobTitle" = section, number (from 1, page order), key.
FIELD_ID = re.compile(r"^(?P<section>[A-Za-z]+)-(?P<number>\d+)--(?P<key>.+)$")
PANEL_TITLE = re.compile(r"^[^:]{1,40}\d+:\s*")  # the start of a label in a repeated panel: "Work Experience 1: "

# (kind, pattern). Tried on the last part of the id first ("phoneNumber--phoneType" → "phone type"), then on the
# label; the first match wins, so specific kinds come first. Patterns are narrow on purpose: a field we do not
# recognise is asked to the user, while a field recognised wrongly gets a wrong value.
FIELD_KINDS = [
    # My Information: from the profile
    ("preferred_name", r"\bpreferred\b|nome preferito"),  # "I have a preferred name" is not the first name
    ("first_name", r"\bfirst name\b|\bgiven name\b|\bnome\b"),
    ("last_name", r"\blast name\b|\bfamily name\b|\bsurname\b|\bcognome\b"),
    ("email", r"\be-? ?mail\b"),
    ("phone_device_type", r"device type|phone type|tipo di (telefono|dispositivo)"),
    ("phone_country_code", r"phone code|prefisso"),
    ("phone_extension", r"\bextension\b|\binterno\b"),
    ("phone", r"phone number|^phone$|\btelefono\b|cellulare|^mobile( number)?$"),
    ("street_number", r"street number|house number|n\.? ?civico|numero civico"),  # some forms ask for it apart
    ("address_line1", r"address line ?1|\bstreet\b|\bindirizzo\b|^via$"),
    ("city", r"\bcity\b|\bcittà\b|\bcomune\b"),
    ("postal_code", r"postal code|\bzip\b|\bcap\b"),
    ("region", r"country region|\bstate\b|\bprovince\b|\bprovincia\b|\bregione\b"),
    ("country", r"\bcountry\b|\bpaese\b|\bnazione\b"),
    ("linkedin", r"linkedin"),
    ("source", r"how did you hear|\bsource\b|come (ci )?hai conosciut"),
    ("previous_worker", r"previous(ly)? work|former (employee|worker)|già lavorato"),
    # My Experience: from the CV entries
    ("job_title", r"job title|\bruolo\b|\bposizione\b"),
    ("company", r"\bcompany\b|\bemployer\b|\bazienda\b|società|datore"),
    ("location", r"\blocation\b|\bsede\b|\bluogo\b"),
    ("currently_work_here", r"currently work|attualmente"),
    ("role_description", r"\bdescription\b|descrizione"),
    ("field_of_study", r"field of study|\bmajor\b|area of study|corso di (studi|laurea)|ambito di studi"),
    ("school", r"\bschool\b|university|università|\bistituto\b|\bateneo\b"),
    ("degree", r"\bdegree\b|titolo di studio|\blaurea\b"),
    ("grade", r"overall result|\bgpa\b|\bgrade\b|\bvoto\b"),
    ("start", r"start date|first year|^from\b|data (di )?inizio|^dal?$"),
    ("end", r"end date|last year|^to\b|data (di )?fine|^al?$|graduation"),
    ("language_fluent", r"\bnative\b|fluent in this language|madrelingua"),
    ("language_level", r"proficiency|comprehension|\boverall\b|\breading\b|\bspeaking\b|\bwriting\b|\blevel\b|livello"),
    ("language", r"\blanguage\b|\blingua\b"),
    ("skills", r"\bskills?\b|competenze"),
    ("certification", r"certif"),
    ("resume", r"\bresume\b|\bcv\b|curriculum|upload"),
]
SECTION_OF_KIND = {"job_title": "work", "company": "work", "location": "work", "currently_work_here": "work",
                   "role_description": "work", "school": "education", "degree": "education",
                   "field_of_study": "education", "grade": "education", "language": "language",
                   "language_level": "language", "language_fluent": "language", "skills": "skills",
                   "certification": "certification"}
SECTION_NAMES = {"work": "work", "job": "work", "exper": "work", "educ": "education", "lang": "language",
                 "skill": "skills", "cert": "certification"}
PROFILE_KINDS = ("first_name", "last_name", "email", "phone_device_type", "phone_country_code", "phone",
                 "address_line1", "street_number", "city", "postal_code", "region", "country", "linkedin")


@dataclass
class Recognised:
    kind: str | None     # e.g. "job_title"; None if we don't know this field
    section: str | None  # "work", "education", "language", "skills", "certification"
    number: int          # which entry of the section, from 1


def recognise(field: FormField) -> Recognised:
    m = FIELD_ID.match(field.field_id)
    number = int(m["number"]) if m else 1
    section = next((name for start, name in SECTION_NAMES.items() if m and m["section"].lower().startswith(start)), None)
    # Only the last part of the id names the field. The parts before it name its section, and a section name
    # says nothing about the field: every field of "phoneNumber--…" has "phone" in its id.
    key = field.field_id.split("--")[-1]
    label = PANEL_TITLE.sub("", field.label.strip()).lower()
    kind = None
    for text in (words(key), label):
        kind = next((k for k, pattern in FIELD_KINDS if re.search(pattern, text)), None)
        if kind:
            break
    return Recognised(kind, section or SECTION_OF_KIND.get(kind), number)


# ---------------------------------------------------------------- LLM, only when needed: choose an option of a menu

PICK_INSTRUCTIONS = """You match one fact from a CV to the options of a form menu.
Answer with the number of the option that says the same thing as the CV fact.
Answer 0 if no option says the same thing. Never pick an option that says more than the CV fact."""


class OptionChoice(BaseModel):
    number: int = Field(description="The number of the option that says the same as the CV fact; 0 if none does")


_picker = Agent(chat_model(), output_type=NativeOutput(OptionChoice), instructions=PICK_INSTRUCTIONS,
                model_settings=settings_for("pick_option"), deps_type=int, retries=2)


@_picker.output_validator
def _number_must_be_an_option(ctx: RunContext[int], choice: OptionChoice) -> OptionChoice:
    if not 0 <= choice.number <= ctx.deps:
        raise ModelRetry(f"Answer a number from 0 to {ctx.deps}.")
    return choice


MAX_PICK_OPTIONS = 12  # the model only sees short menus (same limit as the agent); a longer one goes to the user


def pick_option(label: str, cv_fact: str, options: list[str], trace: Trace) -> str | None:
    """Ask the model which option matches the CV fact. It can only answer with a position in the list."""
    numbered = "\n".join(f"{i}. {o}" for i, o in enumerate(options, 1))
    result = _picker.run_sync(f"Form field: {label}\nCV fact: {cv_fact}\n\nOptions:\n{numbered}", deps=len(options))
    chosen = options[result.output.number - 1] if result.output.number else None
    trace.log("pick_option", f'"{label}" for "{cv_fact}" → {chosen!r}', label=label, cv_fact=cv_fact, options=options,
              chosen=chosen, llm_requests=result.usage.requests, input_tokens=result.usage.input_tokens,
              output_tokens=result.usage.output_tokens)
    return chosen


# ---------------------------------------------------------------- a long menu without the CV's wording

# A real list of fields of study has 323 entries and no "Data Science". Showing 323 options to the model is not an
# option, and the rules found nothing. So, as in /match: first SEARCH (the 12 entries closest in meaning, by
# embeddings), then the model picks among those 12, or none. Whatever it picks is an approximation: always to review.

_option_vectors: dict[tuple[str, ...], np.ndarray] = {}   # the vectors of a menu's options, computed once per menu


def closest_options(text: str, options: list[str], k: int = MAX_PICK_OPTIONS) -> list[str]:
    """The k options closest in meaning to the text (bge-m3 embeddings, cosine similarity), closest first."""
    key = tuple(options)
    if key not in _option_vectors:
        _option_vectors[key] = embed(list(options))
    similarities = _option_vectors[key] @ embed([text])[0]
    return [options[i] for i in np.argsort(-similarities)[:k]]


CLOSEST_INSTRUCTIONS = """A form menu has no option that says exactly one fact of a candidate's CV.
You get the fact and the few options closest to it. Answer with the number of the option a careful candidate would
choose for that fact: the closest in meaning. If the fact names several subjects, prefer the first one named.
Answer 0 if no option is about the same thing at all. Never pick an option that claims more than the CV fact."""

_closest_picker = Agent(chat_model(), output_type=NativeOutput(OptionChoice), instructions=CLOSEST_INSTRUCTIONS,
                        model_settings=settings_for("pick_option"), deps_type=int, retries=2)
_closest_picker.output_validator(_number_must_be_an_option)
_closest_picks: dict[tuple[str, tuple[str, ...]], str | None] = {}  # one answer per fact and shortlist, while the server runs


def pick_closest_option(label: str, cv_fact: str, options: list[str], trace: Trace) -> str | None:
    """Ask the model which of a few close options to propose for the CV fact. The answer is kept: asking again
    for the same fact and the same options returns it at once, and does not change it."""
    key = (cv_fact, tuple(options))
    if key not in _closest_picks:
        numbered = "\n".join(f"{i}. {o}" for i, o in enumerate(options, 1))
        result = _closest_picker.run_sync(f"Form field: {label}\nCV fact: {cv_fact}\n\nClosest options:\n{numbered}",
                                          deps=len(options))
        _closest_picks[key] = options[result.output.number - 1] if result.output.number else None
        trace.log("pick_closest", f'"{label}" for "{cv_fact}" → {_closest_picks[key]!r}', label=label, cv_fact=cv_fact,
                  options=options, chosen=_closest_picks[key], llm_requests=result.usage.requests,
                  input_tokens=result.usage.input_tokens, output_tokens=result.usage.output_tokens)
    return _closest_picks[key]


# ---------------------------------------------------------------- the rules: one proposal per field

@dataclass
class Context:
    """Everything the rules read from. Built once per request."""
    cv_lines: list[CVLine]                         # the CV as numbered facts (cv.load_cv)
    cv: CVEntries                                  # the same facts as jobs, degrees, languages, skills
    profile: dict[str, ProfileFact]
    requirements: Callable[[], list[Requirement]]  # called only if a Role Description is asked for
    posting_text: str
    trace: Trace
    tailor: Callable[..., Tailored] = tailor_role_description
    pick: Callable[..., str | None] = pick_option
    closest: Callable[..., list[str]] = closest_options            # a long menu: the few options closest in meaning
    pick_closest: Callable[..., str | None] = pick_closest_option  # and the model's pick among those
    answer_question: Callable[[FormField], Proposal] | None = None  # the agent (agent.py); None: the user answers
    extra_ids: frozenset[str] = frozenset()                         # other ids a proposal may cite: ANS1, ANS2, ...
    kinds_in_step: frozenset[str] = frozenset()                     # the kinds of field this step has (set by map_form_fields)
    company: str | None = None                                      # the company of the posting, if /match read it


def fill(field: FormField, value: str, ids: list[str], note: str = "", needs_review: bool = False) -> Proposal:
    return Proposal(field_id=field.field_id, value=value, evidence_ids=ids, state="fill", note=note,
                    needs_review=needs_review)


def ask_user(field: FormField, note: str) -> Proposal:
    return Proposal(field_id=field.field_id, state="ask_user", note=note)


def gap(field: FormField, note: str) -> Proposal:
    return Proposal(field_id=field.field_id, state="gap", note=note)


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()).lower() == " ".join(b.split()).lower()


# Profile facts a form may word in its own language: how to tell two wordings are the same fact, and how to find
# the fact among the options of a menu. Every other fact must match as written.
SAME_FACT = {"country": (same_country, choose_country_option),
             "phone_country_code": (same_phone_code, choose_phone_code_option)}


def searchable_list(field: FormField) -> bool:
    """A dropdown that arrives with no options (Skills, Field of Study): the extension cannot read its entries.
    docs/04: we propose the clean wording, and the extension picks only an entry with exactly that name."""
    return field.type == "dropdown" and not field.options


def _from_menu(field: FormField, cv_fact: str, ids: list[str], ctx: Context, chooser=choose_option,
               accept: Callable[[str], bool] = lambda option: True, note: str = "", clean: str | None = None,
               main: str | None = None, near=near_option) -> Proposal:
    """A value for a field that may be a menu. Free text: the CV fact as written. Searchable list: `clean`, the CV
    fact in plain words ("Master of Science" for "MSc …"). Menu with options, in this order:
      1. `chooser`: the option that IS the CV fact (the same name, or an equivalence written as a rule) → ticked.
      2. `near`: an option close by name (one contains the other) → proposed to review.
      3. the model: among the options of a short menu, or among the 12 closest of a long one → proposed to review.
    Only step 1 is sure. Anything that is not the CV's own wording comes back unticked (`needs_review`)."""
    if field.type not in ("dropdown", "radio"):
        return fill(field, cv_fact, ids, note)
    if searchable_list(field):
        return fill(field, clean or cv_fact, ids, note)
    option, by_model = chooser(cv_fact, field.options), False
    if option is None:
        close = near(cv_fact, field.options)
        if close is not None and accept(close):
            return fill(field, close, ids, needs_review=True, note=(
                f'{note} This menu has no option with exactly your CV\'s wording ("{cv_fact}"); "{close}" is the '
                "closest by name. Please check.").strip())
    if option is None and len(field.options) > MAX_PICK_OPTIONS:
        # a long menu without the CV's wording: search the closest entries, the model picks one of them, the user checks
        # `main`: the part of the fact that matters most (the first subject of a degree). We search for that.
        near = ctx.closest(main or cv_fact, field.options, MAX_PICK_OPTIONS)
        ctx.trace.log("closest_options", f'"{main or cv_fact}" among {len(field.options)} options → {near[:5]}',
                      searched=main or cv_fact, options=len(field.options), closest=near)
        asked = f"{cv_fact} (main subject: {main})" if main and main != cv_fact else cv_fact
        picked = ctx.pick_closest(field.label, asked, near, ctx.trace) if near else None
        if picked in near and accept(picked):
            # The note names only the pick. The other entries of the shortlist are not named: the search is rough
            # (for "Data Science" it returns "Library Science" and "Food Science"), and they would look like advice.
            return fill(field, picked, ids, needs_review=True, note=(
                f'This list has no entry for "{cv_fact}". "{picked}" is the closest one the model found among its '
                f"{len(field.options)} entries. It is a suggestion: please check, or choose another one."))
        return ask_user(field, f'Your CV says "{cv_fact}", but none of the {len(field.options)} options clearly '
                               "matches it. " + (f"The closest are: {', '.join(near[:5])}. " if near else "")
                               + "Please choose.")
    if option is None and field.options:
        picked = ctx.pick(field.label, cv_fact, field.options, ctx.trace)
        if picked in field.options and accept(picked):
            option, by_model = picked, True
            note = (note + " Chosen by the model among the options: please check.").strip()
    if option is None:
        return ask_user(field, f'Your CV says "{cv_fact}", but no option of this menu clearly matches it. Please choose.')
    return fill(field, option, ids, note, needs_review=by_model)  # a choice of the model is shown unticked


def _profile_field(field: FormField, kind: str, ctx: Context) -> Proposal:
    fact = ctx.profile.get(kind)
    if fact is None:
        return ask_user(field, f"Your profile has no {kind.replace('_', ' ')}.")
    if kind == "address_line1" and "street_number" in ctx.kinds_in_step:
        # This form asks for the house number in its own field, so the street goes here without it.
        # We only remove a number the profile states; we never guess which part of the line is the number.
        number = ctx.profile.get("street_number")
        street = re.sub(rf"^{re.escape(number.value)}[,\s]+|[,\s]+{re.escape(number.value)}$", "", fact.value) if number else ""
        if not street or street == fact.value:
            return ask_user(field, "This form asks for the street and the house number apart. Add street_number to your "
                                   "profile (the number at the start or end of your address line).")
        return fill(field, street, [fact.id])
    # The same fact can be worded in the form's language: "Italy" is "Italia", "Italy (+39)" is "Italia (+39)".
    same, chooser = SAME_FACT.get(kind, (_same, choose_option))
    wording = lambda value: "" if _same(value, fact.value) else f'Your profile says "{fact.value}"; this form calls it "{value}".'
    current = field.current_value.strip()
    if current and same(current, fact.value) and (current in field.options or not field.options):
        return fill(field, current, [fact.id], wording(current))  # what the form holds is already this fact: keep it
    if searchable_list(field):
        return fill(field, fact.value, [fact.id])
    if field.type in ("dropdown", "radio"):  # no model here: contact details never go to an LLM
        option = chooser(fact.value, field.options)
        if option is not None:
            return fill(field, option, [fact.id], wording(option))
        close = near_option(fact.value, field.options)  # "Mobile" and "Mobile phone": proposed, to be checked
        if close is not None:
            return fill(field, close, [fact.id], needs_review=True, note=(
                f'Your profile says "{fact.value}"; the closest option by name is "{close}". Please check.'))
        return ask_user(field, f'Your profile says "{fact.value}", but it is not among the options. Please choose.')
    return fill(field, fact.value, [fact.id])


THIS_COMPANY = re.compile(r"this (company|organi[sz]ation)|our company|\bfor us\b|questa (azienda|società)|"
                          r"(la )?nostra azienda|\bper noi\b", re.IGNORECASE)


def _previous_worker(field: FormField, ctx: Context) -> Proposal:
    """"Have you already worked for <company>?", answered from the jobs in the CV. No model.
    Yes if a job of the CV is at that company. Otherwise No, which is only an inference: a CV lists the jobs you had,
    not the ones you did not have. So both answers come back with needs_review, and the panel shows them unticked."""
    yes = next((o for o in field.options if simplify(o) in ("yes", "si")), None)
    no = next((o for o in field.options if simplify(o) == "no"), None)
    jobs = [job for job in ctx.cv.experience if job.company]
    if field.type not in ("radio", "dropdown") or not yes or not no or not jobs:
        return ask_user(field, "Only you know this.")
    asked_about = f"{field.label} {ctx.company or ''}"   # the question usually names the company; the posting does too
    there = [job for job in jobs if mentions_company(asked_about, job.company)]
    if there:
        return Proposal(field_id=field.field_id, value=yes, evidence_ids=[job.line.id for job in there], state="fill",
                        needs_review=True, note="Your CV lists a job at this company, so HonestApply proposes "
                                                f'"{yes}". Check it.')
    if ctx.company is None and THIS_COMPANY.search(field.label):
        return ask_user(field, "HonestApply does not know which company this question is about. Check your fit for "
                               "the posting first, or answer it yourself.")
    return Proposal(field_id=field.field_id, value=no, evidence_ids=[job.line.id for job in jobs], state="fill",
                    needs_review=True, note="Your CV lists no job at this company, so HonestApply proposes "
                                            f'"{no}". Check it.')


def _skills_field(field: FormField, ctx: Context) -> Proposal:
    """Skills is a list that takes several entries. Two cases (docs/04):
    - no options: the skills of the CV, as a clean comma-separated list; the extension searches each name.
    - options: the entries the form's list showed for the names it did not find ("Microsoft Excel" for "Excel").
      We choose among them. An entry with exactly the skill's name is chosen by code. Otherwise the model picks one of
      the entries that contain the name, or none: "Python IDLE" is not "Python". Whatever the model picked comes back
      to review, unticked: each entry is a claim about the candidate."""
    if not ctx.cv.skills:
        return gap(field, "Your CV has no skills section.")
    qualified = [f"{s.name} ({s.qualifier.lower()})" for s in ctx.cv.skills if s.qualifier]
    levels = f"Your CV adds a level to: {', '.join(qualified)}." if qualified else ""
    if not field.options or field.type != "dropdown":
        return fill(field, ", ".join(s.name for s in ctx.cv.skills), sorted({s.line.id for s in ctx.cv.skills}), levels)

    entries = [o for o in field.options if split_commas(o) == [o]]  # an entry with a comma cannot go in a comma list
    already = split_commas(field.current_value)                    # what the form's list already holds
    chosen, ids, by_model, without, with_level = [], [], [], [], []
    for skill in ctx.cv.skills:
        if any(names(entry, skill.name) for entry in already):
            continue
        same = [e for e in entries if simplify(e).replace(" ", "") == simplify(skill.name).replace(" ", "")]
        candidates = [e for e in entries if names(e, skill.name)][:MAX_PICK_OPTIONS]
        picked = same[0] if same else ctx.pick(field.label, f"{skill.name} (a skill)", candidates, ctx.trace) if candidates else None
        if picked not in entries:
            without.append(skill.name)
            continue
        if picked not in chosen:
            chosen.append(picked); ids.append(skill.line.id)
            with_level += [f"{skill.name} ({skill.qualifier.lower()})"] if skill.qualifier else []
        if not same:
            by_model.append(f'{skill.name} → "{picked}"')
    if not chosen:
        return ask_user(field, f"None of the entries the list showed is clearly one of your skills ({', '.join(without)}). "
                               "Choose them in the form if the list has them under another name.")
    note = " ".join(part for part in (
        f"To add to what the list already holds ({', '.join(already)})." if already else "",
        f"Chosen by the model among the entries of the list, please check: {'; '.join(by_model)}." if by_model else "",
        f"No fitting entry for: {', '.join(without)}." if without else "",
        f"Your CV adds a level to: {', '.join(with_level)}." if with_level else "") if part)
    return fill(field, ", ".join(chosen), sorted(set(ids)), note, needs_review=bool(by_model))


def _date(field: FormField, month: int | None, year: int | None, with_month: bool, ids: list[str], note: str = "") -> Proposal:
    if with_month:
        value = month_year(month, year)
        if value is None:
            return ask_user(field, f"Your CV gives only the year {year}: please add the month." if year
                            else "Your CV does not give this date.")
        return fill(field, value, ids, note)
    return fill(field, str(year), ids, note) if year else ask_user(field, "Your CV does not give this year.")


def _work_field(field: FormField, kind: str, job: Experience, ctx: Context) -> Proposal:
    ids, period = [job.line.id], job.period
    if kind == "job_title":
        return fill(field, job.title, ids)
    if kind == "company":
        return fill(field, job.company, ids) if job.company else ask_user(field, "Your CV does not name the company.")
    if kind == "location":
        return fill(field, job.location, ids) if job.location else ask_user(field, "Your CV does not say where this job was.")
    if kind == "start":
        return _date(field, period.start_month, period.start_year, True, ids) if period else ask_user(field, "Your CV gives no dates for this job.")
    if kind == "end":
        if period and period.current:
            return ask_user(field, "Your CV says this job is still going on: leave the end date empty.")
        return _date(field, period.end_month, period.end_year, True, ids) if period else ask_user(field, "Your CV gives no dates for this job.")
    if kind == "currently_work_here":
        return fill(field, "true" if period.current else "false", ids) if period else ask_user(field, "Your CV gives no dates for this job.")
    if kind == "role_description":
        if not job.bullets:
            return ask_user(field, "Your CV has no description for this job.")
        text = ctx.tailor(job, ctx.requirements(), ctx.posting_text, ctx.trace)
        return fill(field, text.text, text.evidence_ids, text.note)
    return ask_user(field, "HonestApply does not know this field yet.")


def _education_field(field: FormField, kind: str, edu: Education, ctx: Context) -> Proposal:
    ids, period = [edu.line.id], edu.period
    if kind == "school":
        if not edu.school:
            return ask_user(field, "Your CV does not name the school.")
        return _from_menu(field, edu.school, ids, ctx, chooser=choose_school_option)
    if kind == "degree":
        level = degree_level(edu.degree)[0]
        # an MSc is never a PhD; a general "university degree" option is fine for a bachelor or a master
        levels = {level, "university"} if level in ("bachelor", "master") else {level}
        same_level = lambda option: level is not None and degree_level(option)[0] in levels
        proposal = _from_menu(field, edu.degree, ids, ctx, chooser=choose_degree_option, accept=same_level,
                              clean=degree_name(edu.degree))
        if proposal.state == "fill" and degree_level(proposal.value)[0] == "university":
            proposal.note = (f'{proposal.note} This menu has no option for exactly "{degree_name(edu.degree)}": '
                             f'"{proposal.value}" is its option for any university degree.').strip()
        return proposal
    if kind == "field_of_study":
        if not edu.field_of_study:
            return ask_user(field, f'HonestApply could not read the field of study in "{edu.degree}".')
        # an entry with a comma is never proposed here: the panel would split it into several entries
        usable = field.model_copy(update={"options": [o for o in field.options if split_commas(o) == [o]]})
        # Sure only if the menu has the whole name. Otherwise the first of its subjects that the menu has is proposed
        # to review ("Data Science" before "Management"); if it has none, the closest entry, also to review.
        proposal = _from_menu(usable, edu.field_of_study, ids, ctx, near=choose_subject_option,
                              main=subjects(edu.field_of_study)[0])
        one_subject = [s for s in subjects(edu.field_of_study) if simplify(s) == simplify(proposal.value)]
        if proposal.state == "fill" and one_subject and len(subjects(edu.field_of_study)) > 1:
            proposal.note = (f'Your degree is in "{edu.field_of_study}"; this list has no entry for all of it, so its '
                             "first subject found in the list is proposed. Please check.")
        return proposal
    if kind == "grade":
        return fill(field, edu.grade, ids) if edu.grade else ask_user(field, "Your CV gives no grade for this degree.")
    if kind == "start":
        return _date(field, None, period.start_year, False, ids) if period else ask_user(field, "Your CV gives no years for this degree.")
    if kind == "end":
        note = "Expected: your CV says you have not finished this degree yet." if edu.expected else ""
        return _date(field, None, period.end_year, False, ids, note) if period else ask_user(field, "Your CV gives no years for this degree.")
    return ask_user(field, "HonestApply does not know this field yet.")


def _language_field(field: FormField, kind: str, number: int, ctx: Context) -> Proposal:
    language = ctx.cv.languages[number - 1]
    ids = [language.line.id]
    if kind == "language":
        return _from_menu(field, language.name, ids, ctx)
    if language.level is None:
        return ask_user(field, f"Your CV gives no level for {language.name}.")
    if kind == "language_fluent":  # a yes/no claim: only when the CV is unambiguous
        rank = level_rank(language.level)
        if rank is None or rank == 4:
            return ask_user(field, f'Your CV says {language.name}: "{language.level}". You decide if that is "fluent".')
        return fill(field, "true" if rank >= 5 else "false", ids)
    if field.type not in ("dropdown", "radio") or searchable_list(field):
        return fill(field, language.level, ids)
    option, exact = choose_level_option(language.level, field.options)
    if option is None:
        return ask_user(field, f'Your CV says {language.name}: "{language.level}". Please choose the level.')
    return fill(field, option, ids, "" if exact else
                f'Your CV says "{language.level}"; the form has no such level, so this is the closest one that is not higher.')


def propose(field: FormField, step: Step, ctx: Context) -> Proposal:
    """Rules first. The model is called only inside _from_menu (pick), for the Role Description (tailor) and, on
    the Application Questions step, by the agent (ctx.answer_question)."""
    if step == "application_questions":
        if ctx.answer_question is None or field.type not in ("dropdown", "radio", "text", "textarea"):
            return ask_user(field, "Only you can answer this question.")
        return ctx.answer_question(field)  # enforce() below still checks the options and the ids it cites
    r = recognise(field)
    if r.kind == "certification" or r.section == "certification":
        return (ask_user(field, "Please copy this from your CV.") if ctx.cv.has_certifications
                else gap(field, "Your CV shows no certification. Leave it empty unless you have one."))
    entries = {"work": ctx.cv.experience, "education": ctx.cv.education, "language": ctx.cv.languages}.get(r.section)
    if entries is not None and r.number > len(entries):
        name = {"work": "work experience(s)", "education": "degree(s)", "language": "language(s)"}[r.section]
        return gap(field, f"Your CV has only {len(entries)} {name}. If Workday's autofill created this entry, delete it.")
    if r.kind is None:
        return ask_user(field, "HonestApply does not know this field yet.")
    if r.kind in PROFILE_KINDS:
        return _profile_field(field, r.kind, ctx)
    if r.kind == "phone_extension":
        return ask_user(field, "Leave it empty unless your phone number has an extension.")
    if r.kind == "previous_worker":
        return _previous_worker(field, ctx)
    if r.kind in ("source", "resume", "preferred_name"):
        return ask_user(field, "Only you know this." if r.kind != "resume" else "Upload your CV yourself.")
    if r.kind == "skills":
        return _skills_field(field, ctx)
    if entries is None:
        return ask_user(field, "HonestApply cannot tell which section this field belongs to.")
    if r.section == "work":
        return _work_field(field, r.kind, entries[r.number - 1], ctx)
    if r.section == "education":
        return _education_field(field, r.kind, entries[r.number - 1], ctx)
    return _language_field(field, r.kind, r.number, ctx)


# ---------------------------------------------------------------- enforce: code has the last word

DATE_FORMAT = re.compile(r"(0[1-9]|1[0-2])/\d{4}|\d{4}")  # "06/2024" or "2024"


def enforce(field: FormField, proposal: Proposal, known_ids: set[str]) -> Proposal:
    """The guarantees of docs/04, checked on every proposal whatever produced it (a rule, the model, a bug)."""
    reason = blocked_reason(field.field_id, field.label)
    if reason:
        return Proposal(field_id=field.field_id, state="blocked", note=f"Never filled by HonestApply ({reason}).")
    if proposal.state != "fill":
        return proposal
    value = proposal.value.strip()
    problem = None
    if not value:
        problem = "the proposed value was empty"
    elif field.type in ("dropdown", "radio") and not searchable_list(field) and not (
            value in field.options
            or recognise(field).kind == "skills" and all(entry in field.options for entry in split_commas(value))):
        problem = f'"{value}" is not one of the options'
    elif field.type == "checkbox" and value not in ("true", "false"):
        problem = f'"{value}" is not true or false'
    elif field.type == "date" and not DATE_FORMAT.fullmatch(value):
        problem = f'"{value}" is not a date (MM/YYYY or YYYY)'
    elif not proposal.evidence_ids or not set(proposal.evidence_ids) <= known_ids:
        problem = "the value does not cite existing lines of your CV or profile"
    if problem:
        return ask_user(field, f"HonestApply had no safe value for this field ({problem}).")
    return proposal


def map_form_fields(step: Step, fields: list[FormField], ctx: Context) -> list[Proposal]:
    known_ids = {line.id for line in ctx.cv_lines} | {fact.id for fact in ctx.profile.values()} | ctx.extra_ids
    # A safety net for the recognition rules: one profile fact fills ONE field of a step. If two fields are
    # recognised as the same fact (say, two "phone numbers"), one of them is wrong and code cannot tell which.
    kinds = [recognise(f).kind for f in fields
             if step != "application_questions" and not blocked_reason(f.field_id, f.label)]
    twice = {kind for kind in PROFILE_KINDS if kinds.count(kind) > 1}
    ctx.kinds_in_step = frozenset(kind for kind in kinds if kind)
    proposals = []
    for field in fields:
        reason = blocked_reason(field.field_id, field.label)
        if reason:  # 1. the blocklist comes first: nothing below runs for this field
            proposal = Proposal(field_id=field.field_id, state="blocked")
        elif twice and step != "application_questions" and recognise(field).kind in twice:
            proposal = ask_user(field, f"HonestApply matched your {recognise(field).kind.replace('_', ' ')} to more "
                                       "than one field of this step, so it fills none of them. Please check.")
        else:       # 2 and 3. rules, then the model only where needed
            proposal = propose(field, step, ctx)
        proposal = enforce(field, proposal, known_ids)  # 4. code has the last word
        adds_to_a_list = bool(field.options) and step != "application_questions" and recognise(field).kind == "skills"
        if proposal.state == "fill" and field.current_value.strip() and not adds_to_a_list:  # what did the form hold?
            was = (f'Already correct in the form.' if _same(field.current_value, proposal.value)
                   else f'The form had "{field.current_value.strip()}".')
            proposal.note = f"{was} {proposal.note}".strip()
        symbol = {"fill": "✓", "ask_user": "?", "gap": "✗", "blocked": "⛔"}[proposal.state]
        ctx.trace.log("map_field", f"{symbol} {proposal.state:<8} {field.field_id} "
                      + (f"= {proposal.value!r} {proposal.evidence_ids}{' · to review' if proposal.needs_review else ''}"
                         if proposal.state == "fill" else f"· {proposal.note}"),
                      field=field.model_dump(), proposal=proposal.model_dump())
        proposals.append(proposal)
    return proposals

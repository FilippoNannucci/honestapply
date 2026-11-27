"""From CV lines to the entries a Workday form asks for: jobs, degrees, languages, skills. Plus the user's profile.

Rules, not an LLM. The CV lines come from cv.load_cv and keep their ids, so every value we put in the form
can point to the line it comes from. Our Markdown CV writes an entry as "Title, Organisation, City. Dates. Notes."

The profile holds what a CV usually does not have (phone, address, postal code). The user writes it once in a
small YAML file; its facts get ids too (PRF1, PRF2, ...). It is read by rules only and never sent to a model.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .cv import CVLine
from .normalize import Period, field_of_study, parse_period, simplify


@dataclass
class Experience:
    line: CVLine              # the line of the job, e.g. EXP1
    title: str
    company: str | None
    location: str | None
    period: Period | None
    bullets: list[CVLine]     # what the candidate did there, e.g. EXP2, EXP3, EXP4


@dataclass
class Education:
    line: CVLine
    degree: str               # as written: "MSc Data Science and Management"
    field_of_study: str | None
    school: str | None
    location: str | None
    period: Period | None
    expected: bool            # "2025–2027 (expected)": not finished yet
    grade: str | None         # "28.5/30"


@dataclass
class Language:
    line: CVLine
    name: str                 # "English"
    level: str | None         # as written: "C1", "native"


@dataclass
class Skill:
    line: CVLine
    name: str                 # "Python"
    qualifier: str | None     # "Basic" when the CV line starts with "Basic:"


@dataclass
class CVEntries:
    experience: list[Experience] = field(default_factory=list)
    education: list[Education] = field(default_factory=list)
    languages: list[Language] = field(default_factory=list)
    skills: list[Skill] = field(default_factory=list)
    has_certifications: bool = False


def split_commas(text: str) -> list[str]:
    """Split on commas, but not inside brackets: 'Python (pandas, scikit-learn), SQL' → 2 items."""
    return [part.strip() for part in re.split(r",\s*(?![^()]*\))", text) if part.strip()]


def _before_and_after_dates(text: str) -> tuple[list[str], Period | None, str]:
    """'Title, Organisation, City. Jun–Sep 2024. Notes' → (['Title', 'Organisation', 'City'], period, 'Notes')."""
    period = parse_period(text)
    head, tail = (text[: period.span[0]], text[period.span[1]:]) if period else (text, "")
    head = head.strip()
    if head.endswith(".") and not re.search(r"(?:\b[A-Za-z]\.){2,}$", head):  # keep the dot of "S.p.A."
        head = head[:-1]
    return split_commas(head), period, tail


def parse_cv_entries(lines: list[CVLine]) -> CVEntries:
    entries = CVEntries()
    for line in lines:
        section = line.section.lower()
        if "certif" in section:
            entries.has_certifications = True
        if line.context is not None:
            continue  # a sub-bullet: attached to its job below
        if section == "experience":
            parts, period, _ = _before_and_after_dates(line.text)
            bullets = [other for other in lines if other.context == line.text]
            entries.experience.append(Experience(line, parts[0], parts[1] if len(parts) > 1 else None,
                                                 ", ".join(parts[2:]) or None, period, bullets))
        elif section == "education":
            parts, period, tail = _before_and_after_dates(line.text)
            grade = re.search(r"\d{1,3}(?:[.,]\d+)?\s*/\s*\d{1,3}", tail)
            expected = bool(re.match(r"\s*\(?\s*(expected|previst|in corso|ongoing)", tail, re.IGNORECASE))
            entries.education.append(Education(line, parts[0], field_of_study(parts[0]),
                                               parts[1] if len(parts) > 1 else None, ", ".join(parts[2:]) or None,
                                               period, expected, grade.group().replace(" ", "") if grade else None))
        elif section == "languages":
            for item in split_commas(line.text):
                name, _, rest = item.partition("(")
                level = split_commas(rest.rstrip(")"))[0] if rest else None
                entries.languages.append(Language(line, name.strip(), level))
        elif section == "skills":
            qualifier, colon, rest = line.text.partition(":")
            for name in _skill_names(rest if colon else line.text):
                if simplify(name) not in {simplify(s.name) for s in entries.skills}:  # no duplicates: the first one wins
                    entries.skills.append(Skill(line, name, qualifier.strip() if colon else None))
    return entries


def _skill_names(text: str) -> list[str]:
    """'Python (pandas, scikit-learn), SQL' → ['Python', 'pandas', 'scikit-learn', 'SQL']: the names in a bracket
    are skills too, right after the one they belong to."""
    found = []
    for item in split_commas(text):
        name, _, inside = item.partition("(")
        found += [name.strip()] + (split_commas(inside.strip().rstrip(")")) if inside else [])
    return [name for name in found if name]


# ---------------------------------------------------------------- the profile (contact details)

# New keys go at the end, so the ids of the others never change (PRF7 is always the address line).
PROFILE_KEYS = ("first_name", "last_name", "email", "phone_country_code", "phone", "phone_device_type",
                "address_line1", "city", "postal_code", "region", "country", "linkedin", "street_number")


@dataclass
class ProfileFact:
    id: str     # "PRF3"
    key: str    # "email"
    value: str


def load_profile(path: str | Path) -> dict[str, ProfileFact]:
    """The profile as {key: fact}. Only the keys in PROFILE_KEYS are read; an empty or missing key is left out."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    facts = {}
    for number, key in enumerate(PROFILE_KEYS, 1):
        if data.get(key) not in (None, ""):
            facts[key] = ProfileFact(f"PRF{number}", key, str(data[key]).strip())
    return facts

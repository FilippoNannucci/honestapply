"""The fixes for what Workday's autofill gets wrong: dates, degree names, university names, language levels.

Rules, not an LLM. Each function turns something written in the CV into what the form expects,
or returns None when it cannot decide. None never becomes a guess: the caller asks the user.
"""
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from babel import Locale

# ---------------------------------------------------------------- dates

# the first three letters of a month, English and Italian ("June" and "giugno" both work)
MONTHS = {"jan": 1, "gen": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "mag": 5, "jun": 6, "giu": 6, "jul": 7, "lug": 7,
          "aug": 8, "ago": 8, "sep": 9, "set": 9, "oct": 10, "ott": 10, "nov": 11, "dec": 12, "dic": 12}
_MONTH = "(?:" + "|".join(MONTHS) + r")[a-z]*\.?"
_NOW = "present|current|now|today|ongoing|oggi|presente|attuale|in corso"
_PERIOD = re.compile(
    rf"(?:\b(?P<m1>{_MONTH})\s*)?(?P<y1>\b\d{{4}})?\s*[–—-]\s*(?:(?P<m2>{_MONTH})\s*)?(?P<y2>\d{{4}}\b|{_NOW})",
    re.IGNORECASE,
)


@dataclass
class Period:
    start_month: int | None
    start_year: int | None
    end_month: int | None
    end_year: int | None
    current: bool          # "Sep 2025–Present"
    span: tuple[int, int]  # where the dates are in the text, so the caller can read what is before and after


def parse_period(text: str) -> Period | None:
    """'Jun–Sep 2024' → 06/2024 to 09/2024 · '2025–2027' → 2025 to 2027 · 'Mar 2025–Present' → current."""
    for m in _PERIOD.finditer(text):
        if not (m["m1"] or m["y1"]):
            continue  # a dash with nothing before it (e.g. "scikit-learn") is not a period
        current = not m["y2"].isdigit()
        end_year = None if current else int(m["y2"])
        start_month = MONTHS[m["m1"][:3].lower()] if m["m1"] else None
        end_month = MONTHS[m["m2"][:3].lower()] if m["m2"] else None
        start_year = int(m["y1"]) if m["y1"] else None
        if start_year is None and end_year and start_month and end_month:
            # "Jun–Sep 2024": the year is written once. "Nov–Feb 2024" started the year before.
            start_year = end_year if start_month <= end_month else end_year - 1
        if any(y is not None and not 1950 <= y <= 2100 for y in (start_year, end_year)):
            continue
        return Period(start_month, start_year, end_month, end_year, current, m.span())
    return None


def month_year(month: int | None, year: int | None) -> str | None:
    """Workday's work-experience format: '06/2024'. None if the CV does not give both."""
    return f"{month:02d}/{year}" if month and year else None


# ---------------------------------------------------------------- matching a value to the options of a menu

def simplify(text: str) -> str:
    """Lower case, no accents, no punctuation: 'Università di Bologna' → 'universita di bologna'."""
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", plain.lower()).strip()


def _contains(longer: str, shorter: str) -> bool:
    return f" {shorter} " in f" {longer} "  # whole words only


def names(text: str, name: str) -> bool:
    """Does the text contain this name as whole words? 'Microsoft Excel' names 'Excel'; 'ExcelToCI' does not."""
    return bool(simplify(name)) and _contains(simplify(text), simplify(name))


def choose_option(value: str, options: list[str]) -> str | None:
    """The option whose name IS the value: the same words, whatever the case, accents, punctuation and spaces.
    Nothing else counts as the same. Until 26 Nov a name that was "almost equal" (85% of the letters) counted too:
    on a real list of 323 fields of study that rule took "Range Science and Management" for "Data Science and
    Management", ticked, and it was written into the form. A look-alike is not the same thing."""
    target = simplify(value)
    same = [o for o in options if target and simplify(o).replace(" ", "") == target.replace(" ", "")]
    return same[0] if same else None


def near_option(value: str, options: list[str]) -> str | None:
    """The only option that contains the value as whole words, or is contained in it ("Mobile" and "Mobile phone").
    It may say more or less than the value, so the caller proposes it to be checked, never as sure."""
    target = simplify(value)
    inside = [o for o in options if target and simplify(o) and (_contains(simplify(o), target) or _contains(target, simplify(o)))]
    return inside[0] if len(inside) == 1 else None


# ---------------------------------------------------------------- countries and phone codes, in any language

# A profile says "Italy"; a form in Italian lists "Italia". The names come from Babel, which carries the Unicode
# CLDR data (the country names browsers and phones use): nothing is typed by hand here. Add a language to read more.
COUNTRY_LANGUAGES = ("en", "it", "de", "fr", "es", "pt", "nl")


@lru_cache(maxsize=1)
def _country_codes() -> dict[str, str]:
    """Every country name in those languages → its ISO code: 'italy' → 'IT', 'italia' → 'IT', 'italien' → 'IT'."""
    codes: dict[str, str] = {}
    for language in COUNTRY_LANGUAGES:
        for code, name in Locale(language).territories.items():
            if len(code) == 2 and code.isalpha():  # countries only, not "Europe" or "World"
                codes.setdefault(simplify(name), code)
    return codes


def country_code(text: str) -> str | None:
    """'Italy', 'Italia', 'Italien' → 'IT'. None if the text is not the name of a country."""
    return _country_codes().get(simplify(text))


def same_country(a: str, b: str) -> bool:
    return country_code(a) is not None and country_code(a) == country_code(b)


def choose_country_option(country: str, options: list[str]) -> str | None:
    """The option that is this country, whatever language the menu is in. Otherwise as choose_option."""
    same = [o for o in options if same_country(country, o)]
    return same[0] if len(same) == 1 else choose_option(country, options)


def dial_code(text: str) -> str | None:
    """'Italy (+39)' → '+39'. The number is the same in every language."""
    found = re.search(r"\+\s?\d{1,4}", text)
    return found.group().replace(" ", "") if found else None


def same_phone_code(a: str, b: str) -> bool:
    """'Italy (+39)' and 'Italia (+39)': the same number and, where both name a country, the same country.
    (The United States and Canada share +1, so the number alone is not always enough.)"""
    if dial_code(a) is None or dial_code(a) != dial_code(b):
        return False
    countries = [country_code(re.sub(r"\(?\+\s?\d{1,4}\)?", "", text)) for text in (a, b)]
    return None in countries or countries[0] == countries[1]


def choose_phone_code_option(phone_code: str, options: list[str]) -> str | None:
    same = [o for o in options if same_phone_code(phone_code, o)]
    return same[0] if len(same) == 1 else choose_option(phone_code, options)


# ---------------------------------------------------------------- company names

_LEGAL_FORMS = {"spa", "srl", "inc", "ltd", "llc", "plc", "gmbh", "corp", "co", "ag", "sa", "s", "p", "a", "r", "l"}


def company_core(name: str) -> str:
    """A company's name without its legal form: 'Fictional Retail S.p.A.' → 'fictional retail'."""
    tokens = simplify(name).split()
    while len(tokens) > 1 and tokens[-1] in _LEGAL_FORMS:
        tokens.pop()
    return " ".join(tokens)


def mentions_company(text: str, company: str) -> bool:
    """Does the text name this company (as whole words)? Names shorter than 3 letters never match."""
    core = company_core(company)
    return len(core) >= 3 and _contains(simplify(text), core)


# ---------------------------------------------------------------- degree names

# (level, kind, pattern), checked in this order: the specific names before the general ones
_DEGREES = [
    ("doctorate", None, r"\bph\.?\s?d\b|doctor|dottorato"),
    ("master", "business", r"\bmba\b|master of business administration"),
    ("master", "science", r"\bm\.?\s?sc\b|master of science"),
    ("master", "arts", r"\bm\.?a\b\.?|master of arts"),
    ("master", None, r"master|magistrale|specialistica|postgraduate"),
    ("bachelor", "science", r"\bb\.?\s?sc\b|bachelor of science"),
    ("bachelor", "arts", r"\bb\.?a\b\.?|bachelor of arts"),
    ("bachelor", None, r"bachelor|triennale|undergraduate"),
    # a menu's single option for any university degree ("Laurea" in a list that goes Diploma, Laurea)
    ("university", None, r"^\s*laurea\s*$|university degree|college degree|^\s*degree\s*$|titolo universitario"),
    ("high_school", None, r"high school|secondary school|diploma|maturit"),
]
_DEGREE_PREFIX = re.compile(
    r"^(?:m\.?\s?sc\.?|b\.?\s?sc\.?|mba|ph\.?\s?d\.?|m\.?a\.?|b\.?a\.?|laurea (?:magistrale|triennale)|"
    r"(?:master|bachelor)(?:'s)?(?: degree)?(?: of (?:science|arts))?)\s+(?:(?:degree )?in\s+)?",
    re.IGNORECASE,
)


def degree_level(text: str) -> tuple[str | None, str | None]:
    """'MSc Data Science' → ('master', 'science') · "Master's Degree" → ('master', None) · unknown → (None, None)."""
    for level, kind, pattern in _DEGREES:
        if re.search(pattern, text, re.IGNORECASE):
            return level, kind
    return None, None


DEGREE_NAMES = {("doctorate", None): "Doctorate", ("master", "business"): "Master of Business Administration",
                ("master", "science"): "Master of Science", ("master", "arts"): "Master of Arts",
                ("master", None): "Master's Degree", ("bachelor", "science"): "Bachelor of Science",
                ("bachelor", "arts"): "Bachelor of Arts", ("bachelor", None): "Bachelor's Degree",
                ("high_school", None): "High School Diploma"}


def degree_name(degree_text: str) -> str:
    """The degree in plain words, for a list we cannot read: 'MSc Data Science and Management' → 'Master of Science'.
    A degree we do not recognise stays as written."""
    return DEGREE_NAMES.get(degree_level(degree_text), degree_text)


def field_of_study(degree_text: str) -> str | None:
    """'MSc Data Science and Management' → 'Data Science and Management'. None if we don't recognise the degree name."""
    m = _DEGREE_PREFIX.match(degree_text)
    return degree_text[m.end():].strip() or None if m else None


def subjects(field: str) -> list[str]:
    """The subjects a field of study names, in the order written: 'Data Science and Management' → ['Data Science', 'Management']."""
    return [part.strip() for part in re.split(r"\s+(?:and|e|und|et|y)\s+|\s*[&,/]\s*", field) if part.strip()]


def choose_subject_option(field: str, options: list[str]) -> str | None:
    """The option for a field of study. The whole name if the menu has it (as choose_option). If not, the first of its
    subjects that the menu has: a degree names its main subject first, so 'Data Science and Management' takes
    "Data Science" before "Management" (Filippo's rule, 26 Nov). It says less than the CV, never more."""
    whole = choose_option(field, options)
    if whole is not None:
        return whole
    for subject in subjects(field):
        same = [o for o in options if simplify(o) == simplify(subject)]
        if same:
            return same[0]
    return None


def choose_degree_option(degree_text: str, options: list[str]) -> str | None:
    """The option of the same level as the CV's degree (an MSc is never offered as a Bachelor or a PhD).
    With several options of that level: the same kind (science, arts), else the general one, else None.
    A menu with no option of that level but ONE option for any university degree ("Laurea"): that one, for a
    bachelor or a master. It says less than the CV, never more."""
    level, kind = degree_level(degree_text)
    same_level = [o for o in options if level and degree_level(o)[0] == level]
    if not same_level and level in ("bachelor", "master"):
        any_university = [o for o in options if degree_level(o)[0] == "university"]
        return any_university[0] if len(any_university) == 1 else None
    if len(same_level) <= 1:
        return same_level[0] if same_level else None
    same_kind = [o for o in same_level if kind and degree_level(o)[1] == kind]
    general = [o for o in same_level if degree_level(o)[1] is None]
    for candidates in (same_kind, general):
        if len(candidates) == 1:
            return candidates[0]
    return None


# ---------------------------------------------------------------- university names

# The same university under its different names. Workday lists often use the long official one.
SCHOOL_ALIASES = [
    {"luiss", "luiss guido carli", "libera universita internazionale degli studi sociali"},
    {"universita di bologna", "university of bologna", "alma mater studiorum", "unibo"},
    {"bocconi", "universita bocconi", "bocconi university", "universita commerciale luigi bocconi"},
    {"sapienza", "la sapienza", "sapienza university of rome", "sapienza universita di roma"},
    {"politecnico di milano", "polytechnic university of milan", "polimi"},
    {"politecnico di torino", "polytechnic university of turin", "polito"},
    {"universita cattolica del sacro cuore", "catholic university of the sacred heart", "cattolica"},
    {"universita di roma tor vergata", "university of rome tor vergata", "tor vergata"},
    {"universita di padova", "university of padua", "university of padova", "unipd"},
    {"universita di milano", "university of milan", "la statale", "unimi"},
]


def choose_school_option(school: str, options: list[str]) -> str | None:
    """The option that is the CV's university, also under another of its names. None if it is not in the list."""
    target = simplify(school)
    for names in SCHOOL_ALIASES:
        if any(_contains(target, name) for name in names):
            found = [o for o in options if any(_contains(simplify(o), name) for name in names)]
            if len(found) == 1:
                return found[0]
    return choose_option(school, options)


# ---------------------------------------------------------------- language levels

# rank 1 (lowest) to 6. A level in the CV and an option of the form are both placed on this scale.
_LEVELS = [
    (6, r"native|mother tongue|madrelingua|bilingual"),
    (5, r"\bc2\b|fluent|proficient|full professional|fluente"),
    (4, r"\bc1\b|advanced|avanzato"),
    (3, r"\bb2\b|upper[ -]intermediate|professional working|intermedio superiore"),
    (2, r"\bb1\b|intermediate|limited working|conversational|intermedio"),
    (1, r"\ba[12]\b|beginner|basic|elementary|base|principiante"),
]


def level_rank(text: str) -> int | None:
    for rank, pattern in _LEVELS:
        if re.search(pattern, text, re.IGNORECASE):
            return rank
    return None


def choose_level_option(cv_level: str, options: list[str]) -> tuple[str | None, bool]:
    """The option for a CV level such as 'C1' or 'native'. Returns (option, exact).
    If the form has no option at the same rank we take the closest LOWER one, never a higher one."""
    rank = level_rank(cv_level)
    ranked = [(level_rank(o), o) for o in options if level_rank(o)]
    not_higher = [(r, o) for r, o in ranked if rank and r <= rank]
    if not not_higher:
        return None, False
    best_rank, best = max(not_higher, key=lambda pair: pair[0])
    return best, best_rank == rank

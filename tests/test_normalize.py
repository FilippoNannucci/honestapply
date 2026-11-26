"""The fixes for Workday's autofill mistakes: dates, degree names, universities, language levels."""
import pytest

from honestapply.normalize import (choose_degree_option, choose_level_option, choose_option, choose_school_option,
                                   degree_level, field_of_study, month_year, parse_period)


def dates(text):
    p = parse_period(text)
    return p and (month_year(p.start_month, p.start_year) or p.start_year, month_year(p.end_month, p.end_year) or p.end_year, p.current)


@pytest.mark.parametrize("text, expected", [
    ("Business Analyst Intern, Fictional Retail S.p.A., Milan. Jun–Sep 2024.", ("06/2024", "09/2024", False)),  # year written once
    ("Teaching Assistant, Università di Bologna. Feb–Jun 2024.", ("02/2024", "06/2024", False)),
    ("MSc, LUISS. 2025–2027 (expected).", (2025, 2027, False)),
    ("Intern, Acme. Nov–Feb 2024.", ("11/2023", "02/2024", False)),          # started the year before
    ("Analyst, Acme. Sep 2023 – Mar 2025.", ("09/2023", "03/2025", False)),
    ("Analyst, Acme. March 2025–Present.", ("03/2025", None, True)),
    ("Stagista, Acme. giugno–settembre 2024.", ("06/2024", "09/2024", False)),  # Italian months
    ("Analista, Acme. Gen 2024 - oggi.", ("01/2024", None, True)),
])
def test_periods(text, expected):
    assert dates(text) == expected


@pytest.mark.parametrize("text", ["Python (pandas, scikit-learn, matplotlib)", "Customer churn prediction (university course, 2025)",
                                  "50k-row telecom dataset", "No dates here"])
def test_not_a_period(text):
    assert parse_period(text) is None


DEGREES = ["High School Diploma", "Bachelor's Degree", "Master's Degree", "Master of Business Administration (MBA)", "Doctorate (PhD)"]


def test_degree_names():
    assert degree_level("MSc Data Science and Management") == ("master", "science")
    assert degree_level("Laurea Magistrale in Economia") == ("master", None)
    assert degree_level("BSc Economics and Management") == ("bachelor", "science")
    assert degree_level("Diploma di maturità scientifica")[0] == "high_school"
    assert field_of_study("MSc Data Science and Management") == "Data Science and Management"
    assert field_of_study("Bachelor of Science in Economics") == "Economics"
    assert field_of_study("Laurea Magistrale in Economia") == "Economia"
    assert field_of_study("Something unusual") is None


def test_degree_options():
    assert choose_degree_option("MSc Data Science and Management", DEGREES) == "Master's Degree"  # not the MBA
    assert choose_degree_option("BSc Economics and Management", DEGREES) == "Bachelor's Degree"
    assert choose_degree_option("MSc Data Science", ["Master of Science (MSc)", "Master of Arts (MA)", "Master's Degree"]) == "Master of Science (MSc)"
    assert choose_degree_option("Master in Finance", ["Master of Science (MSc)", "Master of Arts (MA)"]) is None  # cannot decide
    assert choose_degree_option("MSc Data Science", ["Bachelor's Degree", "Doctorate (PhD)"]) is None             # never another level


def test_a_menu_with_one_option_for_any_university_degree():
    """The menu of a real Italian form (25 Nov): no bachelor, no master, only "Laurea"."""
    real = ["Nessuno", "Scuola Primaria", "Licenza Media", "Diploma", "Laurea"]
    assert choose_degree_option("MSc Data Science and Management", real) == "Laurea"
    assert choose_degree_option("BSc Economics and Management", real) == "Laurea"
    assert choose_degree_option("Diploma di maturità scientifica", real) == "Diploma"
    assert choose_degree_option("PhD in Statistics", real) is None                    # "Laurea" would say less: the user decides
    assert choose_degree_option("MSc Data Science", real + ["Laurea Magistrale"]) == "Laurea Magistrale"   # the exact level wins


SCHOOLS = ["Alma Mater Studiorum - Università di Bologna", "LUISS - Libera Università Internazionale degli Studi Sociali Guido Carli",
           "Università Commerciale Luigi Bocconi", "Other"]


def test_university_names():
    assert choose_school_option("LUISS Guido Carli", SCHOOLS) == SCHOOLS[1]
    assert choose_school_option("Università di Bologna", SCHOOLS) == SCHOOLS[0]
    assert choose_school_option("Bocconi University", SCHOOLS) == SCHOOLS[2]
    assert choose_school_option("Università di Pisa", SCHOOLS) is None  # not in the list: we never pick "Other" or a similar name


def test_options():
    """An option is the value only if its name is the same (case, accents, punctuation and spaces aside)."""
    from honestapply.normalize import near_option
    assert choose_option("italy", ["France", "Italy"]) == "Italy"
    assert choose_option("Mobile", ["Landline", "Mobile"]) == "Mobile"
    assert choose_option("Italy (+39)", ["France (+33)", "Italy (+39)"]) == "Italy (+39)"
    assert choose_option("Forli-Cesena", ["Forlì-Cesena", "Ferrara"]) == "Forlì-Cesena"
    assert choose_option("Power BI", ["PowerBI", "Tableau"]) == "PowerBI"
    assert choose_option("Portugal", ["France", "Italy"]) is None
    # look-alikes: until 26 Nov these were taken as the same thing
    assert choose_option("Data Science and Management", ["Range Science and Management", "Statistics"]) is None
    assert choose_option("Austria", ["Australia", "Belgium"]) is None
    assert choose_option("Università di Pisa", ["Università di Pavia", "Other"]) is None
    assert choose_option("Mobile", ["Mobile phone", "Landline"]) is None
    # close by name: found, but only to be proposed for a check
    assert near_option("Mobile", ["Mobile phone", "Landline"]) == "Mobile phone"
    assert near_option("Python", ["Python IDLE", "C Python"]) is None        # two contain it: no choice
    assert near_option("Austria", ["Australia", "Belgium"]) is None


def test_field_of_study_takes_the_first_subject_the_menu_has():
    from honestapply.normalize import choose_subject_option, subjects
    assert subjects("Data Science and Management") == ["Data Science", "Management"]
    assert subjects("Economia e Management") == ["Economia", "Management"]
    assert subjects("Business Administration & Management") == ["Business Administration", "Management"]
    menu = ["Data Science", "Data Analytics", "Management", "Statistics", "Business Administration", "Economics"]
    assert choose_subject_option("Data Science and Management", menu) == "Data Science"            # not Management
    assert choose_subject_option("Business Administration and Management", menu) == "Business Administration"
    assert choose_subject_option("Economics and Management", menu) == "Economics"
    assert choose_subject_option("Philosophy and Management", menu) == "Management"                # the only one it has
    assert choose_subject_option("Data Science and Management", menu + ["Data Science and Management"]) == "Data Science and Management"
    assert choose_subject_option("Philosophy and History", menu) is None


def test_countries_and_phone_codes_in_any_language():
    from honestapply.normalize import (choose_country_option, choose_phone_code_option, country_code, dial_code,
                                       same_country, same_phone_code)
    assert country_code("Italy") == country_code("Italia") == country_code("Italien") == "IT"
    assert country_code("Stati Uniti") == country_code("United States") == "US"
    assert country_code("Rome") is None and country_code("Roma") is None          # cities are not countries
    assert same_country("Germany", "Germania") and not same_country("Italy", "Romania") and not same_country("Rome", "Roma")
    assert choose_country_option("Italy", ["Francia", "Germania", "Italia", "Romania"]) == "Italia"
    assert choose_country_option("Italy", ["India", "Indonesia", "Irlanda"]) is None
    assert dial_code("Italy (+39)") == dial_code("Italia (+39)") == dial_code("+39") == "+39"
    assert same_phone_code("Italy (+39)", "Italia (+39)") and same_phone_code("Italy (+39)", "+39")
    assert not same_phone_code("Italy (+39)", "Francia (+33)")
    assert not same_phone_code("United States (+1)", "Canada (+1)")              # the same number, another country
    assert choose_phone_code_option("Italy (+39)", ["Francia (+33)", "Germania (+49)", "Italia (+39)"]) == "Italia (+39)"
    assert choose_phone_code_option("United States (+1)", ["Canada (+1)", "Stati Uniti (+1)"]) == "Stati Uniti (+1)"


LEVELS = ["1 - Beginner", "2 - Intermediate", "3 - Advanced", "4 - Fluent"]


def test_language_levels():
    assert choose_level_option("C1", LEVELS) == ("3 - Advanced", True)
    assert choose_level_option("B1", LEVELS) == ("2 - Intermediate", True)
    assert choose_level_option("native", LEVELS) == ("4 - Fluent", False)     # no "native" in the form: the closest lower one
    assert choose_level_option("B2", LEVELS) == ("2 - Intermediate", False)   # rounded DOWN, never up to Advanced
    assert choose_level_option("C1", ["Native", "Fluent"]) == (None, False)   # only higher levels: we do not choose

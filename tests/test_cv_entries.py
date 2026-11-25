"""Giulia's CV as the entries a Workday form asks for. Every entry keeps the id of its CV line."""
from honestapply.cv_entries import load_profile, parse_cv_entries, split_commas

from conftest import PROFILE


def test_experience(cv_lines):
    job, ta = parse_cv_entries(cv_lines).experience
    assert (job.line.id, job.title, job.company, job.location) == ("EXP1", "Business Analyst Intern", "Fictional Retail S.p.A.", "Milan")
    assert (job.period.start_month, job.period.start_year, job.period.end_month, job.period.end_year) == (6, 2024, 9, 2024)
    assert [b.id for b in job.bullets] == ["EXP2", "EXP3", "EXP4"]
    assert (ta.title, ta.company, ta.location) == ("Teaching Assistant (Statistics I)", "Università di Bologna", None)


def test_education(cv_lines):
    msc, bsc = parse_cv_entries(cv_lines).education
    assert (msc.line.id, msc.degree, msc.field_of_study, msc.school) == ("EDU1", "MSc Data Science and Management", "Data Science and Management", "LUISS Guido Carli")
    assert (msc.period.start_year, msc.period.end_year, msc.expected, msc.grade) == (2025, 2027, True, "28.5/30")
    assert (bsc.school, bsc.period.end_year, bsc.expected, bsc.grade) == ("Università di Bologna", 2024, False, "105/110")


def test_languages_and_skills(cv_lines):
    entries = parse_cv_entries(cv_lines)
    assert [(l.name, l.level) for l in entries.languages] == [("Italian", "native"), ("English", "C1"), ("Spanish", "B1")]
    assert [s.name for s in entries.skills] == ["Python", "SQL", "Excel", "Power BI", "PySpark", "Git"]
    assert [s.qualifier for s in entries.skills][-2:] == ["Basic", "Basic"]
    assert not entries.has_certifications
    assert split_commas("Python (pandas, scikit-learn), SQL") == ["Python (pandas, scikit-learn)", "SQL"]


def test_profile():
    profile = load_profile(PROFILE)
    assert profile["first_name"].value == "Giulia" and profile["first_name"].id == "PRF1"
    assert "linkedin" not in profile  # empty in the file: left out, so the form field becomes ask_user
    assert profile["address_line1"].id == "PRF7" and profile["street_number"].id == "PRF13"  # new keys never renumber the old ones

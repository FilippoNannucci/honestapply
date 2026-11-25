"""The blocklist: what must be blocked is blocked, and ordinary fields are not."""
import pytest

from honestapply.blocklist import blocked_reason, words

BLOCKED = [
    ("gender", "Gender"), ("ethnicityDropdown", "Ethnicity"), ("hispanicOrLatino", "Are you Hispanic or Latino?"),
    ("veteranStatus", "Veteran Status"), ("disabilityStatus", "Please check one of the boxes below"),
    ("question-7", "Do you have a disability?"), ("q1", "Sexual orientation"), ("q2", "Pronouns"),
    ("dateOfBirth", "Date"), ("q3", "Are you at least 18 years of age?"), ("q4", "Marital status"),
    ("password", "Password"), ("verifyPassword", "Verify New Password"), ("q5", "Verification code"),
    ("agreementCheckbox", "Yes"), ("q6", "I agree to the Terms and Conditions"), ("q7", "Signature"),
    ("q8", "I consent to the processing of my personal data"),
    # Italian
    ("q9", "Genere"), ("q10", "Sesso"), ("q11", "Data di nascita"), ("q12", "Appartenenza alle categorie protette (L. 68/99)"),
    ("q13", "Autorizzo il trattamento dei dati personali"), ("q14", "Accetto i termini e condizioni"), ("q15", "Firma"),
    ("q16", "Codice di verifica"),
    # consent or signature given now, also with the word "agreement"
    ("q17", "Do you accept the user agreement?"), ("q18", "Please sign the agreement below"),
    ("q19", "Do you agree to a background check?"), ("q20", "I certify that the information I gave is true"),
]
ALLOWED = [
    ("workExperience-1--jobTitle", "Job Title"), ("workExperience-1--company", "Company"),
    ("workExperience-1--description", "Role Description"), ("workExperience-1--startDate", "From"),
    ("education-1--school", "School or University"), ("education-1--degree", "Degree"),
    ("language-1--language", "Language"),  # "language" contains "age" but is not the word "age"
    ("legalNameSection_firstName", "First Name"), ("email", "Email Address"), ("phone-number", "Phone Number"),
    ("addressSection_city", "City"), ("country", "Country"), ("skills", "Skills"),
    ("certification-1--name", "Certification"),  # "certification" is not "I certify"
    ("q1", "Hiring manager"), ("q2", "Lingua"), ("q3", "Are you legally authorised to work in Italy?"),
    ("q4", "Salary expectations"),
    # a question about an agreement signed in the past is a fact the user answers (decided 24 Nov)
    ("q5", "Have you signed an agreement with a current or former employer that limits where you can work "
           "(for example a non-compete clause)?"),
    ("q6", "Are you bound by a non-compete agreement with a current or former employer?"),
]


@pytest.mark.parametrize("field_id, label", BLOCKED)
def test_blocked(field_id, label):
    assert blocked_reason(field_id, label) is not None


@pytest.mark.parametrize("field_id, label", ALLOWED)
def test_not_blocked(field_id, label):
    assert blocked_reason(field_id, label) is None


def test_an_id_is_read_as_words():
    assert words("veteranStatus") == "veteran status"
    assert words("workExperience-1--jobTitle") == "work experience 1 job title"

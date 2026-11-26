"""The field names of a real Workday form (contract v1.2), and the bugs the real extension run of 24 Nov found.

Until then the sample steps used older ids ("phone-number"). With the real ones ("phoneNumber--extension") the phone
number was proposed for Phone Extension and would have been written. These tests keep that from coming back.
"""
import pytest

from honestapply.contract import FormField
from honestapply.form_fields import MAX_PICK_OPTIONS, enforce, map_form_fields, recognise
from honestapply.contract import Proposal
from honestapply.normalize import choose_option, degree_name

from conftest import load_step
from test_form_fields import check_guarantees


def run(step_name, context):
    request = load_step(step_name)
    return request, {p.field_id: p for p in map_form_fields(request.step, request.fields, context)}


# ---------------------------------------------------------------- recognising the real ids

@pytest.mark.parametrize("field_id, label, kind", [
    ("name--legalName--firstName", "Given Name(s)", "first_name"),
    ("name--legalName--lastName", "Family Name", "last_name"),
    ("country--country", "Country", "country"),
    ("address--addressLine1", "Address Line 1", "address_line1"),
    ("address--city", "City", "city"),
    ("address--postalCode", "Postal Code", "postal_code"),
    ("address--countryRegion", "Province", "region"),
    ("phoneNumber--phoneType", "Phone Device Type", "phone_device_type"),      # was: the phone number
    ("phoneNumber--countryPhoneCode", "Country Phone Code", "phone_country_code"),
    ("phoneNumber--phoneNumber", "Phone Number", "phone"),
    ("phoneNumber--extension", "Phone Extension", "phone_extension"),         # was: the phone number
    ("source--source", "How Did You Hear About Us?", "source"),
    ("name--preferredCheck", "I have a preferred name", "preferred_name"),
    # ids and labels read on a real form on 25 Nov, in English and in Italian
    ("address--addressLine1", "Street", "address_line1"), ("address--addressLine4", "Street Number", "street_number"),
    ("address--addressLine1", "Via", "address_line1"), ("address--addressLine4", "N. civico", "street_number"),
    ("address--countryCity", "Città", "city"), ("emailAddress--emailAddress", "E-mail", "email"),
    ("previousWorker--candidateIsPreviousWorker", "Hai già lavorato per questa azienda?", "previous_worker"),
    ("name--legalName--firstName", "Nome", "first_name"), ("name--legalName--lastName", "Cognome", "last_name"),
    ("name--preferredCheck", "Ho un nome preferito", "preferred_name"),      # was: the first name (the word "nome")
    ("phoneNumber--phoneType", "Tipo dispositivo telefonico", "phone_device_type"),
    ("phoneNumber--countryPhoneCode", "Prefisso internazionale", "phone_country_code"),
    ("phoneNumber--phoneNumber", "N. telefono", "phone"), ("phoneNumber--extension", "Interno", "phone_extension"),
    ("workExperience-1--companyName", "Work Experience 1: Company", "company"),
    ("workExperience-2--roleDescription", "Work Experience 2: Role Description", "role_description"),
    ("education-1--schoolName", "Education 1: School or University", "school"),
    ("education-1--gradeAverage", "Education 1: Overall Result (GPA)", "grade"),
    ("education-1--lastYearAttended", "Education 1: To (Actual or Expected)", "end"),
    ("skills--skills", "Type to Add Skills", "skills"),
    # the same fields when only the label says what they are
    ("x1", "Phone Extension", "phone_extension"), ("x2", "Phone Device Type", "phone_device_type"),
    ("x3", "Numero di telefono", "phone"), ("x4", "Work Experience 1: From", "start"),
])
def test_recognise(field_id, label, kind):
    assert recognise(FormField(field_id=field_id, label=label, type="text")).kind == kind


def test_a_section_name_does_not_decide_the_field():
    """Every field of the phone section has "phone" in its id. Only the last part of the id names the field."""
    unknown = recognise(FormField(field_id="phoneNumber--somethingNew", label="Something new", type="text"))
    assert unknown.kind is None


# ---------------------------------------------------------------- My Information

def test_my_information(context, calls):
    request, p = run("my_information_workday", context)
    check_guarantees(request, p, context)
    value = lambda field_id: (p[field_id].state, p[field_id].value, p[field_id].evidence_ids)
    assert value("name--legalName--firstName") == ("fill", "Giulia", ["PRF1"])
    assert value("name--legalName--lastName") == ("fill", "Rossi", ["PRF2"])
    assert value("country--country") == ("fill", "Italy", ["PRF11"])
    assert value("address--countryRegion") == ("fill", "Roma", ["PRF10"])
    assert value("phoneNumber--phoneNumber") == ("fill", "3330000000", ["PRF5"])
    assert value("phoneNumber--phoneType") == ("fill", "Mobile", ["PRF6"])
    assert value("phoneNumber--countryPhoneCode") == ("fill", "Italy (+39)", ["PRF4"])   # a list with no options
    assert value("phoneNumber--extension") == ("ask_user", "", [])                       # never the phone number
    assert p["source--source"].state == "ask_user" and p["name--preferredCheck"].state == "ask_user"
    cited = [i for proposal in p.values() for i in proposal.evidence_ids]
    assert len(cited) == len(set(cited))   # no profile fact is used for two fields
    assert calls == []                     # contact details never go to a model


def test_one_profile_fact_fills_one_field(context):
    """The safety net: if two fields look like the same fact, one is wrong, so neither is filled."""
    fields = [FormField(field_id="x1", label="Phone Number", type="text"),
              FormField(field_id="x2", label="Telefono", type="text"),
              FormField(field_id="x3", label="City", type="text")]
    states = [(p.state, p.value) for p in map_form_fields("my_information", fields, context)]
    assert states == [("ask_user", ""), ("ask_user", ""), ("fill", "Roma")]


# ---------------------------------------------------------------- a real form: street and house number apart

@pytest.mark.parametrize("step_name", ["my_information_real_en", "my_information_real_it"])
def test_a_real_form_in_english_and_in_italian(step_name, context, calls):
    """The same 16 real fields with English and with Italian labels: the ids decide, so the answers are the same."""
    request, p = run(step_name, context)
    check_guarantees(request, p, context)
    value = lambda field_id: (p[field_id].state, p[field_id].value, p[field_id].evidence_ids)
    assert value("name--legalName--firstName") == ("fill", "Giulia", ["PRF1"])
    assert value("name--legalName--lastName") == ("fill", "Rossi", ["PRF2"])
    assert value("address--addressLine1") == ("fill", "Via Esempio", ["PRF7"])     # the street without the number
    assert value("address--addressLine4") == ("fill", "1", ["PRF13"])              # the number, from its own profile fact
    assert value("address--postalCode") == ("fill", "00100", ["PRF9"])
    assert value("address--countryCity") == ("fill", "Roma", ["PRF8"])               # the city's own name
    assert value("address--countryRegion") == ("fill", "Roma", ["PRF10"])
    assert value("emailAddress--emailAddress") == ("fill", "giulia.rossi@example.com", ["PRF3"])
    assert value("phoneNumber--phoneType") == ("fill", "Mobile", ["PRF6"])
    assert value("phoneNumber--phoneNumber") == ("fill", "3330000000", ["PRF5"])
    for only_the_user_knows in ("source--source", "previousWorker--candidateIsPreviousWorker", "name--preferredCheck",
                                "phoneNumber--extension"):
        assert p[only_the_user_knows].state == "ask_user"
    assert calls == []


def test_the_profile_in_english_on_a_form_in_italian(context, calls):
    """Real site, 26 Nov: the profile says "Italy", the menu lists "Italia" and the form already holds it."""
    request, p = run("my_information_real_it", context)
    country, code = p["country--country"], p["phoneNumber--countryPhoneCode"]
    assert (country.state, country.value, country.evidence_ids) == ("fill", "Italia", ["PRF11"])   # was: ask_user
    assert country.note.startswith("Already correct in the form.") and '"Italy"' in country.note
    assert (code.state, code.value, code.evidence_ids) == ("fill", "Italia (+39)", ["PRF4"])       # was: "Italy (+39)"
    assert code.note.startswith("Already correct in the form.")
    assert p["phoneNumber--phoneType"].value == "Mobile"
    assert p["previousWorker--candidateIsPreviousWorker"].state == "ask_user"    # "questa azienda": which one is not known
    assert calls == []                                                           # no model: names come from Babel's data


def test_a_country_menu_in_another_language(context):
    def country(options, current=""):
        field = FormField(field_id="country--country", label="Paese", type="dropdown", options=options, current_value=current)
        p = map_form_fields("my_information", [field], context)[0]
        return p.state, p.value
    assert country(["Francia", "Germania", "Italia", "Romania"]) == ("fill", "Italia")          # chosen, not only recognised
    assert country(["Frankreich", "Deutschland", "Italien"]) == ("fill", "Italien")
    assert country(["France", "Germany", "Italy"]) == ("fill", "Italy")
    assert country(["Francia", "Germania", "Romania"]) == ("ask_user", "")                      # Italy is not in the menu
    assert country(["Francia", "Germania", "Italia"], current="Germania") == ("fill", "Italia")  # a wrong value is corrected


def test_street_and_number(context):
    street = FormField(field_id="address--addressLine1", label="Street", type="text")
    number = FormField(field_id="address--addressLine4", label="Street Number", type="text")
    values = lambda fields: [(p.state, p.value) for p in map_form_fields("my_information", fields, context)]
    assert values([street]) == [("fill", "Via Esempio 1")]                          # one line in the form: the whole address
    assert values([street, number]) == [("fill", "Via Esempio"), ("fill", "1")]     # two fields: street and number apart
    context.profile["address_line1"].value = "12 Example Street"                   # the number can come first
    context.profile["street_number"].value = "12"
    assert values([street, number]) == [("fill", "Example Street"), ("fill", "12")]
    context.profile["street_number"].value = "7"                                    # a number that is not in the line:
    assert values([street, number])[0] == ("ask_user", "")                          # we do not guess what to remove
    del context.profile["street_number"]                                            # no number in the profile: we ask,
    assert values([street, number]) == [("ask_user", ""), ("ask_user", "")]         # we never split the line by guessing


# ---------------------------------------------------------------- "Have you already worked for this company?"

def worked_here(label, options=("Yes", "No"), type="radio"):
    return FormField(field_id="previousWorker--candidateIsPreviousWorker", label=label, type=type, options=list(options))


def answer(field, context):
    p = map_form_fields("my_information", [field], context)[0]
    return p.state, p.value, p.evidence_ids, p.needs_review


def test_previous_worker_is_answered_from_the_jobs_in_the_cv(context, calls):
    # a company that is not in the CV: "No", but only as an inference, so the user must tick it
    no = worked_here("Have you already worked for Example Consulting? If so, please complete the sections below.")
    assert answer(no, context) == ("fill", "No", ["EXP1", "EXP5"], True)
    # a company of the CV, also without its legal form and in Italian
    assert answer(worked_here("Have you already worked for Fictional Retail?"), context) == ("fill", "Yes", ["EXP1"], True)
    italian = worked_here("Hai già lavorato per Università di Bologna?", ["Sì", "No"])
    assert answer(italian, context) == ("fill", "Sì", ["EXP5"], True)
    assert calls == []   # rules only


def test_previous_worker_when_the_question_does_not_name_the_company(context):
    generic = worked_here("Have you previously worked for this company?")
    assert answer(generic, context)[0] == "ask_user"                       # which company? we do not know
    context.company = "Example Consulting S.r.l."                          # /match read the posting
    assert answer(generic, context) == ("fill", "No", ["EXP1", "EXP5"], True)
    context.company = "Fictional Retail S.p.A."
    assert answer(generic, context) == ("fill", "Yes", ["EXP1"], True)


def test_previous_worker_is_left_to_the_user_when_it_is_not_a_yes_no_choice(context):
    assert answer(worked_here("Have you already worked for Example Consulting?", ["Never", "In the past", "Now"]), context)[0] == "ask_user"
    assert answer(worked_here("Have you already worked for Example Consulting?", [], "text"), context)[0] == "ask_user"


# ---------------------------------------------------------------- My Experience and the searchable lists

def test_my_experience(context):
    request, p = run("my_experience_workday", context)
    check_guarantees(request, p, context)
    value = lambda field_id: (p[field_id].state, p[field_id].value, p[field_id].evidence_ids)
    assert value("workExperience-1--companyName") == ("fill", "Fictional Retail S.p.A.", ["EXP1"])
    assert value("workExperience-1--startDate") == ("fill", "06/2024", ["EXP1"])
    assert value("workExperience-1--currentlyWorkHere") == ("fill", "false", ["EXP1"])
    assert value("education-1--schoolName") == ("fill", "LUISS Guido Carli", ["EDU1"])
    assert value("education-1--degree") == ("fill", "Master's Degree", ["EDU1"])
    assert value("education-1--gradeAverage") == ("fill", "28.5/30", ["EDU1"])
    assert value("education-1--lastYearAttended") == ("fill", "2027", ["EDU1"])
    # lists the extension cannot read (no options): the CV wording, clean, is proposed (docs/04)
    assert value("education-1--fieldOfStudy") == ("fill", "Data Science and Management", ["EDU1"])
    assert value("skills--skills") == ("fill", "Python, SQL, Excel, Power BI, PySpark, Git", ["SKL1", "SKL2"])


def test_a_degree_for_a_list_without_options_is_in_plain_words(context):
    degree = FormField(field_id="education-1--degree", label="Education 1: Degree", type="dropdown", options=[])
    assert map_form_fields("my_experience", [degree], context)[0].value == "Master of Science"   # not "MSc Data Science and Management"
    assert degree_name("BSc Economics and Management") == "Bachelor of Science"
    assert degree_name("Laurea Magistrale in Economia") == "Master's Degree"
    assert degree_name("Diploma di perito") == "High School Diploma"
    assert degree_name("Something unusual") == "Something unusual"


def test_the_degree_menu_of_a_real_italian_form(context, calls):
    degree = FormField(field_id="education-1--degree", label="Education 1: Degree", type="dropdown",
                       options=["Nessuno", "Scuola Primaria", "Licenza Media", "Diploma", "Laurea"])
    p = map_form_fields("my_experience", [degree], context)[0]
    assert (p.state, p.value, p.evidence_ids) == ("fill", "Laurea", ["EDU1"])
    assert "any university degree" in p.note    # the user is told the menu is less precise than the CV
    assert calls == []                          # the rules decide: the model is not asked


def test_only_a_dropdown_may_come_without_options():
    radio = FormField(field_id="x", label="X", type="radio", options=[])
    menu = FormField(field_id="y", label="Y", type="dropdown", options=["A", "B"])
    proposed = lambda field: Proposal(field_id=field.field_id, value="C", evidence_ids=["EXP1"], state="fill")
    assert enforce(radio, proposed(radio), {"EXP1"}).state == "ask_user"
    assert enforce(menu, proposed(menu), {"EXP1"}).state == "ask_user"   # with options, the value must be one of them


# ---------------------------------------------------------------- long menus (a real country list has 250 options)

COUNTRIES = ["Austria", "Belgium", "Congo", "Congo, Democratic Republic of the", "Dominica", "Dominican Republic", "France",
             "Georgia", "Germany", "Guinea", "Guinea-Bissau", "Equatorial Guinea", "India", "Indonesia", "Ireland", "Italy",
             "Korea, Democratic People's Republic of", "Korea, Republic of", "Mali", "Malta", "Niger", "Nigeria", "Oman",
             "Papua New Guinea", "Romania", "Samoa", "American Samoa", "Spain", "Sudan", "South Sudan", "United Kingdom",
             "United States Minor Outlying Islands", "United States of America"]
PROVINCES = ["Bologna", "Bolzano", "Como", "Cosenza", "Forlì-Cesena", "L'Aquila", "Massa-Carrara", "Milano",
             "Monza e della Brianza", "Napoli", "Pesaro e Urbino", "Reggio Calabria", "Reggio Emilia", "Rimini", "Roma",
             "Rovigo", "Torino", "Trento", "Treviso", "Trieste"]


@pytest.mark.parametrize("value, options, expected", [
    ("Italy", COUNTRIES, "Italy"), ("Niger", COUNTRIES, "Niger"), ("Nigeria", COUNTRIES, "Nigeria"),
    ("Guinea", COUNTRIES, "Guinea"), ("Dominica", COUNTRIES, "Dominica"), ("Samoa", COUNTRIES, "Samoa"),
    ("Sudan", COUNTRIES, "Sudan"), ("Congo", COUNTRIES, "Congo"),
    ("Korea", COUNTRIES, None),            # two Koreas: we do not choose
    ("United States", COUNTRIES, None),    # two options contain it: we do not choose
    ("Italia", COUNTRIES, None),           # another language: asked to the user, never "India" or "Italy" by likeness
    ("Roma", PROVINCES, "Roma"), ("Reggio Emilia", PROVINCES, "Reggio Emilia"),
    ("Reggio", PROVINCES, None), ("Rome", PROVINCES, None), ("Forli-Cesena", PROVINCES, "Forlì-Cesena"),
])
def test_a_long_menu_with_look_alike_names(value, options, expected):
    assert choose_option(value, options) == expected


def test_the_model_only_sees_short_menus(context, calls):
    """When the rules find no option, the model may pick from a short menu; a long one goes to the user."""
    def school(options):
        return FormField(field_id="education-1--schoolName", label="Education 1: School or University", type="dropdown", options=options)
    long_menu = [f"University {n}" for n in range(MAX_PICK_OPTIONS + 1)]
    result = map_form_fields("my_experience", [school(long_menu)], context)[0]
    assert result.state == "ask_user" and calls == []
    map_form_fields("my_experience", [school(long_menu[:MAX_PICK_OPTIONS])], context)
    assert calls == [("pick", "Education 1: School or University")]

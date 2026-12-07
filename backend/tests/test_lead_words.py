"""Lead forms may not ask for Aadhaar, PAN, bank or card details, passwords/OTP, caste, religion or health."""
import pytest
from app import lead_words as LW
from tests.test_lead_forms import FORM, on

BLOCK = {
    "Aadhaar": ["Aadhaar number", "Your AADHAR card no.", "adhar", "Upload aadhaar copy", "आधार नंबर", "आधार कार्ड की फोटो", "ஆதார் எண்", "ఆధార్ నంబర్", "ಆಧಾರ್ ಸಂಖ್ಯೆ", "ആധാർ നമ്പർ", "আধার নম্বর", "આધાર કાર્ડ"],
    "PAN": ["PAN card", "PAN number?", "pan no", "Permanent Account Number", "पैन कार्ड", "பான் எண்"],
    "bank or card details": ["Bank account", "Savings account number", "bank account no", "IFSC", "Credit card number", "debit card no", "CVV", "बैंक खाता", "வங்கி கணக்கு", "Bank details please"],
    "passwords or one-time codes": ["Password", "Your OTP", "one-time password", "ATM PIN", "UPI PIN", "verification code", "पासवर्ड", "ஓடிபி", "కడవు పాస్‌వర్డ్"],
    "caste": ["Caste", "sub-caste", "Your jati?", "SC/ST/OBC", "जाति", "சாதி", "కులం", "ಜಾತಿ", "ജാതി"],
    "religion": ["Religion", "What is your religion?", "Hindu / Muslim / Christian", "धर्म", "மதம்", "మతం", "ಧರ್ಮ"],
    "health": ["Any medical condition?", "diseases", "Are you pregnant?", "disability", "बीमारी", "நோய்", "వ్యాధి"],
}
HOLD = ["Account number", "Loyalty card number", "Library card number", "Visiting card details", "Electricity account number", "Customer account number", "Do you need disabled access?", "Is your shop near the kulam?", "What cancer charity do you support?", "Blood group", "UPI ID", "PAN", "Which pan do you use?", "Do you cook healthy food with health in mind? health", "Doctor's visit?", "किस आधार पर", "Is it for a temple event?", "a a d h a a r", "p4ssword", "Your community", "PIN", "Passport number"]
FREE = ["How many guests?", "Veg only?", "City and PIN code of the venue... which area?", "Which broadcaster do you watch?", "Casting call: which role?", "Panipuri or chaat?", "Company", "Expand on your idea", "What is your budget?", "Banker's lunch?", "Number of rooms", "Japan trip?",
        "Which topic?", "What time works?", "Best phone to call", "எத்தனை பேர்?", "कितने लोग?", "ఎంత మంది?"]

@pytest.mark.parametrize("kind,text", [(k, t) for k, ts in BLOCK.items() for t in ts])
def test_clearly_asked(kind, text): assert LW.look(text) == ("block", kind)
@pytest.mark.parametrize("text", HOLD)
def test_only_resembles(text): assert LW.look(text)[0] == "hold"
@pytest.mark.parametrize("text", [t for t in FREE if "PIN" not in t])
def test_ordinary_questions_are_free(text): assert LW.look(text) == (None, "")
@pytest.mark.parametrize("text", ["AA‍DHAAR", "ａａｄｈａａｒ", "Aadháar", "AADHAAR!!!", "  aadhaar\n"])
def test_writing_it_differently_does_not_help(text): assert LW.look(text) == ("block", "Aadhaar")

Q = lambda label, **k: {"id": "x", "label": label, **k}  # noqa: E731


@pytest.mark.usefixtures("dated")   # lead forms are for adults
def test_a_form_that_asks_is_refused_on_create_and_edit_only_while_switched_on(client, admin, riya):
    on(client, admin); bad = {**FORM, "questions": [Q("Aadhaar number")]}; ok = {**FORM, "questions": [Q("How many guests?")]}
    old = client.post("/lead-forms", headers=riya, json=bad); assert old.status_code == 200, old.text      # OFF = as before
    assert client.put("/admin/config/base", headers=admin, json={"features": {"leadForms": True, "leadFormWords": True}}).status_code == 200
    r = client.post("/lead-forms", headers=riya, json=bad); assert r.status_code == 400 and "can't ask for Aadhaar" in r.json()["detail"]
    r = client.post("/lead-forms", headers=riya, json={**FORM, "questions": [Q("Pick one", type="choice", options=["Yes", "My PAN card"])]}); assert r.status_code == 400
    good = client.post("/lead-forms", headers=riya, json=ok); assert good.status_code == 200, good.text
    assert client.put(f"/lead-forms/{good.json()['id']}", headers=riya, json=bad).status_code == 400

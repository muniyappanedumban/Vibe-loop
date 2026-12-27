"""An amount is not a code: RAJI hides codes and passwords, and leaves sums, years and place codes alone (found 16 Dec in the chat page)."""
import pytest
from app.assistant import mask


@pytest.mark.parametrize("t", ["What is 18% GST on 2500?", "Is 45000 a good price for a used scooter", "₹2500 for the login page", "I was born in 1998", "Shops near pin code 636701", "Pay 1500 rupees with code", "How do I change my password?", "what is an OTP?", "I forgot my password."])
def test_numbers_that_are_no_secret_stay(t): assert mask(t) == (t, False)


@pytest.mark.parametrize("t,gone", [("482913", "482913"), ("my code is 4821", "4821"), ("4821 is the OTP they sent", "4821"), ("password: tiger22", "tiger22"), ("password: ?!#%", "?!#%"), ("my password is a?", "a?"), ("card 4111 1111 1111 1111", "4111"), ("मेरा ओटीपी 482913", "482913"),
                                    ("they sent me 482913 to sign in", "482913"), ("my pin 4321", "4321")])
def test_codes_are_hidden(t, gone):
    out, hid = mask(t); assert hid and gone not in out and "•••" in out

"""The payment gateways the server can call. An unknown name is refused: it must never fall through to another gateway."""
from . import cashfree, paytm, payu, phonepe, razorpay
from .common import ProviderRefused

ADAPTERS = {"razorpay": razorpay, "cashfree": cashfree, "phonepe": phonepe, "paytm": paytm, "payu": payu}      # the owner's five (15 Dec 2026)
CHOSEN = ("phonepe", "paytm", "payu")      # used only when the admin picks one as first or second gateway in Connect: stored keys alone start nothing

def own_page(name: str) -> bool: return bool(getattr(ADAPTERS.get(name), "OWN_PAGE", False))      # opens through pay_pages.py; our order id is its reference

def adapter(name: str):
    if name not in ADAPTERS: raise ProviderRefused(f"Unknown payment gateway: {name}")
    return ADAPTERS[name]

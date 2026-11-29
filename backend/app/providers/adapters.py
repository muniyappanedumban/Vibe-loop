"""The payment gateways the server can call. An unknown name is refused: it must never fall through to another gateway."""
from . import cashfree, razorpay
from .common import ProviderRefused

ADAPTERS = {"razorpay": razorpay, "cashfree": cashfree}

def adapter(name: str):
    if name not in ADAPTERS: raise ProviderRefused(f"Unknown payment gateway: {name}")
    return ADAPTERS[name]

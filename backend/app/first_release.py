"""What the first store release promises, held on the server so that no admin setting can undo it (env NO_ADS,
NO_PAYMENTS, NO_HEALTH and FIRST_RELEASE, each on its own; production's compose file sets all four). Not set, "" or "0": off, the settings decide. Anything else is on, also a typing mistake.
 - NO_ADS: no business ad, promotion, in-app message, "From VibeLoop" promo, boost or "Our apps" card is served, and no boost is sold.
 - NO_PAYMENTS: the money switches count as off for everybody, no order (so no payment page) is made and no payout is requested or sent.
 - NO_HEALTH: the Emergency Card and the Workout Pair count as off. Nothing is deleted.
 - FIRST_RELEASE: every new account gives its date of birth and is 15 or older. The old password sign-up, which proves neither an address nor an age, is closed.
 - 15 to 17: closed until a parent's consent can really be verified (UNDER18_SIGNUP=1 opens it; the owner decides, with legal advice).
   A minor who has an account (also from before) needs a granted consent before writing, whatever the settings say."""
import os
from fastapi import HTTPException

MIN_AGE = 15     # the app's own floor, with or without FIRST_RELEASE

def _set(name: str) -> bool: return os.environ.get(name, "").strip() not in ("", "0")
def on() -> bool: return _set("FIRST_RELEASE")
def no_ads() -> bool: return _set("NO_ADS")
def no_payments() -> bool: return _set("NO_PAYMENTS")
def no_health() -> bool: return _set("NO_HEALTH")

MONEY = ("money", "subscriptions", "store", "tips", "ads", "platformFees")      # routes_money.FLAGS
HEALTH = ("emergencyCard", "workoutPair")

def payments_closed() -> None:
    if no_payments(): raise HTTPException(403, "Payments aren't available in this version. Nothing was charged.")

def overlay(cfg: dict) -> dict:
    """The last word on the resolved config, after layers, schedules and rollouts. A copy: cfg may come from the cache."""
    if no_payments(): cfg = {**cfg, "features": {**cfg["features"], **{k: False for k in MONEY}}}
    if no_health():
        a = cfg.get("addons") or {}; cfg = {**cfg, "addons": {**a, "hush": {**(a.get("hush") or {}), **{k: False for k in HEALTH}}}}
    return cfg

def under18_open() -> bool: return not on() or os.environ.get("UNDER18_SIGNUP", "").strip() == "1"     # here only exactly "1" opens

def old_sign_up_closed() -> None:
    if on(): raise HTTPException(403, "Please create your account in the VibeLoop app")

def check_minor(age: int) -> None:
    if age < 18 and not under18_open(): raise HTTPException(403, "Accounts for people under 18 aren't open yet")

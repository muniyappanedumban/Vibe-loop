"""What the first store release promises, held on the server so that no admin setting can undo it (env NO_ADS,
NO_PAYMENTS, NO_HEALTH, NO_LIFEREEL and FIRST_RELEASE, each on its own; production's compose file sets all five). Not set, "" or "0": off, the settings decide. Anything else is on, also a typing mistake.
 - NO_ADS: no business ad, promotion, in-app message, "From LoopVib" promo, boost or "Our apps" card is served, and no boost is sold.
 - NO_PAYMENTS: the money switches count as off for everybody, no order (so no payment page) is made and no payout is requested or sent.
 - NO_HEALTH: the Emergency Card (Lifecard), Workout Pair (Fitpair), Mood Weather, Check-in Circle and Habit Buddies count as off. Nothing is deleted.
 - NO_LIFEREEL: LifeReel counts as off, and nobody opens one that was shared before. Its owner can still delete it.
 - FIRST_RELEASE: the old password sign-up, which doesn't prove the address, is closed.
 - Always, with or without any of these: every new account gives a date of birth and is 18 or older (MIN_AGE).
   A minor who has an account from before needs a granted consent before writing, whatever the settings say."""
import os
from fastapi import HTTPException

MIN_AGE = 18     # the app's own floor, with or without FIRST_RELEASE

def _set(name: str) -> bool: return os.environ.get(name, "").strip() not in ("", "0")
def on() -> bool: return _set("FIRST_RELEASE")
def no_ads() -> bool: return _set("NO_ADS")
def no_payments() -> bool: return _set("NO_PAYMENTS")
def no_health() -> bool: return _set("NO_HEALTH")
def no_lifereel() -> bool: return _set("NO_LIFEREEL")

MONEY = ("money", "subscriptions", "store", "tips", "ads", "platformFees", "adAutoTopup", "payouts", "paidLoops", "playBilling")      # routes_money.FLAGS, plus the two that pay out or charge
HEALTH = ("emergencyCard", "workoutPair", "moodWeather", "checkInCircle", "habitBuddies")

def payments_closed() -> None:
    if no_payments(): raise HTTPException(403, "Payments aren't available in this version. Nothing was charged.")

def open_link(url: str | None) -> str | None:
    """A payment page that was made before: not given out while payments are closed. (One that is open at the provider can't be closed from here.)"""
    return None if no_payments() else url

def held() -> set[str]:
    """The feature switches that the server's own locks keep off now, whatever is saved. The admin page shows their saved state with this note."""
    return ({*MONEY, "earn"} if no_payments() else set()) | ({"lifeReel"} if no_lifereel() else set())

def overlay(cfg: dict) -> dict:
    """The last word on the resolved config, after layers, schedules and rollouts. A copy: cfg may come from the cache."""
    if no_payments(): cfg = {**cfg, "features": {**cfg["features"], **{k: False for k in MONEY}, "earn": False}}      # earn: the Earn section, which only sells
    if no_lifereel(): cfg = {**cfg, "features": {**cfg["features"], "lifeReel": False}}
    if no_health():
        a = cfg.get("addons") or {}; cfg = {**cfg, "addons": {**a, "hush": {**(a.get("hush") or {}), **{k: False for k in HEALTH}}}}
    return cfg


def old_sign_up_closed() -> None:
    if on(): raise HTTPException(403, "Please create your account in the LoopVib app")

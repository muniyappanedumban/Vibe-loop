"""R44 item 11: India only, one set of input types for every form. A state is one of the 36 states/UTs (geo_india.STATES), under either of
its codes where it has two (TG/TS, OD/OR); a country is IN; money is INR. Stored upper-case as sent."""
from typing import Annotated
from pydantic import AfterValidator, Field

_PAIRS = {"TS": "TG", "OR": "OD"}


def _codes() -> set[str]:
    from .geo_india import STATES
    return {c for c, *_ in STATES} | set(_PAIRS)


def _state(v: str) -> str:
    s = (v or "").strip().upper()
    if s not in _codes(): raise ValueError("Pick an Indian state or union territory")
    return s


def _country(v: str) -> str:
    s = (v or "").strip().upper()
    if s != "IN": raise ValueError("India only")
    return s


INState = Annotated[str, Field(min_length=2, max_length=4), AfterValidator(_state)]
INCountry = Annotated[str, Field(min_length=2, max_length=2), AfterValidator(_country)]
INR = Annotated[str, Field(default="INR", pattern=r"^INR$")]


def _address(v: str) -> str:
    """'line, city, State PIN' (the web and app send this): ends with a 6-digit Indian PIN. Empty stays empty (optional fields)."""
    import re
    s = " ".join((v or "").split())
    if s and not re.search(r"(?:^|[\s,])[1-9][0-9]{5}$", s): raise ValueError("End the address with its 6-digit PIN code")
    return s


INAddress = Annotated[str, Field(default="", max_length=300), AfterValidator(_address)]

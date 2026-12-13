"""R123: verification providers. STUB ONLY (owner rule: real KYC/PAN/GST providers are an owner decision with cost). Nothing here
calls the network; staff decide by hand. A live provider raises until the owner switches one in, in code, after legal sign-off."""
import secrets

PROVIDER = "stub"

def check(kind: str, doc_kinds: list[str]) -> dict:
    if PROVIDER != "stub": raise RuntimeError("A live verification provider needs the owner's decision (R123)")
    return {"result": "manual", "ref": "stub_" + secrets.token_hex(6)}


def verify(kind: str, number: str | None, fields: dict) -> dict:
    """Is this document genuine and do the details match the official record? {result: genuine|mismatch|manual, match}.
    The stub always answers "manual" (staff decide), so nothing is accepted automatically until a real provider is chosen."""
    if PROVIDER != "stub": raise RuntimeError("A live verification provider needs the owner's decision (R123)")
    return {"result": "manual", "match": None}

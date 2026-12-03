"""R123: verification providers. STUB ONLY (owner rule: real KYC/PAN/GST providers are an owner decision with cost). Nothing here
calls the network; staff decide by hand. A live provider raises until the owner switches one in, in code, after legal sign-off."""
import secrets

PROVIDER = "stub"

def check(kind: str, doc_kinds: list[str]) -> dict:
    if PROVIDER != "stub": raise RuntimeError("A live verification provider needs the owner's decision (R123)")
    return {"result": "manual", "ref": "stub_" + secrets.token_hex(6)}

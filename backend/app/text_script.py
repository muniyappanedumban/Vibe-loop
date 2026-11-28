"""Which writing system a piece of text is in (rule-based, no AI). Shared by Loop extras (PRD-034) and creator tools
(PRD-133). hi covers every Devanagari language (mr, ne, …) and ur every Arabic-script one — scripts, not exact languages."""
SCRIPTS = (("ta", 0x0B80, 0x0BFF), ("hi", 0x0900, 0x097F), ("bn", 0x0980, 0x09FF), ("te", 0x0C00, 0x0C7F), ("kn", 0x0C80, 0x0CFF),
           ("ml", 0x0D00, 0x0D7F), ("gu", 0x0A80, 0x0AFF), ("pa", 0x0A00, 0x0A7F), ("or", 0x0B00, 0x0B7F), ("ur", 0x0600, 0x06FF))


def script_lang(t: str) -> str:
    n = {}
    for ch in t or "":
        o = ord(ch)
        for k, a, b in SCRIPTS:
            if a <= o <= b: n[k] = n.get(k, 0) + 1; break
        else:
            if ch.isascii() and ch.isalpha(): n["latin"] = n.get("latin", 0) + 1
    return max(n, key=n.get) if n else "none"

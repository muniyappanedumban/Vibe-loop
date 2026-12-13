"""Claude for the assistant and AI features (owner 5 Dec, relayed by tab vibeloop5: "use AI and chatbot with Haiku 5.5, the lower model").
ONE place that calls the model. Everything in front of it stays: the feature's own switch, the person's own AI switch, the AI emergency stop
(ai_stop.refuse / refuse_own) and the daily caps (ai_stop.spend) are asked by the caller first.
Reads the admin's Plugs → AI entry (routes_integrations "ai": provider, model, enabled, apiKey; decrypted there). Calls nothing while it is not
enabled, not "anthropic", has no key, or the official SDK (`anthropic`) is not installed (adding it waits for the owner's word on packages).
Model: the stored one, default claude-haiku-5-5. Effort low (chat/help), no prefill, no sampling parameters; a refusal is an answer of None.
Sent: only the masked text the person typed and the help-article titles we found; never names, ids, phone numbers or chats."""
import logging, re
from sqlalchemy.orm import Session
from .config_resolver import BASE
from .feature_registry import META

BASE["features"].setdefault("saathiClaude", False); META["saathiClaude"] = ("glow", "vibeloop4", "normal", [])

log = logging.getLogger("vibeloop.claude")
DEFAULT_MODEL = "claude-haiku-5-5"
_PRIVATE = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}\.[\w.]{2,63}|@\w{2,30}|\+?\d[\d ()-]{5,24}\d")      # emails, @handles, phone and other long numbers


def scrub(text: str) -> str:
    """What may leave the app: no email, @handle or number of 7+ digits (Saathi's own mask keeps 10-digit phones)."""
    return _PRIVATE.sub("•••", (text or "")[:20000])   # CodeQL ReDoS: bounded input
HELP_SYSTEM = ("You are Saathi, the in-app help assistant of LoopVib, an Indian social app with two sections: Glow (public posts, Drops, "
               "Blinks, Flicks) and Hush (private chats and calls). Answer the user's question about using the app in 1-4 short sentences, "
               "in the language they wrote in (Hinglish and Tanglish are fine). Use only the help articles listed when they fit; if you do not "
               "know, say so and suggest talking to a person. Never ask for passwords, OTPs, bank or card details. Do not give legal, medical "
               "or financial advice. Plain text, no markdown.")


def config(db: Session) -> dict | None:
    """The usable AI plug, or None (off, other provider, no key)."""
    from .paid_ai import on as paid_on
    if not paid_on(db): return None      # the owner's lock over every paid AI service: off means no call, whatever else is set
    from .routes_integrations import get_config
    c = get_config(db, "ai") or {}
    if c.get("enabled") is not True or (c.get("provider") or "anthropic") != "anthropic" or not c.get("apiKey"): return None
    m = (c.get("model") or "").strip()
    try:
        from .routes_integrations import ai_model_id      # tab vibeloop5's normaliser ("haiku 5.5" -> claude-haiku-5-5), when folded
        m = ai_model_id(m) if m else m
    except ImportError: pass
    return {"apiKey": c["apiKey"], "model": m if m.startswith("claude-") else DEFAULT_MODEL}      # a name typed before that: the default


def _client(key: str):
    try: import anthropic
    except ModuleNotFoundError: return None
    return anthropic.Anthropic(api_key=key, timeout=20.0, max_retries=1)


# L1621 regional conversation modes (features.regionalTalkModes, OFF): how Saathi talks, picked by the person (settings.talkMode).
TALK_MODES = {"english": "Reply in simple English.", "hinglish": "Reply in casual Hinglish (Hindi in Latin letters mixed with English).",
              "tanglish": "Reply in casual Tanglish (Tamil in Latin letters mixed with English).",
              "script": "Reply in the app language, written in its own script, in an easy everyday tone."}


def help_reply(db: Session, text: str, titles: list[str], lang: str = "en", mode: str = "auto") -> str | None:
    """One short help answer, or None when the plug is off, the call fails or the model declines."""
    c = config(db)
    if not c: return None
    client = _client(c["apiKey"])
    if client is None: return None
    try:
        import anthropic
        failed = (anthropic.APIStatusError, anthropic.APIConnectionError)
    except ModuleNotFoundError: failed = ()      # only a stand-in client (tests) gets here without the SDK
    ctx = "Help articles: " + "; ".join(t[:120] for t in titles[:5]) if titles else "No matching help article was found."
    try:
        r = client.messages.create(model=c["model"], max_tokens=1024, output_config={"effort": "low"},
                                   system=[{"type": "text", "text": HELP_SYSTEM, "cache_control": {"type": "ephemeral"}}],
                                   messages=[{"role": "user", "content": f"{ctx}\nApp language: {lang}\n{TALK_MODES.get(mode, '')}\nQuestion: {scrub(text)[:1000]}".replace("\n\n", "\n")}])
    except failed as e:      # status errors (bad key, rate limit after the SDK's retry, server) and connection errors: no answer
        log.warning("claude help: %s %s", type(e).__name__, getattr(e, "status_code", "")); return None
    if r.stop_reason == "refusal": return None
    out = "".join(b.text for b in r.content if b.type == "text").strip()
    return out[:1200] or None

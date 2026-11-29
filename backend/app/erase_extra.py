"""Account erasure: what the table-by-table purge (routes_trust.purge_user) can't see. A post's row stays (other people's comments point at it) but
nothing the person wrote, drew, filmed or where they were may stay on it; and many features keep private data in KV, keyed by the person, by
something they made, or with the owner inside the value.

KEPT on purpose is listed in KEPT with the reason, so that nothing is left by accident (test_erase_extra)."""
import logging
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M

log = logging.getLogger("vibeloop.erase")

# Every column of posts: emptied with this value, or kept (a reason).
POST_EMPTY = {"text": "", "media_url": None, "media": None, "media_kind": None, "edit": None, "canvas": None, "place": None, "lat": None, "lng": None, "tags": [], "collab": None,
              "sound": None, "poll": None, "lens": None, "bg": None, "slides": None, "mood": "", "interest": "", "pinned_at": None, "publish_at": None, "seed_reactions": {}}
POST_KEPT = {"id": "comments and reports point at it", "author_id": "points at 'Deleted account'", "kind": "a word like photo", "hue": "a colour", "shares": "a count", "views": "a count",
             "hidden": "set: nobody sees it", "at": "order of the records", "audience": "circle or public"}

# KV rows of these namespaces go when one part of the key (parts are split by ':') is the person's id.
BY_PERSON = {"notes": "private notes", "notes_in": "notes inbox", "planner": "private planner", "planner_in": "planner inbox", "col_shared": "collections shared with them", "notif_digest": "held notices",
             "enq_open": "enquiry note", "pro_profile": "professional profile", "shield_dismiss": "hidden tips", "email_change": "holds an email address", "recovery_cooldown": "", "acct_mode": "account mode",
             "usage_split": "daily use", "helpVotes": "help votes", "leadinv": "invitations", "ctool": "private notes, research, outlines, requests", "loopx": "private loop notes", "cheer": "cheers inbox",
             "guardian": "guardian's name and email", "org_invite": "invitations", "totpUsed": "last 2-step code step"}
# KV rows of these namespaces go when one part of the key is the id of a post by this person.
BY_POST = {"ctool": "captions, sources and marks of a post", "captions": "caption job", "render": "render job: names the input files", "collab": "collaboration of a post", "duet": "duet job", "duet_off": ""}
# KV rows of these namespaces go when value[field] is the person's id.
BY_OWNER = {"lifereel": "owner", "transfer": "owner", "gifs": "owner", "cutroom": "owner", "studiofx": "owner", "enq": "from", "assistantConv": "user"}
# Tables that name a person without a foreign key: rows that are only about this person.
TABLES = [("announcement_acks", "user_id"), ("promotion_events", "user_id"), ("push_sends", "user_id"), ("sealed_otks", "user_id"), ("sealed_to_device", "user_id"), ("sealed_to_device", "sender"), ("sticker_answers", "user_id")]
KEPT = {
    "orders, gifts, memberships, ledger_entries, journal_entries, payout_holds, membership_tiers, spark_boosts, ad_invoices, subscription_events": "money records (tax and accounting law)",
    "payout_transfers, refunds, tax_snapshots, approval_requests, recon_runs, webhook_events, audit, KV disputes": "money and decision records, kept on purpose; how long is a question for the owner, a CA and a lawyer",
    "orders.note, gifts.note": "the person's own words on a money record: OPEN, emptying them is proposed (vibeloop3), not decided",
    "boost_impressions": "counts an advertiser was charged for", "creator_kyc, pro_verify": "identity checks: how long is a legal question for the owner",
    "chat_messages, messages, town_messages": "they stay with the other people and show 'Deleted account' (documented above)", "consent_records": "proof of consent", "rights_strikes, copyright_notices, upload_declarations, incidents": "safety and rights records",
    "sealed_device_changes": "tells other people's devices that keys changed", "lead_responses, ad_conversions": "answers given to a business / its measurement: a legal question for the owner",
    "dead letters of OTHER people": "a push to someone else can carry this person's name and words; it isn't found by id: OPEN (a time limit on the table would end it)",
    "KV org, org_seat": "the organisation's own record of its members", "KV creator jar/slots/split/costs": "money settings", "KV live_*, loopx qa/join/exits, others' cheers and rr boxes": "things said in other people's spaces: the id then points at 'Deleted account'; open question for the owner",
}


def has_part(key: str, ids: set[str]) -> bool: return any(p in ids for p in key.split(":"))

def _kv_by_part(db: Session, spaces, ids: set[str]):
    """The key is compared part by part: an id is never matched as a piece of a longer one, and '_' in an id is not a wildcard."""
    for ns in spaces:
        if not ids: return
        keys = [k for k in db.scalars(select(M.KV.key).where(M.KV.ns == ns)) if has_part(k, ids)]
        for k in keys: db.delete(db.get(M.KV, (ns, k)))

DEAD_FIELDS = ("uid", "userId", "user_id")
def _dead_letters(db: Session, uid: str):
    """Failed pushes TO this person: title, body, device. Whose it is stands in the payload and at the start of ref ("<uid>:<kind>"); both are compared
    whole. A row with an odd payload is found by its ref. One source today: push (push.py); another one that names its person the same way goes too."""
    from sqlalchemy import func, or_
    from .deadletter import DeadLetter as D
    mine = [D.payload[f].as_string() == uid for f in DEAD_FIELDS] + [D.ref == uid, func.substr(D.ref, 1, len(uid) + 1) == uid + ":"]
    for i in list(db.scalars(select(D.id).where(or_(*mine)))): db.execute(D.__table__.delete().where(D.__table__.c.id == i))

def _try(db: Session, what: str, f):
    sp = db.begin_nested()
    try: f(); db.flush(); sp.commit(); return True
    except Exception as e: sp.rollback(); log.error("erase %s failed (%s)", what, type(e).__name__); return False

def posts(db: Session, uid: str) -> list[str]:
    ids = []
    for p in db.scalars(select(M.Post).where(M.Post.author_id == uid)):
        p.hidden = True; ids.append(p.id)
        for c, v in POST_EMPTY.items(): setattr(p, c, type(v)(v) if isinstance(v, (list, dict)) else v)
    return ids

def run(db: Session, uid: str) -> list[str]:
    """Erases it all; returns what could not be erased (empty = everything). Safe to run again."""
    from .db import Base
    bad, mine = [], set(); steps = [("posts", lambda: mine.update(posts(db, uid))), ("kv by person", lambda: _kv_by_part(db, BY_PERSON, {uid})), ("kv by post", lambda: _kv_by_part(db, BY_POST, mine)), ("dead letters", lambda: _dead_letters(db, uid))]
    for ns, f in BY_OWNER.items():
        steps.append((f"kv {ns}", lambda ns=ns, f=f: [db.delete(r) for r in db.scalars(select(M.KV).where(M.KV.ns == ns, M.KV.value[f].as_string() == uid))]))
    for t, c in TABLES:
        tab = Base.metadata.tables[t]; steps.append((f"{t}.{c}", lambda tab=tab, c=c: db.execute(tab.delete().where(tab.c[c] == uid))))
    for what, f in steps:
        if not _try(db, what, f): bad.append(what)
    return bad

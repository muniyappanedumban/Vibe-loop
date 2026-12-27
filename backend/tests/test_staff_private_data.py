"""EM-19-033 / EM-12-062: no admin role — not even the owner — can read private message text through the admin API by
default. We plant a unique phrase in a Hush chat, then call every parameter-free GET under /admin/ as the owner and as a
platform admin and check the phrase never comes back (stats and counts are fine; content is not)."""
import pytest
from fastapi.routing import APIRoute
from app.main import app
from tests.conftest import login, one_loop

SECRET = "zq7-private-phrase-913"

def admin_gets():
    out = []
    def walk(items):
        for r in items:
            if isinstance(r, APIRoute) or (getattr(r, "endpoint", None) and getattr(r, "methods", None)):
                if "GET" in r.methods and r.path.startswith("/admin/") and "{" not in r.path: out.append(r.path)
            elif hasattr(r, "effective_candidates"): walk(r.effective_candidates())
    walk(app.routes); return sorted(set(out))

def test_no_admin_route_returns_private_messages(client, riya):
    assert client.post("/chats/c1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert SECRET in client.post("/chats/c1/messages", headers=riya, json={"text": "ping"}).text          # the phrase really is stored and readable by its owner
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:                                           # a platform admin (super_admin) besides the owner account
        u = db.get(M.User, client.get("/me", headers=login(client, "u1@demo.vibeloop.app")).json()["id"]); u.role = "super_admin"; db.commit()
    paths = admin_gets(); assert len(paths) > 100
    leaks = []
    for who in ("admin@vibeloop.app", "u1@demo.vibeloop.app"):
        h = login(client, who)
        for p in paths:
            r = client.get(p, headers=h)
            if SECRET in r.text: leaks.append(f"{who} {p}")
    assert not leaks, leaks


# ---------- the routes with parameters: every one is asked with every kind of real id ----------
DESIGNED = set()   # a route that may show message text must be named here with its reason; none today


def admin_param_routes():
    out = {}
    def walk(items):
        for r in items:
            if hasattr(r, "effective_candidates"): c = r.effective_candidates; walk(c() if callable(c) else c)
            elif getattr(r, "methods", None) and "GET" in r.methods and r.path.startswith("/admin/") and "{" in r.path: out.setdefault(r.path, r)
    walk(app.routes); return out

def admin_param_gets(): return sorted(admin_param_routes())

def takes_reason():
    """The routes that know ?reason=. Any other one answers the same with it."""
    q = lambda d: [*d.query_params, *(x for y in d.dependencies for x in q(y))]   # noqa: E731
    return {p for p, r in admin_param_routes().items() if any(x.alias == "reason" for x in q(r.dependant))}


def real_ids(client, admin):
    """One id of every kind a staff page can be opened with, the private message's own among them."""
    from app.db import SessionLocal, Base
    from app import models as M
    from sqlalchemy import String, select
    with SessionLocal() as db:
        ids = {"usr_riya", "u1", "cv_u1", "c1", "base", "IN", "en", "hi", "social", "chat"}
        ids |= set(db.scalars(select(M.ChatMsg.id).where(M.ChatMsg.text == SECRET))) | set(db.scalars(select(M.Message.id).where(M.Message.text == SECRET)))
        for t in Base.metadata.sorted_tables:
            pk = list(t.primary_key.columns)
            if len(pk) == 1: ids |= {str(x) for x in db.scalars(select(pk[0]).limit(1))}
    mid = next(i for i in ids if i.startswith("cm"))
    assert client.put("/admin/config/base/draft", headers=admin, json={"features": {"chatGames": False}}).status_code == 200   # a real draft: /draft/preview opens with "base"
    r = client.post("/admin/speakup/legal-order", headers=admin, json={"authority": "Test court", "reference": "R-1", "orderDate": "2026-11-29", "targetType": "message", "targetId": mid})
    assert r.status_code == 200, r.text
    return sorted(ids | {r.json()["id"], mid})


def fill_empty_tables():
    """One made-up row in every empty table with a single key, so pages that need an id have one. Rows a table refuses are skipped."""
    from app.db import SessionLocal, Base
    from sqlalchemy import Boolean, BigInteger, Float, Integer, JSON, Numeric, func, select, text
    made = []
    with SessionLocal() as db:
        for t in Base.metadata.sorted_tables:
            pk = list(t.primary_key.columns)
            if len(pk) != 1 or db.scalar(select(func.count()).select_from(t)): continue
            row = {}
            for c in t.c:
                if c.primary_key: row[c.name] = 987654 if isinstance(c.type, (Integer, BigInteger)) else f"zz{t.name}"[: getattr(c.type, "length", None) or 40]
                elif c.default is not None or c.nullable: continue
                elif any(fk.column.table.name == "users" for fk in c.foreign_keys): row[c.name] = "usr_riya"
                elif isinstance(c.type, Boolean): row[c.name] = False
                elif isinstance(c.type, (Integer, BigInteger, Float, Numeric)): row[c.name] = 1
                elif isinstance(c.type, JSON): row[c.name] = {}
                else: row[c.name] = "x"
            sp = db.begin_nested()
            try: db.execute(text("SET LOCAL session_replication_role = replica")); db.execute(t.insert().values(**row)); sp.commit(); made.append(str(row[pk[0].name]))
            except Exception: sp.rollback()
        db.commit()
    return made


def plant_r78_details():
    """R78 winner details for a real member (KV, so no table gives the route an id): staff may read them with a reason; the canary must not be there."""
    import json
    from app.db import SessionLocal
    from app import models as M
    from app.crypto_store import encrypt
    with SessionLocal() as db:
        db.merge(M.KV(ns="r78prof", key="usr_riya", value={"name": "Riya", "location": "", "skills": [], "profession": "", "consentAt": 1, "consentVersion": "r78-1",
                                                          "private": encrypt(json.dumps({"address": "12 Main Road, Coimbatore 641001", "phone": "", "email": ""}))})); db.commit()
    return "usr_riya"


def plant_internship():
    """R78 internships (vibeloop2): a programme plus an application, so the sweep opens /admin/internships/{pid}/applications with a real id."""
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.KV(ns="intprog", key="canary-intern", value={"title": "Sweep programme", "partner": "Sweep partner", "closesAt": 2**45, "open": True}))
        db.merge(M.KV(ns="intapp", key="usr_riya:canary-intern", value={"status": "applied", "at": 1, "profile": {"name": "Riya"}, "history": []})); db.commit()
    return "canary-intern"


def plant_reported_mood():
    """The staff page of one reported Mood: it opens only while its report is undecided."""
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.Status(id="canary-mood", user_id="usr_riya", kind="text", text="A Mood the staff sweep opens", audience="public")); db.flush()
        db.merge(M.Report(id="canary-moodreport", reporter_id="usr_riya", target="status:canary-mood", reason="spam", status="open")); db.commit()
    return "canary-moodreport"

def plant_rollout():
    """L274 experiments readout: it opens only for a feature with a rollout (its cohort salt). A rollout of "live" (already an id) with a holdout."""
    from app.db import SessionLocal
    from app import feature_registry as FR
    with SessionLocal() as db:
        rs = FR.rollouts_locked(db); rs["live"] = {**(rs.get("live") or {}), "pct": 50, "holdout": 10, "salt": "canary", "state": "published"}
        FR._put(db, "featureRollouts", rs); db.commit()
    return "live"

def plant_lesson():
    """R90 Admin Academy: a published lesson (KV, so no table gives the route an id). Its body is free staff text: the sweep opens it like any other page."""
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.KV(ns="academy", key="canary-lesson", value={"title": "Sweep lesson", "body": "A lesson the staff sweep opens.", "page": None, "roles": [],
                                                                 "questions": [], "published": True, "version": 1, "by": "admin", "at": 1})); db.commit()
    return "canary-lesson"


def plant_company():
    """Enterprise: a company is a business account (same id), and its page shows that account, so the made-up row of fill_empty_tables opens nothing."""
    from app.db import SessionLocal
    from app.enterprise_models import EntCompany
    from app.models_ads import Advertiser
    with SessionLocal() as db:
        a = db.query(Advertiser).filter(Advertiser.owner_id == "usr_riya").first()
        if not a: a = Advertiser(id="adv_canary", owner_id="usr_riya", business_name="Sweep Company", email="sweep@example.com", category="food"); db.add(a); db.flush()
        db.merge(EntCompany(id=a.id, type="other", status="on")); db.commit(); return a.id

def plant_debit_note():
    """A debit note kept under its own key (KV): its PDF names the buyer and the invoice only."""
    from app.db import SessionLocal
    from app import models as M
    with SessionLocal() as db:
        db.merge(M.KV(ns="debitnote", key="canary-debit", value={"ref": "sale:canary", "party": "usr_riya", "gstin": None, "amount": 11800, "taxable": 10000, "cgst": 900, "sgst": 900, "igst": 0, "rateBps": 1800,
                                                                 "placeOfSupply": "33", "reason": "price difference", "at": 1, "by": "t"})); db.commit()
    return "canary-debit"

def plant_dispute():
    """A payment dispute kept under its own key (KV, so no table gives its id): in it what staff may see, and the private phrase wherever the page has no business to look."""
    from app.db import SessionLocal
    from app import models as M
    from app.disputes import NS as DISPUTES
    did = "razorpay:dp_canary"
    with SessionLocal() as db:
        db.merge(M.KV(ns=DISPUTES, key=did, value={"id": did, "provider": "razorpay", "providerRef": "dp_canary", "orderId": None, "amount": 100, "status": "unmatched", "reason": "canary", "at": 1,
                                                    "history": [{"at": 1, "by": "t", "what": "opened"}], "message": SECRET, "evidence": [{"text": SECRET, "conv": {"last": SECRET}}]})); db.commit()
    return did


# Ids also include "live", a switch key, so /admin/features/switch/{key} is opened and checked too (Q98).
NOT_OPENED = {          # routes no id opens in this test: the canary says nothing about them. A new one fails the test.
    "/admin/look-checks/people/{pid}/picture",      # names of the invented people we ship, not ids of rows: one picture file from the written list, no real person and no text. Opened with a real name in test_shipped_assets
    "/admin/rights/assets/{aid}/picture",      # answers only for a record of a file we ship ourselves (the made-up record of the sweep has none): one picture from the written list. Opened with a real record in test_shipped_assets
    "/admin/people3d/jobs/{jid}/file/{name}",      # a drawing of an invented person made in the 3D workshop; the program isn't installed here. The only text behind it is the staff's own. Opened with a real drawing in test_people3d
    "/admin/campaigns/{cid}/report.pdf",      # adsReportPdf is OFF here, so it answers 404; the numbers of one campaign on paper, as its report.csv: no person, no message text. Opened with a real campaign in test_page99_biz
    "/admin/handy/{hid}/real",      # handy answers are OFF here, so it answers 409; counts and sums for the staff example, never message text. Opened with a real answer in test_handy_live
    "/admin/accounts/{uid}/signals",      # fakeSignals is OFF here, so it answers 404 for every id; counts and yes/no facts about one account, never message text. Opened with a real account in test_safety_more
    "/admin/trip-facts/{table}",      # table names, not ids: travel facts staff type (fares, timings), no person and no chat text. Opened with real table names in test_trip_facts
    "/admin/home/skills/{sid}",      # homeSkills is OFF and the sweep makes no helper; the skill names a helper typed for their own card, no chat text. Opened with a real helper in test_vl8_flows
    "/admin/case-files/course/{uid}/{rid}/{name}", "/admin/case-files/special/{uid}/{rid}/{name}",      # like the other case files: one uploaded proof of that case, never message text (test_learn_certificate, test_special_accounts)
    "/admin/case-files/bizpage/{cid}/{name}",      # like the other case files: one uploaded proof of a business page, never message text
    "/admin/brand-books/{bid}/rows",      # figures of one of our own brands, typed by staff: never a person's message (test_money_book)
    "/admin/special/{uid}/{eid}/month",      # what a special account reached in one month, as numbers; needs the id of one level of one person (test_special_accounts)
    "/admin/team/records/{rid}/bill",      # the bill an employee sent with an expense, one file; needs a sealed file on the disk, opened and written to the audit in test_employees
    # 6a274fcc: each streams ONE uploaded file (MediaFile bytes) that stands in that case's own evidence list; never message text. Opening them
    # needs a planted upload inside a ticket/org/person case, which this sweep doesn't make. Access rules: test_media_unpublished.
    "/admin/export/reports/{name}",      # the names are a fixed list, not ids; every one is opened with real rows and a private message in the database in test_report_files
    "/admin/shop/files/{key}.csv", "/admin/shop/reports/{name}",      # the same desks and money reports as a file: the names are a fixed list, opened with real ones in test_shop_admin and test_shop_pay
    "/admin/catering/bookings/{bid}/papers/{kind}.pdf",      # the second name is one of nine paper kinds, not an id; a booking's own quote or bill on paper: store, venue, sums, never message text. Opened with a real booking in test_catering_routes
    "/admin/shop/desks/{key}", "/admin/shop/desks/{key}/{rid}",      # the sweep's ids aren't desk keys; the desks hold rows of the shop, no chat text. Opened with real keys in test_shop_admin, test_shop_orders (no address, no phone) and test_shop_safe
    "/admin/case-files/ticket/{cid}/{name}", "/admin/case-files/org/{cid}/{name}", "/admin/case-files/person/{cid}/{name}",
    "/admin/match-vibes/{mid}/messages",      # an open fan room of a match: what every fan in it reads, never a private chat. Opened with a real room in test_admin_lists
    "/admin/case-files/report/{cid}/{name}", "/admin/blink-limits/{sid}/file", "/admin/access/people/{uid}/groups", "/admin/people-groups/{kind}", "/admin/access/card/{feature}",      # the names of ready groups (plans, clubs), no person in them
    "/admin/features/where/{key}/people/{uid}/effective",
    "/admin/settings-registry/{rid}/people/{uid}/preview",      # 27f48f679: the sweep's ids aren't setting ids; one person's value for one setting (no message text), proven with real ids and the audit line in test_settings_preview      # the sweep's ids aren't feature keys; test_person_effective_is_proven checks it with a real feature and uid      # the same: one picture of a reported post or Blink (view-once), behind an open report
    "/admin/app-family/apps/{aid}/links",      # the sweep's ids are not app ids; it answers only with our own apps' store addresses and whether they open (routes_app_family.check_links), no person in it
    "/admin/rji/helpers/{key}",      # helper names, not ids: counts of what stands still, no person and no chat text. Opened with real names in test_raji_helpers
    "/admin/shop/reports/{name}", "/admin/shop/files/{key}.csv",      # report and desk names, not ids: money lines of orders, and the desk's own rows as a file; no chat text. Opened with real names in test_shop_admin and test_shop_pay
    "/admin/make/{pid}/sent",      # Make and send: where one promotion went and how many were reached, no person and no chat text; opened with a real one in test_make_send
    "/admin/shop/desks/{key}", "/admin/shop/desks/{key}/{rid}",      # the sweep's ids are not desk names. Shop desks show settings, places, papers' states and product reviews (public text), never chat text; who may open each desk: test_shop_admin
    "/admin/shop/stores/{sid}/reconcile",      # one store's paid, cut back and refund numbers by order, no person and no chat text; behind shopRuleDesk (OFF here), opened with a real store in test_shop_gap20
    "/admin/approvals/requests/{rid}/steps",      # approvalFlows (OFF = 404 here): the approval steps of one request, staff names and times only; opened with a real request in test_approval_flows
    "/admin/risk/flags/{fid}/case",      # riskCases (OFF = 404 here): who took a fraud flag and staff notes, no message text; opened with a real flag in test_risk_cases
    "/admin/lawful/{rid}",      # R192 lawful-request desk: see test_lawful_requests
    "/admin/exports/{jid}/file",      # one export file, kept an hour under a random token: only the member of staff who asked for it gets it, anyone else 404. Opened with a real export in test_ux_admin5
    "/admin/work-meta/{queue}",      # six fixed queue names, not ids: priority, who has it and the due time of a piece of work, no person's words. Opened with real names in test_ux_admin5
    "/admin/features/center/{key}/who",      # switch names, not ids: who has a switch, as counts and (for staff who may read people) names, no message text. Opened with a real switch in test_ux_admin5
    "/admin/announcements/{aid}/acks/people",      # only an announcement that asks people to agree has a list (the sweep makes none): names and times, no chat text. Opened with a real one in test_ux_admin5
    "/admin/reports/{rid}/proof"}      # sealed-sender franking: opens only for a report of a franked message (the sweep has none); test_franking proves it returns the reported text and sender to moderation staff only (403 for others)      # R192 lawful-request desk: a logged request opens only with a real {rid} planted by two security admins; test_lawful_requests proves its fixed releasable fields and audit
# /admin/access/people/{uid}/groups (R132, access.groups_of): the names of the access groups staff put a person in, from KV access_groups; no message text
PARTS = 23      # 45 addresses after the develop merge (2 Dec), about 30-55 s each with the larger id list: two per part, under the 300 s mark below
def part_of(every, part): return [p for n, p in enumerate(every) if n % PARTS == part]

def test_the_parts_are_every_address_once():
    every = admin_param_gets(); parts = [part_of(every, n) for n in range(PARTS)]
    assert all(parts) and sorted(p for ps in parts for p in ps) == sorted(every) and len(set(every)) == len(every)


def plant_raji_picture():
    """A picture a person asked RAJI for, not drawn yet: the staff page looks at one by its id."""
    from app import models as M
    from app.db import SessionLocal
    with SessionLocal() as db: db.merge(M.KV(ns="rji", key="studio:usr_riya:pic_canary", value={"id": "pic_canary", "kind": "picture", "owner": "usr_riya", "status": "checking", "at": M.now_ms(), "out": None})); db.commit()
    return "pic_canary"

def plant_emergency(monkeypatch):
    """Off as shipped, like one person's billing page: an account's short ID, and an approved emergency opening asked for by the admin who looks."""
    from app import models as M, short_id
    from app.cache import cache
    from app.config_resolver import BASE
    from app.db import SessionLocal
    from app.emergency import EmergencyRequest
    for k in ("short_id", "emergency_info", "personBilling", "money", "financeClose", "pulseScore", "trustHorizon", "langReview", "ads", "adsManager", "enterprise", "adViewRules", "adsAccountLimits", "debitNotes", "accountLife", "lookVersions"): monkeypatch.setitem(BASE["features"], k, True)      # financeClose (it depends on money): /admin/money/close/{day} opens with a day id
    cache.clear()
    with SessionLocal() as db:
        u = db.get(M.User, "usr_riya")
        if not u.short_id: short_id.assign(db, u)
        db.merge(EmergencyRequest(id="er_canary", user_id="usr_riya", requester_id="usr_admin", reason="missing_person", proof_ref="FIR copy 12", note="", status="approved", approved_until=M.now_ms() + 3_600_000)); db.commit()
        return [u.short_id, "er_canary"]

@pytest.mark.timeout(300)   # a crawl of every admin address with every id: slow by nature, not stuck
@pytest.mark.parametrize("part", range(PARTS))
def test_no_admin_route_with_parameters_returns_private_messages(client, riya, admin, part, monkeypatch):
    import itertools, re
    from app import catalog10k as C
    from app.pay_more import FILES
    import time; now = int(time.time() * 1000); span = f"?from={now - 300 * 86_400_000}&to={now + 86_400_000}"      # a money file is asked for with its days
    assert client.post("/chats/c1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    assert client.post("/conv/cv_u1/messages", headers=riya, json={"text": SECRET}).status_code == 200
    made = fill_empty_tables(); ids = ["landing", "1"] + real_ids(client, admin) + made + [plant_company(), plant_dispute(), plant_debit_note(), plant_r78_details(), plant_lesson(), plant_internship(), plant_reported_mood(), plant_rollout(), plant_raji_picture()] + plant_emergency(monkeypatch) + ["workouts", "settings", "riya.chats", "terms", "shield.private", "00001", "00023", "M001", "M001.A01", "A01", "live", __import__("datetime").date.today().isoformat(), __import__("datetime").date.today().isoformat()[:7], *FILES]; every = admin_param_gets(); assert len(every) >= 34, len(every)
    ids = list(dict.fromkeys(ids))      # the rows of fill_empty_tables are among real_ids already
    paths = part_of(every, part); takes = takes_reason()
    client = type(client)(app, raise_server_exceptions=False); leaks, opened, sent = [], set(), 0
    with one_loop(client):
        for p in paths:
            names = re.findall(r"\{[^}]+\}", p)
            for combo in (itertools.product(ids, repeat=1) if len(names) == 1 else itertools.product(ids[:12] + [i for i in ids if i.startswith("cm")], repeat=len(names))):
                u = p
                for n, v in zip(names, combo): u = u.replace(n, v, 1)
                r = None
                for q in ((span,) if "/money/files/" in p else ("", "?reason=Access request 12")):
                    if q and r is not None and r.status_code == 404 and p not in takes: continue
                    sent += 1; r = client.get(u + q, headers=admin)
                    if r.status_code == 200: opened.add(p)
                    if SECRET in r.text and p not in DESIGNED: leaks.append(u)
    from tests.sweep_numbers import write; write("staff", part, opened=sorted(opened), requests=sent, ids=len(set(ids)))
    never = set(paths) - opened; print("never opened with any id:", sorted(never))
    assert not leaks, leaks[:20]
    assert never <= NOT_OPENED, f"no id opens these, so nothing is proven about them: {sorted(never - NOT_OPENED)}"
    assert opened >= {p for p in paths if p in ("/admin/privacy/users/{uid}/export", "/admin/speakup/{tid}")}, "the known ways to message text were not reached"


def test_person_effective_is_proven(client, admin, riya, monkeypatch):
    """The per-person location view: staff with config.read opens it with a real person id and the read is logged; a normal account is refused."""
    from app import models as M
    from app.db import SessionLocal
    uid = real_ids(client, admin)[0]
    got = client.get(f"/admin/features/where/polls/people/{uid}/effective", headers=admin)
    assert got.status_code == 200 and got.json()["key"] == "polls", got.text
    with SessionLocal() as db:
        row = db.query(M.Audit).filter(M.Audit.action == "feature.where.effective_read", M.Audit.detail.like(f"polls uid={uid}%")).first()
        assert row is not None
    assert client.get(f"/admin/features/where/polls/people/{uid}/effective", headers=riya).status_code in (401, 403)

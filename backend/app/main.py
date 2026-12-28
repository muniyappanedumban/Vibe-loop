from fastapi import FastAPI, Depends, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator, PrivateAttr
from typing import Annotated, Literal
import re
from sqlalchemy import select, func, or_, and_, delete, update
from sqlalchemy.orm import Session
from . import quick_routes as _quick_routes; _quick_routes.install()  # before the first router: a check that 5,800 addresses share is worked out once
from .serial import safe_place as _safe_place, no_coords as _no_coords  # a place is a name, never a position (#64)
from .config import CORS_ORIGINS, PLATFORM_FEE
from .db import get_db, engine, Base
from . import leaving as _leaving  # noqa: F401  its hook keeps the list of leaving accounts: never only by chance
from . import models as M
from .security import (hash_password, verify_password, password_ok, make_access, auth_of, current_user, require, issue_approval, consume_approval, audit)
from .score import loop_score
from .middleware import SecurityMiddleware
from . import routes_identity, routes_chat, routes_config
from .ratelimit import client_ip, enforce, write_limit
from fastapi import Request
from .v2common import bare_handle
from .serial import loop_json, post_json, posts_json, creator_json, chat_json, user_admin_json, authors_for
from .routes_feed import viewable_post
import json as _json

def js_num(x: float) -> str:
    """Format a number exactly like JS String(n) for the range we accept (< 1e21): '600', '600.5', '1234567'.
    Python's :g switches to exponent form at 1e6 and drops digits, so large payout approvals never matched."""
    return str(int(x)) if float(x).is_integer() else repr(float(x))

PAGE_MAX = 100  # hard cap for every list endpoint / sub-list
def page(limit: int) -> int: return max(1, min(int(limit), PAGE_MAX))
def small_dict(d: dict, what: str, max_keys: int = 50, max_bytes: int = 16_384) -> dict:
    """Free-form JSON bodies (settings, prefs, notes): bounded key count and serialized size."""
    if not isinstance(d, dict) or len(d) > max_keys or len(_json.dumps(d, default=str)) > max_bytes: raise HTTPException(400, f"{what} is too large")
    return d
def text_field(v, what: str, max_len: int, required: bool = False) -> str:
    if v is None: v = ""
    if not isinstance(v, str): raise HTTPException(400, f"{what} must be text")
    v = v.strip()
    if required and not v: raise HTTPException(400, f"{what} is required")
    if len(v) > max_len: raise HTTPException(400, f"{what} must be at most {max_len} characters")
    return v

from contextlib import asynccontextmanager

def _leads_loop():
    from .lead_billing import leads_loop; return leads_loop  # #347: lead-form retention purge (hourly)

def _adlinks_loop():
    from .ad_link_recheck import recheck_loop; return recheck_loop  # gap L1525: approved ad links checked again (hourly, adworks.linkRecheck OFF)

def start_loops(stop):
    """Background loops (ENT-05). Each runs once across all processes (jobs.start takes a per-loop leader lock)."""
    from . import jobs
    from .routes_trust import purge_loop          # erase accounts past their deletion date (hourly)
    from .safe_arrival import raise_loop as sa_raise_loop, tell_loop as sa_tell_loop   # Safe Arrival: overdue -> alerted, and telling the watchers; two loops, so a slow one never holds the other
    from .render import render_loop               # FFmpeg video renders (jobs in kv ns=render)
    from .routes_schedule import schedule_loop    # scheduled posts go live (every 30 s)
    from .routes_risk import risk_loop            # fraud & risk scan (KV risk/settings scanEveryMin)
    from .routes_subs import subs_loop            # renewals, grace, expiry (KV money/subs advanceEverySec)
    from .routes_recon import recon_loop          # nightly reconciliation, deferral, settlements
    from .alert_sink import alert_loop            # ENT-09: alert rules → webhook
    from .routes_retention import retention_loop  # ENT-12: scheduled retention purge (policy.scheduled)
    from .routes_creator_tools import softlaunch_loop  # PRD-177: soft-launched Drops open to everyone on time
    from .deadletter import deadletter_loop       # EM-21-031: retry failed pushes etc. with backoff
    from .routes_hiring import hiring_loop          # hiring: close past-deadline jobs, prune resumes 180 d after close
    jobs.start("render", render_loop, stop, leader=False)  # renders claim jobs with SKIP LOCKED: parallel across processes is fine
    from .storage import storage_loop             # MEDIA_BACKEND=s3: copy local media to the bucket, retry erasure deletes
    from .watch import database_loop; jobs.start("dbwatch", database_loop, stop, leader=False)  # tells the webhook when the database doesn't answer
    from .ads_plus import daily_loop as ads_daily; jobs.start("adsdaily", ads_daily, stop)   # adDailyHush (OFF): yesterday's ads at 9 for those who chose it
    from .festival_more import loop as festival_clock; jobs.start("festivals", festival_clock, stop)   # festivalNotice, festivalRemind (OFF): one greeting on the day; staff told of days nobody checked
    from .biz_growth import loop as biz_auto; jobs.start("bizauto", biz_auto, stop)   # bizAutomation (OFF): Hush messages of the business rules
    from .admin_exports import sweep_loop as exports_loop; jobs.start("exports", exports_loop, stop)   # UX 52: admin files made in the background go after an hour
    from .media_costs import loop as mediacost_loop; jobs.start("mediacost", mediacost_loop, stop)   # media traffic counted for the cost model (only while mediaCostModel is on)
    from .content_keywords import loop as keywords_loop; jobs.start("keywords", keywords_loop, stop)   # keywords + ranking signals for new public posts (only while contentKeywords is on)
    from .after_restore import loop as leavers_loop; jobs.start("leavers", leavers_loop, stop)  # who was erased, kept outside the database: a restored backup has forgotten it
    jobs.start("storage", storage_loop, stop, leader=False)  # per host: one sweeper per media volume (file lock); idle in local mode
    from .conv_members import copy_loop as members_loop; jobs.start("members", members_loop, stop)  # R164: fills conv_members once membersTable is on
    from .pulse import adoption_loop; jobs.start("adoption", adoption_loop, stop)  # #54: feature_use keeps 35 days
    from .hush_business import loop as hushbiz_loop; jobs.start("hushbiz", hushbiz_loop, stop)  # Hush Business offers beyond the first batch (OFF unless hushBusiness)
    from .raji_crew2 import loop as rajisched_loop; jobs.start("rajisched", rajisched_loop, stop)  # RAJI crew schedule (OFF unless rajiCrewSchedule)
    from .ideas26_clock import loop as ideas26_loop; jobs.start("ideas26", ideas26_loop, stop)  # vibeloop4 26 Dec: old questions, carts, cuts and blood requests go; late medicines, weekly story question
    from .cross_post import loop as crosspost_loop; jobs.start("crosspost", crosspost_loop, stop)  # posts to the person's own other apps (OFF unless crossPost)
    from .support_age import loop as supportage_loop; jobs.start("supportage", supportage_loop, stop)  # R67 ticket rules by age (OFF unless supportAgeRules)
    for name, fn in (("purge", purge_loop), ("safe_raise", sa_raise_loop), ("safe_tell", sa_tell_loop), ("schedule", schedule_loop), ("risk", risk_loop),
                     ("subs", subs_loop), ("recon", recon_loop), ("alerts", alert_loop),
                     ("retention", retention_loop), ("softlaunch", softlaunch_loop), ("leadforms", _leads_loop()), ("adlinks", _adlinks_loop()), ("deadletter", deadletter_loop),
                     ("hiring", hiring_loop)):
        jobs.start(name, fn, stop)
    from .follow_alerts import loop as followalerts_loop; jobs.start("followalerts", followalerts_loop, stop)  # R72: drop alerts and followed pages, each told once (OFF until the admin)
    from .pay_orders import loop as payorders_loop; jobs.start("payorders", payorders_loop, stop)  # orders whose gateway answer was lost, and expired links
    from .media_scope import scope_loop; jobs.start("mediascope", scope_loop, stop)  # piece two backstop: only widening can wait for it (10 min)
    from .ads_delivery import flush_loop as _addeliv; jobs.start("addeliv", _addeliv, stop, leader=False, everywhere=True)
    from .integration_health import flush_loop as _outside; jobs.start("outside", _outside, stop, leader=False, everywhere=True)   # calls to outside services, each process its own counts; also takes over the retry numbers
    from .house_ads import flush_loop as _houseads; jobs.start("houseads", _houseads, stop, leader=False, everywhere=True)   # scale: house-ad impressions, each process its own counts
    from .feed_scale import pool_loop as _fypool; jobs.start("feedpool", _fypool, stop)   # scale: For You candidate pool (features.feedPrecompute; idle while OFF)   # each process writes its own counts, so the API processes too
    from .rji_zero import loop as raji_links_loop; jobs.start("rajilinks", raji_links_loop, stop)   # RAJI product cards: store links asked a few times a day (only while the admin's linkCheck is on)
    from .call_summary import loop as callsum_loop; jobs.start("callsummary", callsum_loop, stop)   # call summaries and their links go at their time
    from .call_plans import loop as callplan_loop; jobs.start("callplans", callplan_loop, stop)   # planned calls: reminders at their time (nothing is sent while callSchedule is OFF)
    from .chat_due import due_loop; jobs.start("chatdue", due_loop, stop)   # planned chat messages: the rules are asked again at their time
    from .walk_home import loop as walks_loop; jobs.start("walkhome", walks_loop, stop)   # Walk me home: silent phones and questions without an answer; on its own, so nothing slow holds it up
    from .routes_onetap_orders import onetap_loop; jobs.start("onetap", onetap_loop, stop)  # old events, orders whose time is over
    from .routes_org import expiry_loop as orgverify_loop; jobs.start("orgverify", orgverify_loop, stop)
    def _studio_loop(lane):
        def loop(stop):
            from .db import SessionLocal
            from . import studio_jobs as SJ
            while not stop.wait(5):
                try:
                    with SessionLocal() as db: SJ.run_once(db, 4 if lane == "films" else 1, lane)
                except Exception: import logging; logging.getLogger("vibeloop.studio").exception("studio loop")
        return loop
    from .studio_ffmpeg import install as _ffi; _ffi()     # R142: the FFmpeg engine when STUDIO_FFMPEG points at the binary
    jobs.start("studiojobs", _studio_loop("films"), stop, leader=False); jobs.start("studiovoice", _studio_loop("voice"), stop, leader=False)      # words read aloud: a worker of their own
    def _adloc_loop(stop):
        from .db import SessionLocal
        from .ad_location import sweep
        while not stop.wait(3600):
            try:
                with SessionLocal() as db: sweep(db)
            except Exception: import logging; logging.getLogger("vibeloop").exception("ad location sweep")
    jobs.start("adlocation", _adloc_loop, stop)   # R144: old points go even for people who never come back   # R132: jobs are claimed with SKIP LOCKED   # planned chat messages: the rules are asked again at their time
    from .auto_topup import loop as autotopup_loop; jobs.start("autotopup", autotopup_loop, stop)  # R175 automatic top-up every 15 min: nothing runs while adAutoTopup is OFF or outside the sandbox
    from .shop_ads import loop as holds_loop; jobs.start("adholds", holds_loop, stop)      # a business's timed hold ends by itself (adsHold)
    from .shop_links import loop as shoplinks_loop; jobs.start("shoplinks", shoplinks_loop, stop)      # pages of other stores looked at again each day (shopLinks, OFF)
    from .addons.routes_addons_b8 import b8_loop; jobs.start("addons-b8", b8_loop, stop)       # "remind them": once, not once in every process
    from .addons.routes_addons_b15 import b15_loop; jobs.start("addons-b15", b15_loop, stop)   # wake-up calls, countdowns, old place notes
    from .colour_search import loop as colour_loop; jobs.start("postcolour", colour_loop, stop)  # G16: main colours of photo posts (features.colourSearch)
    from .campaigns import loop as campaign_loop; jobs.start("campaigns", campaign_loop, stop, leader=False)  # ADMIN-7: every campaign's row is locked while a batch goes out
    from .module_stats import loop as module_loop; jobs.start("modulestats", module_loop, stop)   # item 34: yesterday's numbers, once
    from .play_billing import loop as play_loop; jobs.start("playcheck", play_loop, stop)      # Google Play plans: renewals and returned money whose message was lost
    from .money_book import loop as moneybook_loop; jobs.start("moneybook", moneybook_loop, stop)      # bills to pay that are due soon or late (hourly)
    from .shop_pay import loop as shoppay_loop; jobs.start("shopmoney", shoppay_loop, stop)      # shop plans that end, store money that is ready (hourly)
    from .suspend_days import loop as suspend_loop; jobs.start("suspenddays", suspend_loop, stop)   # R132 screen 62
    from .account_life import loop as life_loop; jobs.start("accountlife", life_loop, stop)   # account states with an end date (vibeloop4)
    from .shop_orders import loop as shop_loop; jobs.start("shop", shop_loop, stop)   # the shop's clock: holds, unanswered orders, orders that come every week
    from .loop_release import expiry_loop; jobs.start("postexpiry", expiry_loop, stop)  # PRD-181 Drop expiry; own line so parallel PRs never collide
    from .creator_rewards import loop as rewards_loop; jobs.start("creatorrewards", rewards_loop, stop)   # REST_23 V: levels, milestones, seasons (all OFF)
    from .rji_auto import loop as rji_loop; jobs.start("rji", rji_loop, stop); from .people3d import loop as people3d_loop; jobs.start("people3d", people3d_loop, stop)      # the 3D workshop of staff (OFF, no program by default) and the rights records of what we ship
    # R192 RAJI tasks: reminders and summaries at their time (nothing runs while features.rji is OFF)

@asynccontextmanager
async def lifespan(_app):
    from . import logsafe; logsafe.install()  # redact tokens / OTPs / secrets / emails in every log line
    from .config import ENV, IS_PROD, DEMO_OTP, CORS_ORIGINS as _co
    import logging as _lg
    _lg.getLogger("vibeloop").warning("LoopVib API starting: ENV=%s demo_otp=%s cors=%s rate_limiter=%s", ENV, DEMO_OTP, "*" if "*" in _co else f"{len(_co)} origins",
                                      __import__("app.ratelimit", fromlist=["limiter"]).limiter.name)
    from .set_password import warn_at_start; warn_at_start()
    try:
        from .db import SessionLocal as _SL
        from .auth_otp import warn_no_sms_cap
        with _SL() as _db: warn_no_sms_cap(_db)      # production without a daily SMS total: a warning, the value unchanged
    except Exception: _lg.getLogger("vibeloop").exception("SMS cap check at start failed")
    from .routes_uploads import cleanup_abandoned
    n = cleanup_abandoned()  # abandoned resumable uploads (> 24 h)
    if n: import logging; logging.getLogger("vibeloop").warning("removed %d abandoned upload sessions", n)
    from .routes_app_feedback import blur_at_start; blur_at_start()
    from .server_bridge import bridge as _bridge; _bridge.start()      # several servers with a Redis of their own (SERVER_BRIDGE=1)
    import threading as _thr
    _stop = _thr.Event(); from .after_restore import when_ready; when_ready(_stop, start_loops)  # ENT-05: one leader per loop (advisory lock) + heartbeats; WORKER_MODE=off → none here
    from .route_index import warm as _warm; _warm(_app)      # before the first visitor, not by them
    # The app's own code and tables (over a million objects) never go away: the cleaner of memory needn't walk through them again at every turn.
    import gc; gc.collect(); gc.freeze(); gc.set_threshold(20_000, 20, 20)
    yield
    _stop.set()
    # Graceful shutdown (SIGTERM from gunicorn/k8s): the server has stopped accepting and drained in-flight requests by now.
    # Let queued push sends finish (bounded), then close pooled DB connections so PgBouncer/Postgres free them at once.
    import threading as _th
    from . import push as _push
    from .db import dispose_engines
    t = _th.Thread(target=_push.POOL.shutdown, kwargs={"wait": True}, daemon=True); t.start(); t.join(timeout=10)
    if t.is_alive(): _lg.getLogger("vibeloop").warning("shutdown: push queue not drained within 10 s — remaining sends dropped")
    dispose_engines()
from .config import api_docs_settings, IS_PROD as _IS_PROD
from fastapi import Depends as _Dep  # noqa: E402
from .review_account import guard as _review_guard  # noqa: E402  what Google's review account may change
from .stepup import admin_delete_guard as _del_guard  # noqa: E402  EM-02-032 step-up before any admin permanent delete
app = FastAPI(title="LoopVib API", version="1.0.0", lifespan=lifespan, dependencies=[_Dep(_review_guard), _Dep(_del_guard)], **api_docs_settings(_IS_PROD))  # DP-04: no public docs in prod
# Startup depth: FastAPI wraps the app's lifespan once more for every include_router, so 400+ routers nested ~830 frames and startup work
# overflowed Python's recursion limit (RecursionError in mapper setup). A router with no lifespan and no handlers adds nothing: keep the root one.
from fastapi.routing import _DefaultLifespan as _NoLifespan  # noqa: E402
_plain_include = app.include_router
def _no_lifespan(router) -> bool:
    """True when the router (and every router it includes) has no lifespan and no startup or shutdown handlers."""
    if router.on_startup or router.on_shutdown: return False
    lc = router.lifespan_context
    if isinstance(lc, _NoLifespan): return True
    subs = [r.original_router for r in router.routes if hasattr(r, "original_router")]
    return getattr(lc, "__name__", "") == "merged_lifespan" and bool(subs) and all(_no_lifespan(x) for x in subs)
def _include_router(router, *a, **k):
    before = app.router.lifespan_context   # what was there before this include (keeps any earlier router's real lifespan)
    _plain_include(router, *a, **k)
    if _no_lifespan(router): app.router.lifespan_context = before
app.include_router = _include_router

from sqlalchemy.exc import TimeoutError as _PoolTimeout  # noqa: E402
@app.exception_handler(_PoolTimeout)
async def _shed(_req, _exc):
    """LOAD-1: every DB connection is busy. Answer fast with 503 (the apps show "try again"; with Retry-After they would show the maintenance page) instead of
    queueing until the 30 s request cap answers 504 — under overload, throughput then stays flat instead of collapsing."""
    from fastapi.responses import JSONResponse as _J
    return _J({"detail": "Busy right now — please try again in a moment"}, status_code=503)
from sqlalchemy.exc import IntegrityError as _Integrity  # noqa: E402
@app.exception_handler(_Integrity)
async def _twice(req, exc):
    """Add-ons: a double tap makes the same row twice. The first is saved; the second gets 409 instead of 500. Anything else stays an error."""
    if getattr(exc.orig, "sqlstate", None) != "23505" or not route_path(req.scope).startswith(("/addons/", "/admin/addons/")): raise exc
    import logging; logging.getLogger("vibeloop.addons").warning("saved twice at once: %s %s %s", req.method, getattr(req.scope.get("route"), "path", "?"),
                                                        getattr(getattr(exc.orig, "diag", None), "constraint_name", None))      # often the same one: a real fault, not double taps
    from fastapi.responses import JSONResponse as _J
    return _J({"detail": "That was sent twice at once. Please check it and try again if needed."}, status_code=409)
from sqlalchemy.exc import DataError as _Data  # noqa: E402
@app.exception_handler(_Data)
async def _too_large(req, exc):
    """A number above what a table can hold, a date in the year 99999, a text longer than its column: the request is wrong, not the server. 422 with plain words, at every address at once
    (found on 26 Dec by sending hostile values to every read address). Division by zero and the like (not a refused value) stay a fault."""
    state = getattr(exc.orig, "sqlstate", None) or ""
    if not state.startswith("22") or state == "22012": raise exc
    import logging; logging.getLogger("vibeloop.input").warning("value refused by the database: %s %s %s", req.method, getattr(req.scope.get("route"), "path", "?"), state)
    from fastapi.responses import JSONResponse as _J
    return _J({"detail": "A number or a text here is too large or can’t be read. Check it and try again."}, status_code=422)
from .route_path import route_path  # noqa: E402
from .biz_access import BusinessAccessMiddleware  # noqa: E402
from .moji_text import TagClean; app.add_middleware(TagClean)   # vibeloop2 MED: stray invisible tag letters removed from JSON bodies before any route or word filter (inside the body cap)
app.add_middleware(BusinessAccessMiddleware)  # Vibe Reach §03: team roles on every /business/* request
from .flags_enforce import FeatureGateMiddleware
from .signup_id import SignupIdMiddleware, router as signup_id_router; app.add_middleware(SignupIdMiddleware); app.include_router(signup_id_router)  # R193
from .adult_posts import router as adult_posts_router; app.include_router(adult_posts_router)  # R193 (c)
from .section_age import SectionAgeMiddleware; app.add_middleware(SectionAgeMiddleware)  # R193 section ages
from .areas import AreasMiddleware, router as _areas_router; app.add_middleware(AreasMiddleware); app.include_router(_areas_router)  # step 67: a closed area is refused
app.add_middleware(FeatureGateMiddleware)  # Switchboard v2: admin kill switches for newer modules
from . import locks  # noqa: F401,E402  registers a session listener: at start, never in the middle of another thread's commit
from . import notice_grouping  # noqa: F401,E402  Quiet Stack: collapse repeat notifications (features.noticeGrouping)
app.add_middleware(SecurityMiddleware)
from .middleware import RequestContextMiddleware, JsonGZipMiddleware
from .middleware import TimeoutMiddleware
app.add_middleware(JsonGZipMiddleware)
app.add_middleware(TimeoutMiddleware)  # REQUEST_TIMEOUT_SEC; inside the request logger so 504s are logged
from .middleware import AdmissionMiddleware
from .middleware import AddressLimitMiddleware; app.add_middleware(AddressLimitMiddleware)  # R162: per-address cap, OFF until limits.perAddressPerMinute is set
app.add_middleware(AdmissionMiddleware)  # PERF-2: off unless MAX_INFLIGHT>0 (tune after the production load test)
app.add_middleware(RequestContextMiddleware)
from .api_version import ApiVersionMiddleware
from .db_held import FreeDb; app.add_middleware(FreeDb)
app.add_middleware(ApiVersionMiddleware)   # audit A: /v1/<path> = /<path> (outermost: everything inside sees the plain path)
from . import observability; observability.install(app); app.include_router(observability.router)  # ENT-2: metrics, error ring, /client-errors, alerts, optional Sentry
from .routes_media import router as media_router
app.include_router(media_router)
app.include_router(routes_identity.router)
from . import routes_topics; app.include_router(routes_topics.router)  # ONE LIST 1149 Topic Follow
from . import routes_saved_search; app.include_router(routes_saved_search.router)  # ONE LIST 923 saved searches
from . import routes_live_schedule; app.include_router(routes_live_schedule.router)  # ONE LIST 1016 scheduled live
from . import routes_chat_export; app.include_router(routes_chat_export.router)  # R21 chat PDF export
from . import auth_otp; app.include_router(auth_otp.router); from . import phone_accounts as _pa; app.include_router(_pa.router)  # #137 phone + email OTP sign-up/login
from . import routes_security, routes_trust, routes_addons
app.include_router(routes_addons.router)
import importlib as _il
for _n in range(2, 18):  # add-on batches (models register on import)
    app.include_router(_il.import_module(f".addons.routes_addons_b{_n}", __package__).router)
from .addons import addon_safety as _addon_safety  # noqa: F401,E402  R152: reports about add-ons go to the Speak Up queue
from . import report_items as _report_items  # noqa: F401,E402  Hood messages, live comments and the other add-ons
app.include_router(routes_security.router)
from . import sign_in_masters  # noqa: F401  R185 item 2: password and code sign-in masters (registered on import)
from . import google_signin; app.include_router(google_signin.router)  # #357 Sign in with Google (off until Admin → Integrations → googleSignIn)
app.include_router(routes_trust.router)
from . import hood_find; app.include_router(hood_find.router)  # before routes_chat so /towns/find beats /towns/{tid}
from . import routes_town_region; app.include_router(routes_town_region.router)  # EM-13-120 regional Hoods — before routes_chat so /towns/regional beats /towns/{tid}
app.include_router(routes_chat.router)
app.include_router(routes_config.router)
from . import location_gate as _location_gate; app.include_router(_location_gate.router)  # places: the one gate, closed
from . import ai_stop as _ai_stop; app.include_router(_ai_stop.router)  # a person's own AI switch
from . import feature_registry as _feature_registry; app.include_router(_feature_registry.router); from . import feature_center as _fc; app.include_router(_fc.router)  # §04 feature registry + rollouts
from . import person_billing as _person_billing; app.include_router(_person_billing.router)  # R67 one person's billing for staff (OFF)
from . import settings_health as _settings_health; app.include_router(_settings_health.router)  # R67 settings health (OFF)
from . import models_engines as _models_engines; app.include_router(_models_engines.router)
from . import catering_talk as _catering_talk; app.include_router(_catering_talk.router)  # 28 Dec: catering booking chat, tickets, notices (OFF under catering)  # 27 Dec: Models and engines page, read-only, free only
from . import ads_suggestions as _ads_sugg; app.include_router(_ads_sugg.router)  # R71 Ads Manager suggestions (OFF)
from . import gst_series as _gst_series; app.include_router(_gst_series.router)  # R82 GST number series (OFF)
from . import ads_goals as _ads_goals; app.include_router(_ads_goals.router)  # R90 goals, results, packages, archive (before /business/campaigns/{cid})
from . import ads_quote as _ads_quote; app.include_router(_ads_quote.router)  # R67 campaign quote (before /business/campaigns/{cid})
from . import smart_filters as _smart_filters; app.include_router(_smart_filters.router)  # R50 smart filters (OFF)
from . import learn_centre as _learn_centre; app.include_router(_learn_centre.router)  # R62 sections + guides (OFF)
from . import r78_rewards as _r78; app.include_router(_r78.router)  # R78 rewards engine + winner details (all OFF)
from . import internships as _intern; app.include_router(_intern.router); app.include_router(_intern.staff); app.include_router(_intern.public)  # R78 internship programme (features.internships, OFF)
from . import academy as _acad; app.include_router(_acad.router)  # R90 Admin Academy: lessons, checks, progress, mandatory per role
from . import key_rotation as _key_rotation; app.include_router(_key_rotation.router)  # R97 master-key rotation: owner re-encrypt job
from . import pii as _pii; app.include_router(_pii.router)  # R113 email/phone encrypted at rest + blind index (features.piiEncrypted OFF)
from . import web_properties as _web_properties; app.include_router(_web_properties.router)  # §12 website switches (webapp / landing / ads portal)
from . import routes_catalog10k; app.include_router(routes_catalog10k.router)  # CAT10K: 10,000-entry catalogue switches
from . import focus_modes; app.include_router(focus_modes.router)  # CAT10K M025 focus modes
from . import comment_review; app.include_router(comment_review.router)  # comments that wait for the author (features.commentFilters)
from . import planner; app.include_router(planner.router)  # CAT10K M035 calendar, M036 tasks, M038 timers
from . import notes as _notes; app.include_router(_notes.router)  # CAT10K M037 notes
from . import storage_tools; app.include_router(storage_tools.router)  # CAT10K M023 storage tools
from . import notif_rules; app.include_router(notif_rules.router)  # CAT10K M024 notification rules
from . import privacy_rules; app.include_router(privacy_rules.router)  # CAT10K M026 privacy exceptions
from . import vibe_rooms; app.include_router(vibe_rooms.router)  # R167.14 themed rooms over the existing rooms (vibeRooms OFF)
from . import experiments; app.include_router(experiments.router)
from . import growth_metrics; app.include_router(growth_metrics.router)  # L282/L1499 churn, win-back size, ARPU (staff analytics)  # L274 experiments with holdouts on the existing rollouts
from . import search_categories; app.include_router(search_categories.router)  # top categories in the one search (searchCategories OFF)
from . import search_all; app.include_router(search_all.router)  # R165 one search over every category (unifiedSearch OFF)
from . import audience_hours; app.include_router(audience_hours.router)  # L1055 audience active hours for creators (audienceHours OFF)
from . import group_tools; app.include_router(group_tools.router)  # CAT10K M029 groups + M030 moderation
from . import group_threads; app.include_router(group_threads.router)  # R164 threads + topics (groupThreads, groupTopics OFF)
from . import models_conv_members, conv_members  # noqa: F401  R164 members table: mirror of Conv.members (membersTable OFF)
app.include_router(conv_members.router)
from . import group_stage; app.include_router(group_stage.router)  # R164 voice rooms + stage (voiceRooms, groupStage OFF)
from . import group_boost; app.include_router(group_boost.router)  # R164 boosts + nicknames (groupBoost, groupNicknames OFF)
from . import group_bots; app.include_router(group_bots.router)  # R164 bots through our own API (groupBots OFF)
from . import group_roles; app.include_router(group_roles.router)  # R164 group roles + automod (groupRoles, groupAutomod OFF)
from . import brand_figures as _brand_figures; app.include_router(_brand_figures.router)  # what staff type about our own apps (brandFigures, OFF)
from . import institutions as _institutions; app.include_router(_institutions.router)  # colleges and training places (institutions, OFF)
from . import employees as _employees; app.include_router(_employees.router)  # the people who work for our brands (employees, OFF)
from . import brand_campaigns as _campaigns; app.include_router(_campaigns.router)  # creator campaigns (brandCampaigns, OFF); before marketplace's /briefs/{bid}
from . import routes_money, routes_store, routes_ads, routes_integrations, billing_rules
for _r in (routes_money, routes_store, routes_ads, routes_integrations, billing_rules): app.include_router(_r.router)
from . import integration_health as _intg_health; app.include_router(_intg_health.router)  # provider health + key-age reminders (integrationHealth, OFF)
from . import loop_invites as _loop_invites; app.include_router(_loop_invites.router)  # Loop invite codes
from . import multi_identity as _multi_identity; app.include_router(_multi_identity.router)  # L1179 Multi Identity (multiIdentity OFF)
from . import town_board as _town_board; app.include_router(_town_board.router)  # L1025 Tribe Board (townBoard OFF)
from . import comment_group as _comment_group; app.include_router(_comment_group.router)  # L1566 comment thread -> Hush group (commentToGroup OFF)
from . import private_links as _private_links; app.include_router(_private_links.router)  # L744 private share links (privateShareLinks OFF)
from . import town_polls as _town_polls; app.include_router(_town_polls.router)  # L1330 Tribe Polls (townPolls OFF)
from . import community_spark as _community_spark; app.include_router(_community_spark.router)  # Community Spark: one question a day or week in a local group (communitySpark OFF)
from . import town_media as _town_media; app.include_router(_town_media.router)  # L120 Town cover + media tab (townMedia OFF)
from . import town_files as _town_files; app.include_router(_town_files.router)  # L1246 Town file library (townFiles OFF)
from . import language_pulse as _language_pulse; app.include_router(_language_pulse.router)  # L1151 Language Pulse (languagePulse OFF)
from . import namma_voice as _namma_voice; app.include_router(_namma_voice.router)  # L992 Namma Voice (nammaVoice OFF)
from . import campus_buzz as _campus_buzz; app.include_router(_campus_buzz.router)  # L997 Campus Buzz (campusBuzz OFF)
from . import match_vibes as _match_vibes; app.include_router(_match_vibes.router)  # L998 Match Vibes (matchVibes OFF)
from . import hook_templates as _hook_templates; app.include_router(_hook_templates.router)  # L1101 3-second hooks for Flicks (hookTemplates OFF)
from . import adult as _adult_mod; app.include_router(_adult_mod.router)  # date of birth, known adults
from . import private_chats; app.include_router(private_chats.router)  # CAT10K M028 private chats (LOST restack)
from . import friend_codes; app.include_router(friend_codes.router)  # R164 L1181 Friend Code (features.friendCode OFF)
from . import flick_template; app.include_router(flick_template.router)  # R171 Flicks template + Glow switches (all OFF)
from . import vibe_circle; app.include_router(vibe_circle.router)  # R167.5 VibeCircle (features.vibeCircle OFF)
from . import vibe_link; app.include_router(vibe_link.router)  # R167.13 VibeLink (features.vibeLink OFF)
from . import settings_registry; app.include_router(settings_registry.router)  # R168 VibeControl home + settings registry (features.vibeControl OFF)
from . import profile_parts; app.include_router(profile_parts.router)  # what others see of a person, and how they are found (all OFF)
from . import invite_links; app.include_router(invite_links.router)  # L281 invite attribution (features.inviteAttribution OFF)
from . import push_lang  # noqa: F401  L305 pushes in the person's reviewed language (features.pushInLanguage OFF)
from . import hush_business; app.include_router(hush_business.router)  # R169 Hush Business (features.hushBusiness OFF)
from . import routes_profile, routes_uploads, routes_promos, routes_micro, routes_feed
for _r in (routes_profile, routes_uploads, routes_promos, routes_micro, routes_feed): app.include_router(_r.router)
from . import routes_pages, routes_reviews, routes_speakup
for _r in (routes_pages, routes_reviews, routes_speakup): app.include_router(_r.router)
from . import session_end  # noqa: F401,E402  its commit listeners must be there before any request: adding one while another thread commits breaks that commit
from . import v2common, realtime, push, security_push, vault_privacy, calls, routes_v6  # noqa: F401  v6 realtime parity; vault_privacy is imported for its before_flush listener (it keeps vault names out of notices)
for _r in (realtime, push, calls, routes_v6): app.include_router(_r.router)
from . import routes_hush_settings; app.include_router(routes_hush_settings.router)  # Hush Control Room
from . import captions; app.include_router(captions.router)  # #98 auto captions (whisper.cpp, self-hosted)
from . import routes_onboarding; app.include_router(routes_onboarding.router)  # Onboarding v2: Vibe Quiz, interests, privacy presets, follow suggestions
from . import routes_archive; app.include_router(routes_archive.router)  # EM-13-022 post archive
from . import cutroom; app.include_router(cutroom.router)  # #49 Cutroom: join several clips into one MP4
from . import routes_collab; app.include_router(routes_collab.router)  # EM-13-111 collab requests
from . import routes_groups; app.include_router(routes_groups.router)  # HGV2-08 one group model: settings, roles, add/remove/leave, linked community
from . import routes_chat2; app.include_router(routes_chat2.router)  # V7-CHAT: delete for me, per-chat media/files/links
from . import routes_posts_edit; app.include_router(routes_posts_edit.router)  # V7: edit own posts (caption, media replace/reorder/delete)
from . import post_versions; app.include_router(post_versions.router)  # R187 §19: versioned media replace (features.postVersions, OFF)
from . import story_downloads; app.include_router(story_downloads.router)  # R187 §20: download your own Blink (mediaDownloads + storiesDownloads)
from . import routes_bi; app.include_router(routes_bi.router)  # Mission Control: business intelligence
from . import routes_finance; app.include_router(routes_finance.router)  # Mission Control: Financial control centre
from . import routes_drafts; app.include_router(routes_drafts.router)  # Draftbox: server-synced drafts (features.drafts)
from . import routes_social2; app.include_router(routes_social2.router)
from . import routes_signature; app.include_router(routes_signature.router)
from . import routes_render; app.include_router(routes_render.router)  # video render queue  # Blink Chains, Canvas, Watch-party, Personas  # comments v2, Mood viewers, notices v2, Hood kick/ban
from . import routes_duet; app.include_router(routes_duet.router)  # EM-13-052 duets (side-by-side remix)
from . import routes_app_family; app.include_router(routes_app_family.router)  # Our apps section (NXA Ride…) + LoopVib update info
from . import routes_staff_build; app.include_router(routes_staff_build.router)  # 26 Dec: staff-only build line
from .perms import perm, STAFF_ROLES, EDITABLE_ROLES
STAFF = ("owner",)  # kept for old imports; admin routes use perm()

@app.get("/health")
@app.get("/health/live")
def health():
    """Liveness: the process is up and serving. No dependencies — a DB outage must not get healthy pods killed."""
    from .config import IS_PROD
    return {"ok": True, "version": app.version, "environment": "live" if IS_PROD else "test"}

@app.get("/health/ready")
def health_ready():
    """Readiness: DB reachable (and Redis when configured). 503 → load balancer stops routing here."""
    from fastapi.responses import JSONResponse
    from .db import SessionLocal
    from .ratelimit import limiter
    out = {"ok": True, "db": "up", "rateLimiter": limiter.name, "version": app.version}
    db = SessionLocal()
    try: db.execute(select(1))
    except Exception: out.update(ok=False, db="down")
    finally: db.close()
    from .config import REDIS_URL
    if REDIS_URL:  # shared limiter, realtime fan-out/presence and config cache all depend on it
        from .cache import cache
        # Redis down is *degraded*, not unready: every Redis user fails open (limiter allows, fan-out delivers locally,
        # cache computes). Failing readiness here would pull every replica out of the LB at once — a total outage.
        try: cache.ping(); out["redis"] = "up"
        except Exception: out.update(redis="down", degraded=True)
    return JSONResponse(out, status_code=200 if out["ok"] else 503)

# ---------- auth ----------
class SignUp(BaseModel):
    email: str = Field(max_length=200); password: str = Field(max_length=200); name: str = Field(max_length=60); handle: str = Field(max_length=21)
    birthDate: str | None = Field(default=None, max_length=10)
    bot: dict | None = None; website: str | None = Field(default=None, max_length=200)   # sign-up bot check (botcheck.py)
class SignIn(BaseModel): email: str = Field(min_length=1, max_length=200); password: str = Field(min_length=1, max_length=200)
@app.post("/auth/signup")
def signup(b: SignUp, req: Request, db: Session = Depends(get_db)):
    from .first_release import old_sign_up_closed; old_sign_up_closed()
    from .botcheck import check as bot_check
    bot_check(db, req, b.bot, b.website, b.email)
    if err := password_ok(b.password): raise HTTPException(400, err)
    h = b.handle if b.handle.startswith("@") else "@" + b.handle
    from . import signup_proof as SP
    enforce("register", b.email.strip().lower()[:200], ip=client_ip(req))   # the answer below says whether a password fits an unfinished account: no faster than anybody may sign up
    if len(SP.accounts(db, b.email)) >= 20 or db.scalar(select(M.User.id).where(M.User.handle == h).limit(1)) or SP.theirs(db, b.email) or any(verify_password(b.password, a.password_hash) for a in SP.accounts(db, b.email)): raise HTTPException(409, "Email or handle already taken")  # an unfinished one of somebody else doesn't stand in the way
    from .new_accounts import apply_defaults, may_sign_up
    from .routes_trust import apply_age
    age = may_sign_up(db, b.birthDate)
    u = M.User(email=b.email.lower(), handle=h, name=b.name, password_hash=hash_password(b.password), role="creator", profile={}, settings={})
    apply_age(db, u, b.birthDate, age); apply_defaults(db, u)
    from .signup_id import mark_new; mark_new(db, u)   # R193
    db.add(u); db.flush(); __import__("app.join_fee", fromlist=["x"]).mark_new(db, u, req.headers.get("x-app-channel")); SP.remember(db, u, req); audit(db, u.handle, "auth.signup")      # which phone began it (Google asks)
    from . import ai_signup; ai_signup.assess(db, u)   # R71: staff review list only (features.ai_signup OFF); never blocks
    from .routes_security import start_session
    tok = start_session(db, u, req, "sign-up", proved=True)
    from .refresh_tokens import end_code, issue, sid_of
    rt = issue(db, u, sid_of(tok), auth_of(tok)); db.commit()
    return {"token": tok, "refreshToken": rt, "endCode": end_code(db, sid_of(tok)), "user": user_admin_json(u)}
@app.post("/auth/login")
def login(b: SignIn, req: Request, db: Session = Depends(get_db)):
    ident = b.email.strip().lower()[:200]
    from . import ato
    from .ratelimit import client_ip
    if ident.startswith("@"): ident = "@" + bare_handle(ident)      # "@@riya" is the same account: one count for all spellings, here and in ato
    ip = client_ip(req); enforce("login", ident, ip=ip)
    if ato.blocked(db, ident, ip):   # EM-20-018: paused after distributed guessing / stuffing — same answer either way
        raise HTTPException(429, "Too many sign-in attempts — use a sign-in code instead, or try again later", headers={"Retry-After": str(ato.LOCK_MIN * 60)})
    from .security import RETIRED_SIGN_IN, retired
    if retired(b.password): raise HTTPException(403, RETIRED_SIGN_IN)      # before any account is looked up: the answer is the same whether there is one or not
    q = select(M.User).where(M.User.handle == "@" + bare_handle(ident)) if ident.startswith("@") else select(M.User).where(__import__("app.pii", fromlist=["email_is"]).email_is(db, ident)).order_by(M.User.created_at)
    cands = db.scalars(q).all()
    u = next((x for x in cands if verify_password(b.password, x.password_hash)), None)  # email may hold up to 5 accounts
    from .sign_in_masters import password_off
    if u and password_off(db, u): raise HTTPException(403, "Password sign-in is switched off right now")      # R185 item 2: after the password is checked
    if not u:
        from .security import NO_PASSWORD
        if not any((x.password_hash or "").startswith("pbkdf2$") for x in cands): verify_password(b.password, NO_PASSWORD)   # how long "wrong" takes doesn't say whether there is an account
        ato.failed(db, ident, ip, cands)
        raise HTTPException(401, "Wrong email or password")
    ato.succeeded(db, u, ident, req)
    from .security import hash_password, old_hash
    if old_hash(u.password_hash): u.password_hash = hash_password(b.password)      # made stronger; saved with the audit line below
    from .routes_deactivate import refused
    if refused(u): raise HTTPException(403, "Account suspended")   # a self-deactivated account comes back on sign-in
    audit(db, u.handle, "auth.login")
    from .routes_security import sign_in_or_challenge
    return sign_in_or_challenge(db, u, req, "password", {"user": user_admin_json(u)}, proved=True)
@app.get("/me")
def me(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .enterprise_sso import only_name
    return only_name(user_admin_json(u)) if str(db.info.get("vl_sid") or "").startswith("sesco_") else user_admin_json(u)

# ---------- bootstrap: everything the app needs, in client shapes ----------
def edges(db, u, kind, limit: int = 1000): return [t for t in db.scalars(select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == kind).order_by(M.Edge.at.desc()).limit(limit))]
def _lives_for(db: Session, u: M.User, hide: set, n: int) -> list[dict]:
    """Live Lane on bootstrap: only upcoming or running lives, never a blocked person's (either way, `hide` = blocked_ids) and
    a followers-only live only for its followers (the rule of routes_live._may_watch). Was: every row of every status (vibeloop4)."""
    soon = M.now_ms() - 15 * 60_000
    follows = select(M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind == "follow")
    q = select(M.LiveEvent).where(M.LiveEvent.status.in_(("scheduled", "live")), M.LiveEvent.audience != "hood", (M.LiveEvent.status == "live") | (M.LiveEvent.at > soon),
                                  (M.LiveEvent.audience != "followers") | (M.LiveEvent.author_id == u.id) | M.LiveEvent.author_id.in_(follows))   # in SQL, so the list is never short
    from .leaving import blocked_sql
    q = q.where(blocked_sql(M.LiveEvent.author_id, u.id)) if hasattr(hide, "load") else (q.where(M.LiveEvent.author_id.not_in(hide)) if hide else q)
    from .leaving import away_sql, not_suspended
    q = q.where(away_sql(M.LiveEvent.author_id, u.id))        # leaving and deactivated hosts too, inside the query
    q = q.where(not_suspended(M.LiveEvent.author_id))   # a suspended person's live isn't listed (39)
    return [{"id": v.id, "by": v.author_id, "title": v.title, "at": v.at, "hue": v.hue} for v in db.scalars(q.order_by(M.LiveEvent.at).limit(n))]

def _my_edges(db: Session, u: M.User) -> dict:
    """PERF-2: all of this user's edges in one query, newest first, max 1000 per kind."""
    _ek = {}
    for kind, target in db.execute(select(M.Edge.kind, M.Edge.target).where(M.Edge.user_id == u.id, M.Edge.kind.in_(("block", "follow", "save", "join", "restrict", "remind")))
                                   .order_by(M.Edge.at.desc())):
        lst = _ek.setdefault(kind, [])
        if len(lst) < 1000: lst.append(target)
    return _ek


def _feed_and_blinks(db: Session, u: M.User, N: int, hide, follows: list) -> tuple:
    """The newest Drops this person may see, and their Blink tray in its order, with what the tray shows beside each Blink.
    The filters run in the same order as before (complexity backlog split, no change in behaviour)."""
    from .leaving import blocked_sql
    from .routes_feed import can_see, my_circles
    circles = my_circles(db, u)
    from .routes_v6 import hidden_private, view_counts
    hid = hidden_private(db, u)
    _all = db.scalars(select(M.Post).where(M.Post.hidden == False, M.Post.publish_at.is_(None)).order_by(M.Post.at.desc()).limit(N)).all(); hid.load(p.author_id for p in _all); hide.load(p.author_id for p in _all)  # noqa: E712
    posts = [p for p in _all if p.author_id not in hide and can_see(db, p, u, circles, hid)]
    sparks = [s for s in db.scalars(select(M.Spark).where(or_(and_(M.Spark.expires_at == None, M.Spark.at > M.now_ms() - 86_400_000), M.Spark.expires_at > M.now_ms()), blocked_sql(M.Spark.author_id, u.id)).order_by(M.Spark.at.desc()).limit(N)) if (s.expires_at or s.at + 86_400_000) > M.now_ms()]  # noqa: E711
    from .content_prefs import active as _prefs, muted_author as _muted  # FSI-3: Blinks muted (stories/all) or hidden stay out
    _cp = _prefs(db, u, "glow")
    posts = [p for p in posts if not __import__("app.content_prefs", fromlist=["post_blocked"]).post_blocked(_cp, p)]
    from .blink_rule import Viewer
    _v = Viewer(db, u, circles, set(follows) if len(follows) < 1000 else None); _v.load(s.author_id for s in sparks)
    sparks = [s for s in sparks if _v.in_tray(s)]   # blocks, close friends, private accounts, removed people, muted and hidden: one rule
    from .reposts import drop_orphans; sparks = drop_orphans(db, u, sparks)   # a repost Blink never stays without its original (R187 s21)
    from .stories_recs import tray_filter
    sparks = tray_filter(db, u, sparks, hid, _v.follows)  # FSI-7: order: own, unseen from people you follow, seen, others (its close/private filter is the same rule again)
    from . import blink_order; sparks = blink_order.tray(db, u, sparks, _v)      # people you know first (OFF: as it was)
    from . import spark_boost as SB
    sparks, boosted = SB.blink_tray(db, u, sparks, hide)  # Spark Boost: labelled boosted Blinks first (capped)
    from .blink_rule import chosen as _chosen  # EM-13-072: the people the author chose (custom / hidden from); boosted Blinks are for everyone anyway
    sparks = [s for s in sparks if s.author_id == u.id or _chosen(s, u.id)]
    vc = view_counts(db, [s.id for s in sparks if s.author_id == u.id])
    _looks = look_recipe.blinks(db, u, sparks); _limits = blink_limits.tray(db, u, sparks)
    return posts, sparks, boosted, vc, _looks, _limits


def _creators(db: Session, u: M.User, N: int) -> tuple:
    from .follower_counts import counts
    from .leaving import away_sql, blocked_sql
    others = db.scalars(select(M.User).where(M.User.id != u.id, M.User.role == "creator", M.User.suspended == False, blocked_sql(M.User.id, u.id), away_sql(M.User.id, u.id)).order_by(M.User.created_at, M.User.id).limit(N)).all()  # noqa: E712
    fol = counts(db, [o.id for o in others]) if others else {}
    from .v2common import photo_friends
    _pf = photo_friends(db, others)  # friends-only Hush photos: one query for the whole list, none when not needed
    return others, fol, _pf, [creator_json(o, fol.get(o.id, 0), _pf) for o in others]      # built here, beside the away and blocked filters that chose them


def _spark_json(db: Session, s, u: M.User, _sa: dict, vc: dict, boosted: dict, _looks: dict, _limits: dict, SB) -> dict:
    from .routes_media import blink_url as _blink_url
    return {"id": s.id, "by": "me" if s.author_id == u.id else s.author_id, "hue": s.hue, "text": s.text, "poll": s.poll, "close": s.close, "at": s.at, "lens": s.lens, "mediaUrl": _blink_url(s), "place": _safe_place(s.place), "expiresAt": s.expires_at or s.at + 86_400_000, "chainId": s.chain_id, "chainOpen": bool(s.chain_open),
                        "authors": {s.author_id: _sa[s.author_id]} if s.author_id != u.id and s.author_id in _sa else {},
                        **({"viewCount": vc.get(s.id, 0)} if s.author_id == u.id else {}), "view": {k: x for k in [s.media_url] if k and _blink_url(s) == k and (x := __import__("app.media_scope", fromlist=["viewer_links"]).viewer_links(db, k, u.id)) != k}, **(SB.label(boosted[s.id], u, "blink", SB.by_seen(db, u)) if s.id in boosted else {"suggested": True} if getattr(s, "suggested", False) else {}), **_looks.get(s.id, {}), **_limits.get(s.id, {})}

from . import plain_json as _plain  # noqa: E402
@_plain.get(app, "/bootstrap")
def bootstrap(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    # Every sub-list is bounded (PAGE_MAX); full histories are paged by their own endpoints (/feed, /me/likes, /conv …).
    N = PAGE_MAX
    loops = db.scalars(select(M.Loop).where(M.Loop.owner_id == u.id).order_by(M.Loop.opened_at.desc()).limit(N)).all()
    if len(loops) < N:      # 27 Dec: the Loops the person joined come after their own; before, a member could reach a Loop only by its invite link
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import JSONB
        from .routes_loop_extras import inside
        joined = db.scalars(select(M.Loop).where(M.Loop.owner_id != u.id, cast(M.Loop.members, JSONB).contains([{"id": u.id}])).order_by(M.Loop.opened_at.desc()).limit(N - len(loops))).all()
        loops += [l for l in joined if inside(db, l, u.id)]
    # PERF-2: all of this user's edges in one query (was one query per kind), newest first, max 1000 per kind
    _ek = _my_edges(db, u)
    E = lambda kind: list(_ek.get(kind, []))
    from .leaving import Blocked
    hide = Blocked(db, u.id)     # blocked_ids() asked about the people in hand (scale: no platform-wide set)
    posts, sparks, boosted, vc, _looks, _limits = _feed_and_blinks(db, u, N, hide, E("follow"))
    from . import spark_boost as SB
    others, fol, _pf, creators = _creators(db, u, N)
    chats = db.scalars(select(M.Chat).where(M.has_member(M.Chat.members, u.id)).limit(N)).all()
    my_reacts = {r.post_id: r.key for r in db.scalars(select(M.PostReaction).where(M.PostReaction.user_id == u.id, M.PostReaction.post_id.in_([p.id for p in posts])))} if posts else {}
    pub = db.scalars(select(M.Publish).join(M.Loop).where(M.Loop.owner_id == u.id).order_by(M.Publish.at.desc()).limit(N)).all()
    from .private_account import for_app as privacy_for_app
    from .routes_duet import duets_allowed
    from . import notify_look as NL; _why = NL.why_on(db, u)
    soc = u.social or {}
    # PERF-2: reactions for all loops and the newest 100 messages of every chat, each in one query (was one per item)
    _rs = {}; from .leaving import Leaving as _Lv; _left = _Lv(db)
    if loops:
        for r in db.scalars(select(M.Reaction).where(M.Reaction.loop_id.in_([l.id for l in loops])).order_by(M.Reaction.at)): _rs.setdefault(r.loop_id, []).append(r)
        from .routes_loop_extras import live_members
        _left.load([m["id"] for l in loops for m in live_members(l)] + [r.member_id for rs in _rs.values() for r in rs])      # all Loops at once: loop_json asked the database once for each
    _asked_ids = {s.author_id for s in sparks} | {p.author_id for p in posts}; _sa = authors_for(db, _asked_ids, u, _left)      # Blink and post authors in one query
    _files = __import__("app.media_scope", fromlist=["held"]).held(db, [s.media_url for s in sparks])      # kept in a name until the answer is made
    _cm = {}
    if chats:
        rn = func.row_number().over(partition_by=M.Message.chat_id, order_by=M.Message.at.desc()).label("rn")
        sub = select(M.Message.id, rn).where(M.Message.chat_id.in_([c.id for c in chats])).subquery()
        for m in db.scalars(select(M.Message).join(sub, sub.c.id == M.Message.id).where(sub.c.rn <= 100).order_by(M.Message.at)): _cm.setdefault(m.chat_id, []).append(m)
    _rc = __import__("app.reposts", fromlist=["repost_cards"]).repost_cards(db, u, sparks)   # R187 s21 (blinkReposts, OFF: empty)
    _cl = __import__("app.reposts", fromlist=["card_links"]).card_links(db, sparks)   # post cards: the post a tap opens
    _no = __import__("app.adult_posts", fromlist=["hidden_for"]).hidden_for(db, u, [q.id for q in posts])   # R193 18+ block: asked once for the page, not once for each post in it
    return {
        "user": {"id": u.id, "name": u.name, "handle": u.handle, "role": u.role},
        "loops": [{**loop_json(db, l, _rs.get(l.id, []), _left, viewer=u.id), **({} if l.owner_id == u.id else NOT_FOR_MEMBERS)} for l in loops],
        "txns": [{"id": t.id, "kind": t.kind, "from": t.from_name, "gross": t.gross, "fee": t.fee, "at": t.at, "demo": t.demo} for t in db.scalars(select(M.Txn).where(M.Txn.creator_id == u.id).order_by(M.Txn.at.desc()).limit(N))],
        "payouts": __import__("app.payout_tax", fromlist=["listed"]).listed(db, db.scalars(select(M.Payout).where(M.Payout.creator_id == u.id).order_by(M.Payout.at.desc()).limit(N))),
        "notices": [{"id": n.id, "module": n.module or "social", "kind": n.kind, "title": n.title, "body": n.body, "at": n.at, "read": n.read, "route": n.route, "params": v2common.shown_params(n)} | ({"why": NL.why_of(n)} if _why else {}) for n in db.scalars(select(M.Notice).where(M.Notice.user_id == u.id).order_by(M.Notice.at.desc(), M.Notice.id.desc()).limit(100))],
        "audit": [{"id": str(a.id), "at": a.at, "actor": a.actor, "action": a.action, "detail": a.detail} for a in db.scalars(select(M.Audit).where(M.Audit.actor == u.handle).order_by(M.Audit.id.desc()).limit(50))],
        "assets": [{"id": a.id, "title": a.title, "kind": a.kind, "hue": a.hue, "synthetic": a.synthetic, "coreIdentity": a.core_identity, "versions": a.versions} for a in db.scalars(select(M.Asset).where(M.Asset.owner_id == u.id).limit(N))],
        "insights": [{"id": i.id, "text": i.text, "source": i.source, "corrected": i.corrected, "note": i.note} for i in db.scalars(select(M.Insight).where(M.Insight.owner_id == u.id).limit(N))],
        "published": [{"loopId": p.loop_id, "at": p.at, "visibility": p.visibility, "approver": p.approver, "tokenId": p.token_id} for p in pub],
        "settings": public_settings(u.settings), "duetsAllowed": duets_allowed(u),   # as the server acts on it; settings.allowDuets is only what was chosen
        "social": {
            "creators": __import__("app.trust", fromlist=["add_seals"]).add_seals(db, creators, "glow"),
            "posts": posts_json(db, [p for p in posts if p.id not in _no], u, (_sa, _asked_ids)),   # Drift uses these
            "sparks": [{**_spark_json(db, s, u, _sa, vc, boosted, _looks, _limits, SB), **({"repost": _rc[s.id]} if s.id in _rc else {}), **({"card": _cl[s.id]} if s.id in _cl else {})} for s in sparks],   # R187 s21: a repost carries its original to draw
            "chats": [chat_json(db, c, u, _cm.get(c.id, [])) for c in chats],
            "tribes": [{"id": t.id, "name": t.name, "kind": t.kind, "members": t.members, "hue": t.hue, "desc": t.desc} for t in db.scalars(select(M.Tribe).limit(N))],
            "lives": _lives_for(db, u, hide, N),
            "following": E("follow"), "saved": E("save"), "joined": E("join"), "blocked": E("block"),
            "restricted": E("restrict"), "reminders": E("remind"), "myReacts": my_reacts,
            "privacy": privacy_for_app(u), "reactionPack": soc.get("reactionPack"), "lessons": soc.get("lessons", []), "profileMood": soc.get("profileMood"), "bio": u.bio,
        },
        "platformFee": PLATFORM_FEE,
    }

# ---------- loops ----------
def own_loop(db, u, loop_id) -> M.Loop:
    l = db.get(M.Loop, loop_id)
    if not l or l.owner_id != u.id: raise HTTPException(404, "Loop not found")
    return l
class LoopIn(BaseModel): id: str | None = Field(default=None, pattern=r'^[\w-]{3,40}$'); title: str = Field(min_length=3, max_length=200); template: str = Field(max_length=60); sizeLimit: int = 20; minScore: int = Field(default=70, ge=0, le=100); paidOnly: bool = False; draft: dict
def paid_loops_on(db: Session, u: M.User):
    from .realtime import feature
    if not feature(db, u, "paidLoops"): raise HTTPException(403, "Paid-only Loops are turned off right now")
@app.post("/loops")
def create_loop(b: LoopIn, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    small_dict(b.draft, "draft")
    if b.paidOnly: paid_loops_on(db, u)
    if b.id and db.get(M.Loop, b.id): raise HTTPException(409, "Loop id exists")
    l = M.Loop(id=b.id or M.nid("loop"), owner_id=u.id, title=b.title, template=b.template, size_limit=max(8, min(50, b.sizeLimit)), min_score=b.minScore, paid_only=b.paidOnly,
               drafts=[{**b.draft, "version": "A"}], members=[],   # nobody is a member without having joined
               dna={"mood": "New", "energy": 50, "depth": 50, "pace": 50})
    db.add(l); db.flush(); audit(db, u.handle, "loop.create", b.title); db.commit()
    return loop_json(db, l, viewer=u.id)
NOT_FOR_MEMBERS = {"invite": None, "notes": [], "failReason": None}   # the code is the creator's to give, the notes are what they keep for themselves
@app.get("/loops/{loop_id}")
def get_loop(loop_id: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = db.get(M.Loop, loop_id)
    from .routes_loop_extras import inside
    if not l or (l.owner_id != u.id and not inside(db, l, u.id)): raise HTTPException(404, "Loop not found")
    d = loop_json(db, l, viewer=u.id); return d if l.owner_id == u.id else {**d, **NOT_FOR_MEMBERS}
class LoopPatch(BaseModel): status: str | None = Field(default=None, max_length=20); failReason: str | None = Field(default=None, max_length=1000); silent: bool | None = None; paidOnly: bool | None = None; note: str | None = Field(default=None, max_length=1000); versionB: dict | None = None
@app.patch("/loops/{loop_id}")
def patch_loop(loop_id: str, b: LoopPatch, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    l = own_loop(db, u, loop_id)
    if b.versionB: small_dict(b.versionB, "versionB")
    if b.status:
        if b.status not in ("testing", "locked", "archived"): raise HTTPException(400, "Use the release gate to publish")
        l.status = b.status; audit(db, u.handle, f"loop.{b.status}", l.id)
        if b.status == "archived":
            from .loop_learning import on_archive; on_archive(db, u, l)      # L1613 (features.learningArchive, OFF): a failed Loop goes into the owner's private memory
    if b.failReason is not None: l.fail_reason = b.failReason
    if b.silent is not None: l.silent = b.silent
    if b.paidOnly is not None:
        if b.paidOnly and not l.paid_only: paid_loops_on(db, u)   # one that is paid-only already may say so again, or stop being it
        l.paid_only = b.paidOnly
    if b.note: l.notes = [b.note, *l.notes][:100]
    if b.versionB and len(l.drafts) < 2: l.drafts = [*l.drafts, {**b.versionB, "version": "B"}]
    db.commit(); return loop_json(db, l, viewer=u.id)
@app.post("/loops/{loop_id}/invite")
def invite(loop_id: str, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    from .loop_invites import make
    from .routes_loop_extras import lock_loop
    l = lock_loop(db, own_loop(db, u, loop_id))
    inv = make(db, l); audit(db, u.handle, "loop.invite", l.id); db.commit(); return inv
@app.post("/loops/{loop_id}/clone")
def clone(loop_id: str, b: dict | None = None, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    l = own_loop(db, u, loop_id)
    cid = (b or {}).get("id")   # optional client id (offline outbox): same rules as LoopIn.id, and never someone else's
    if cid is not None and (not isinstance(cid, str) or not re.fullmatch(r"[\w-]{3,40}", cid)): raise HTTPException(422, "Bad loop id")
    if cid and db.get(M.Loop, cid): raise HTTPException(409, "Loop id exists")
    c = M.Loop(id=cid or M.nid("loop"), owner_id=u.id, title=l.title + " (clone)", template=l.template, size_limit=l.size_limit, min_score=l.min_score, drafts=l.drafts, members=[], dna=l.dna, notes=l.notes)   # they joined the other one, not this
    db.add(c); db.flush(); audit(db, u.handle, "loop.clone", l.id); db.commit(); return loop_json(db, c, viewer=u.id)
class ReactIn(BaseModel): memberId: str | None = Field(default=None, max_length=40); version: str = Field(max_length=1); kind: str = Field(max_length=10); text: str = Field(default="", max_length=500); anonymous: bool = False
@app.post("/loops/{loop_id}/reactions")
def react(loop_id: str, b: ReactIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    l = db.get(M.Loop, loop_id)
    if not l: raise HTTPException(404, "Loop not found")
    from .routes_loop_extras import inside
    # Only oneself: the score opens the public release, so nobody, the creator least of all, records somebody else's reaction.
    if not inside(db, l, u.id): raise HTTPException(403, "Only Loop members can react, each for themselves")
    if b.memberId is not None and b.memberId != u.id: raise HTTPException(403, "You can only react for yourself")
    if u.id == l.owner_id: raise HTTPException(403, "The creator of a Loop doesn't react to it")
    member = u.id
    if l.status != "testing": raise HTTPException(409, "This Loop is locked — reactions are closed.")
    if b.kind not in ("share", "skip", "work", "forme") or b.version not in [d["version"] for d in l.drafts]: raise HTTPException(400, "Invalid reaction")
    from .glow_creator import check_reaction; check_reaction(db, u, l, b.anonymous, b.text)      # L1618 the Loop's own rules (features.loopRules OFF)
    if db.scalar(select(M.Reaction).where(M.Reaction.loop_id == l.id, M.Reaction.member_id == member, M.Reaction.version == b.version)): raise HTTPException(409, "You already reacted to this version.")
    from .safety_rules import check as _safety; _safety(db, u, "glow", b.text)      # the creator reads it
    r = M.Reaction(loop_id=l.id, member_id=member, version=b.version, kind=b.kind, text=b.text[:500], anonymous=b.anonymous); db.add(r)
    if not l.silent: db.add(M.Notice(user_id=l.owner_id, kind="reaction", title=f"New reaction on Version {b.version}", body="Anonymous" if b.anonymous else f"“{b.text}”" if b.text else "Reaction without text", route="LoopDetail", params={"id": l.id}))
    db.commit(); return {**loop_json(db, l, viewer=u.id), **NOT_FOR_MEMBERS}

# ---------- approvals, publish, payouts ----------
class ApprovalIn(BaseModel): action: str = Field(max_length=20); payload: str = Field(max_length=500)
@app.post("/approvals")
def approval(b: ApprovalIn, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    if b.action not in ("publish", "payout", "message"): raise HTTPException(400, "Unknown action")
    signed, tok = issue_approval(db, u, b.action, b.payload); audit(db, u.handle, "token.issue", f"{b.action} · {tok.jti}"); db.commit()
    return {"token": signed, "id": tok.jti, "expiresAt": tok.expires_at}
class PublishIn(BaseModel):   # visibility: only "public" is kept (release visibility); any other word gets the plain answer in publish
    visibility: str = Field(max_length=20); approvalToken: str = Field(max_length=2048); rights: dict
@app.post("/loops/{loop_id}/publish")
def publish(loop_id: str, b: PublishIn, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    l = own_loop(db, u, loop_id)
    # nothing in the server keeps anybody out of a Loop "unlisted" or "supporters": never take a promise that isn't kept. Before
    # the token: an app that still offers them keeps its approval.
    if b.visibility != "public": raise HTTPException(422, "A Loop can only be released as public. Unlisted and supporters-only aren't available.")
    from .v2common import publishing_open; publishing_open(db)
    sc = loop_score(l, db.scalars(select(M.Reaction).where(M.Reaction.loop_id == l.id)).all())
    if sc is None or sc < l.min_score: raise HTTPException(409, f"Loop Score must reach {l.min_score}")
    need = ["rights", "music", "consent"] + (["synthetic"] if any(d.get("synthetic") for d in l.drafts) else [])
    if not all(b.rights.get(k) for k in need): raise HTTPException(400, "Complete the rights checklist")
    tok = consume_approval(db, u, b.approvalToken, "publish", f"{l.id}:{b.visibility}")
    l.status = "released"; p = M.Publish(loop_id=l.id, visibility=b.visibility, approver=u.handle, token_id=tok.jti); db.add(p)
    audit(db, u.handle, "publish", f"{l.title} · {b.visibility} · {tok.jti}"); db.commit()
    return {"ok": True, "publish": {"loopId": l.id, "at": p.at, "visibility": p.visibility, "approver": p.approver, "tokenId": p.token_id}, "loop": loop_json(db, l, viewer=u.id)}
@app.post("/loops/{loop_id}/withdraw")
def withdraw(loop_id: str, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    l = own_loop(db, u, loop_id); l.status = "locked"; audit(db, u.handle, "publish.withdraw", l.id); db.commit(); return loop_json(db, l, viewer=u.id)
def balance(db, u) -> int:
    """Withdrawable balance in paise, from the authoritative ledger (cleared earnings minus payouts requested/paid).
    Seeded demo Txn rows are display-only and never withdrawable."""
    from .ledger import balances
    return balances(db, u.id)["available"]
class PayoutIn(BaseModel): amount: float = Field(gt=0, le=100_000_000); approvalToken: str = Field(max_length=2048); tax: int | None = Field(default=None, ge=0)  # rupees; tax: the paise held back that the person saw before signing (payout_tax.py)
@app.post("/payouts")
def request_payout(b: PayoutIn, u: M.User = Depends(require("creator", "owner")), db: Session = Depends(get_db)):
    from .trust import start_activity; start_activity(db, u, "creator_payouts")
    from .first_release import payments_closed; payments_closed()
    from .v2common import stopped
    if (flag := db.get(M.KV, ("kill", "payouts"))) and stopped(flag.value): raise HTTPException(503, "Payouts are paused by the platform (kill switch)")
    from . import ledger
    from .routes_money import settings as money_settings
    paise = round(b.amount * 100); minimum = int(money_settings(db)["minPayout"])
    if abs(b.amount * 100 - paise) > 1e-6: raise HTTPException(400, "Enter the amount in rupees and whole paise")   # audit 12 Dec: 10.004 was reserved as 1000 paise and stored as 10.004
    if paise < minimum: raise HTTPException(400, f"Minimum payout is ₹{minimum / 100:g}")
    ledger.creator_lock(db, u.id)   # from here to the commit no hold, no second request and no release can come in between
    if ledger.held(db, u.id): raise HTTPException(403, "Payouts are on hold for your account — contact support")
    from .routes_recovery import payout_cooldown
    if payout_cooldown(db, u.id): raise HTTPException(403, "Payouts pause for 72 hours after an email change or account recovery")
    from .payouts import kyc_ok
    if not kyc_ok(db, u.id): raise HTTPException(403, "Add your payout details and get them verified (KYC) before cashing out")
    if paise > balance(db, u): raise HTTPException(400, "Amount exceeds available balance")
    from . import payout_tax as PT; w = PT.work(db, u.id, paise)      # None unless finance set a rule
    if b.tax is not None and b.tax != (w["tax"] if w else 0): raise HTTPException(409, {"code": "tax_changed", "message": "The tax on this payout has changed since you looked. Look at the new amount and sign again"})
    tok = consume_approval(db, u, b.approvalToken, "payout", js_num(b.amount))  # same text as the client's `${amount}`
    from .money_settled import may_begin; may_begin(db, u.id, leaving_may=True)   # somebody leaving takes their money out first
    p = M.Payout(creator_id=u.id, amount=paise / 100, token_id=tok.jti); db.add(p); db.flush()
    ledger.reserve_payout(db, u.id, p.id, paise); PT.keep(db, p.id, w)
    audit(db, u.handle, "payout.request", f"{b.amount:g}"); db.commit()
    return {"id": p.id, "amount": p.amount, "status": p.status, "at": p.at, "tokenId": p.token_id, **PT.rupees(paise, w["tax"] if w else 0)}

# ---------- misc creator ----------
@app.post("/notices/read")
def read_notices(ids: list[str] | None = None, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from sqlalchemy import update
    if ids is not None and len(ids) > 500: raise HTTPException(400, "At most 500 ids")
    q = update(M.Notice).where(M.Notice.user_id == u.id, M.Notice.read == False)  # noqa: E712  — one UPDATE, scoped to the caller
    if ids is not None: q = q.where(M.Notice.id.in_([str(i)[:40] for i in ids]))
    db.execute(q.values(read=True))
    from .notif_rules import noted; noted(db, u)
    db.commit(); return {"ok": True}
# SEC-1: keys the SERVER keeps in users.settings (restrictions, suspension/appeal window, deletion state, 2FA
# enrolment/replay guard, guardian consent). Clients may never write them through PUT /settings, and they are not
# echoed back to clients.
from .user_json import SERVER as _SERVER_KEYS  # the registry of every key the server uses
SERVER_SETTINGS = _SERVER_KEYS["settings"]
def server_owned(k: str) -> bool: return k in SERVER_SETTINGS or k.startswith("totp") or k.startswith("_")
def public_settings(st: dict | None) -> dict: return {k: v for k, v in (st or {}).items() if not server_owned(k)}
@app.put("/settings")
def put_settings(s: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    small_dict(s, "settings")
    from .user_json import accept
    s = accept("settings", {k: v for k, v in s.items() if not server_owned(k)})   # dropped, not rejected: older app builds echo the whole settings object back
    if "minPayout" in s and (not isinstance(s["minPayout"], (int, float)) or s["minPayout"] < 500): raise HTTPException(400, "minPayout must be a number ≥ 500")
    from .private_account import fresh_settings; fresh_settings(db, u)
    if s.get("aiEnabled") is False: from .ai_stop import forget; forget(db, u)
    was = {**(u.settings or {})}; u.settings = small_dict({**was, **s}, "settings", 200, 65_536); audit(db, u.handle, "settings.change", ",".join(s))
    from .routes_security import changed; changed(db, u, "settings_change", [k for k, v in s.items() if was.get(k) != v])      # My activity (activityChanges, OFF): only what really changed
    db.commit(); return public_settings(u.settings)
@app.put("/social-prefs")
def put_social(s: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .private_account import fresh; fresh(db, u)
    small_dict(s, "social prefs"); was = {**(u.social or {}), "bio": u.bio}      # My activity: what really changed
    from .user_json import accept
    from .private_account import echoed, is_private
    s = echoed(accept("social", s), (u.social or {}).get("privacy") or {})
    if "privacy" in s:   # the app sends its own switches only: keep what other screens set (search engines has its own checked route)
        s["privacy"] = {**((u.social or {}).get("privacy") or {}), **{k: v for k, v in (s["privacy"] or {}).items() if k != "searchEngines"}}
    if "bio" in s: u.bio = text_field(s.pop("bio"), "bio", 300)
    from .settings_registry import check_write      # VibeControl
    check_write(db, u, {f"social.privacy.{k}": v for k, v in (s.get("privacy") or {}).items()} | {f"social.{k}": v for k, v in s.items() if k != "privacy"})
    u.social = small_dict({**(u.social or {}), **s}, "social prefs", 200, 65_536)
    if is_private(u): u.profile = {**(u.profile or {}), "social_private": True}   # the one truth; off only in the profile route
    from .routes_security import changed; changed(db, u, "settings_change", [f"privacy.{k}" for k, v in (s.get("privacy") or {}).items() if (was.get("privacy") or {}).get(k) != v] + [k for k, v in s.items() if k != "privacy" and was.get(k) != v] + (["bio"] if u.bio != was["bio"] else []))      # My activity (activityChanges, OFF)
    db.commit(); return u.social
class InsightIn(BaseModel): text: str | None = Field(default=None, max_length=2000); note: str | None = Field(default=None, max_length=2000)
@app.patch("/insights/{iid}")
def patch_insight(iid: str, b: InsightIn, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    i = db.get(M.Insight, iid)
    if not i or i.owner_id != u.id: raise HTTPException(404, "Not found")
    if b.text: i.text, i.corrected = b.text, True
    if b.note is not None: i.note = b.note
    db.commit(); return {"ok": True}
@app.post("/assets/{aid}/versions")
def add_version(aid: str, note: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(M.Asset, aid)
    if not a or a.owner_id != u.id: raise HTTPException(404, "Not found")
    a.versions = [*a.versions, {"v": len(a.versions) + 1, "at": M.now_ms(), "note": text_field(note.get("note", ""), "note", 500)}][-200:]; db.commit(); return a.versions
@app.post("/assets/{aid}/core")
def toggle_core(aid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    a = db.get(M.Asset, aid)
    if not a or a.owner_id != u.id: raise HTTPException(404, "Not found")
    a.core_identity = not a.core_identity; db.commit(); return {"coreIdentity": a.core_identity}
@app.post("/privacy/{kind}")
def privacy_request(kind: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if kind not in ("access", "deletion"): raise HTTPException(400, "Unknown request")
    words = {"message": "We got it. To delete your account yourself, with a date and time to change your mind, use Delete account in Privacy & Safety."} if kind == "deletion" else {}
    if kind == "deletion":   # one open request per person: a repeat answers with the same one
        from .private_account import fresh_settings; fresh_settings(db, u)
        r = db.scalar(select(M.PrivacyRequest).where(M.PrivacyRequest.user_id == u.id, M.PrivacyRequest.kind == kind, M.PrivacyRequest.status.in_(("pending", "scheduled"))).order_by(M.PrivacyRequest.at.desc(), M.PrivacyRequest.id.desc()).limit(1))
        if r: out = {"id": r.id, "status": r.status, **words}; db.rollback(); return out
    r = M.PrivacyRequest(user_id=u.id, kind=kind); db.add(r); audit(db, u.handle, f"privacy.{kind}_request"); db.commit()
    return {"id": r.id, "status": r.status, **words}

# ---------- social ----------
from .v2common import LENS_KEYS
class Caption(BaseModel):
    text: str = Field(min_length=1, max_length=80); align: Literal["left", "center", "right"] = "center"; at: float = Field(ge=0, le=7200); style: Literal["pop", "clean", "neon", "word", "karaoke", "type", "bounce"] = "clean"
    until: float | None = Field(default=None, gt=0, le=7200)  # L1101: a caption that ends (a 3-second hook); none = until the next caption, as before
from . import look_recipe  # lens strength (features.lookRecipes)
class VideoEdit(BaseModel):
    trimStart: float = Field(default=0, ge=0, le=7200); trimEnd: float = Field(default=0, ge=0, le=7200); speed: Literal[0.5, 1, 1.5, 2] = 1
    captions: list[Caption] = Field(default_factory=list, max_length=20)
    coverAt: float | None = Field(default=None, ge=0, le=7200)  # #366 thumbnail picker: cover frame, seconds in the source video
    denoise: bool = False; loudness: Literal["off", "auto"] = "off"   # R71 #21: render-time only, while features.mediaHelpers is ON
    voice: Literal["off", "deep", "high", "robot", "echo"] = "off"   # A/M26 voice changer: render-time only, while features.voiceEffects is ON
    # Clear sound and picture (clear_sound.py): render-time only, while its switches are ON for the author
    noise: Literal["off", "less", "least"] = "off"; eq: list[Annotated[int, Field(ge=-8, le=8)]] | None = Field(default=None, min_length=5, max_length=5); picture: int = Field(default=0, ge=0, le=200)
    # R171 hands-on video tools: render-time only, while features.videoTools is ON (render._process). -1..1 around "as filmed" (0).
    bright: float = Field(default=0, ge=-1, le=1); contrast: float = Field(default=0, ge=-1, le=1); saturation: float = Field(default=0, ge=-1, le=1)
    rotate: Literal[0, 90, 180, 270] = 0; quality: Literal["auto", "hd", "sd"] = "auto"
    volume: Literal[0, 50, 100, 150, 200] = 100   # percent of the sound as filmed, 0 = no sound at all; only while features.postVolume is ON
    @model_validator(mode="after")
    def _order(self):
        if self.trimEnd and self.trimEnd <= self.trimStart: raise ValueError("trimEnd must be greater than trimStart")
        if self.coverAt is not None and not self.trimStart <= self.coverAt <= (self.trimEnd or 7200): raise ValueError("coverAt must be inside the trimmed clip")
        return self
class PostPoll(BaseModel):
    q: str = Field(min_length=1, max_length=140); options: list[str] = Field(min_length=2, max_length=4)
    right: int | None = Field(default=None, ge=0, le=3); why: str | None = Field(default=None, max_length=200)      # quizPolls (OFF)
class PostMediaIn(BaseModel): url: str = Field(max_length=120, pattern=r'^/media/[\w.-]+$'); alt: str | None = Field(default=None, max_length=420)
class PostHook(BaseModel): id: str = Field(min_length=1, max_length=20); topic: str = Field(default='', max_length=200)  # L1101 3-second hook (features.hookTemplates)
from .chosen_posts import ChosenIn as _ChosenIn
class PostIn(BaseModel): chosen: _ChosenIn | None = None; minTier: str | None = Field(default=None, max_length=40); id: str | None = Field(default=None, pattern=r'^[\w-]{3,40}$'); kind: str = Field(max_length=20); text: str = Field(default="", max_length=10000); videoType: Literal["shorts", "story", "vlog", "promotion", "job", "other"] | None = None; hue: int = Field(default=200, ge=0, le=360); mood: str = Field(default="Happy", max_length=30); interest: str = Field(default="Life", max_length=30); place: str | None = Field(default=None, max_length=120); bg: str | None = Field(default=None, max_length=20); slides: int | None = Field(default=None, ge=0, le=20); mediaUrl: str | None = Field(default=None, max_length=120, pattern=r'^/media/[\w.-]+$'); lens: str | None = Field(default=None, max_length=20); lat: float | None = Field(default=None, ge=-90, le=90); lng: float | None = Field(default=None, ge=-180, le=180); tags: list[str] = Field(default_factory=list, max_length=20); collab: str | None = Field(default=None, max_length=40); sound: str | None = Field(default=None, max_length=80); audience: str = Field(default="public", max_length=12); edit: VideoEdit | None = None; recipe: look_recipe.Recipe | None = None; aspect: Literal['16:9', '9:16', '1:1', '4:5'] | None = None; videoFormat: Literal['short', 'full'] | None = None; poll: PostPoll | None = None; media: list[PostMediaIn] | None = Field(default=None, max_length=20); publishAt: int | None = Field(default=None, ge=0); aiMade: bool | None = None; hook: PostHook | None = None; link: str | None = Field(default=None, max_length=500); _content: bool = PrivateAttr(default=False)  # set by the server for kinds whose content isn't text or media (a link): never by a client
@app.post("/posts")
def create_post(b: PostIn, u: M.User = Depends(write_limit("post")), db: Session = Depends(get_db)):
    from .review_account import names_nobody; names_nobody(db, u, b)
    from .v2common import publishing_open; publishing_open(db)
    from .routes_trust import assert_not_restricted
    assert_not_restricted(u)
    from .routes_schedule import alt_words, with_alts
    from .safety_rules import check as _safety; _safety(db, u, "flicks" if (b.kind or "") in ("motion", "flick") else "glow", f"{b.text} {alt_words(db, u, b.media)}".strip(), [], "post")
    from . import publish_rules as PR
    if PR.on(db): PR.check_drop(db, b.kind or 'post', b.mediaUrl, b.media)   # R187 s18: server enforces the destination rules (features.publishRules, OFF)   # R132: locked rules (OFF until switched on)
    from .user_app import setting as _setting                      # R96: caption and hashtag counts are admin keys (the model keeps the ceilings)
    _tm, _gm = _setting(db, "limits.postTextMax", u), _setting(db, "limits.postTagsMax", u)
    from .glow_profile import long_ok; long_ok(db, u, b.kind, (b.text or "").strip(), int(_tm) if _tm is not None else 2200)      # the admin's caption length; L1146: over it only a long thought (features.longThoughts OFF)
    if _gm is not None and len([t for t in (b.tags or []) if str(t).strip()]) > int(_gm): raise HTTPException(422, f"At most {int(_gm)} hashtags")
    if b.id and (ex := db.get(M.Post, b.id)):  # v4 idempotent create (offline outbox re-send)
        if ex.author_id != u.id: raise HTTPException(409, 'Post id exists')
        return post_json(db, ex, u)
    if b.kind not in ("photo", "carousel", "thought", "motion", "audio"): raise HTTPException(400, "Unknown post type")
    b.text = (b.text or "").strip()
    if not b.text and not b.mediaUrl and not b.media and not b.poll and not b._content: raise HTTPException(400, "Write something or add a photo, video or sound")      # a caption is optional; an empty post isn't
    if b.kind == "audio":  # Soundboard: audio posts (features.audioPosts) need an uploaded audio file
        from .routes_sounds import check_audio_post; check_audio_post(db, u, b.mediaUrl)
    from . import filter_catalog as FC
    if b.lens and b.lens not in LENS_KEYS and not FC.usable(db, u, b.lens): raise HTTPException(400, 'Unknown lens')
    if b.lens and not FC.allowed(db, u, b.lens): raise HTTPException(400, 'This look is turned off')   # a catalog look (features.filterCatalog) is checked there
    from .user_app import get as ua_get
    from .config_resolver import resolve as _resolve
    ucfg = _resolve(db, u)
    if b.lens and b.lens != "none" and b.lens in LENS_KEYS and b.lens not in ua_get(ucfg, "defaults.glow.lenses"): raise HTTPException(400, 'This lens is turned off')
    if b.slides and b.slides > (mp := ua_get(ucfg, "limits.maxPhotosPerPost")): raise HTTPException(400, f'Posts can have at most {mp} photos')
    from .routes_schedule import check_media_list, check_publish_at
    from .user_app import video_limit
    vmax = video_limit(ucfg, b.videoType)      # the type's own longest length; refused when the admin turned it off
    publish_at = check_publish_at(db, u, b.publishAt) if b.publishAt is not None else None      # first: a scheduled post's files are published when it goes live, not now
    wish = publish_at; voiced = voice_effects.check(db, u, b)
    if voiced: publish_at = voice_effects.HOLD      # nobody else hears the original
    media = check_media_list(db, u, [m.url for m in b.media] if b.media else None, ua_get(ucfg, "limits.maxPhotosPerPost"), vmax, publish=publish_at is None)
    media = with_alts(db, u, media, b.media)
    if media: b.mediaUrl = media[0]["url"]; b.slides = len(media) if len(media) > 1 else b.slides
    if media and len(media) > 1 and b.kind == "photo": b.kind = "carousel"
    if not ua_get(ucfg, "defaults.glow.hashtags"): b.tags = []
    if b.audience not in ('public', 'circle', 'quiet', 'members', 'chosen', 'trial'): raise HTTPException(400, 'Audience must be public, circle, quiet, members or chosen')
    if b.chosen and b.audience != 'chosen': raise HTTPException(400, 'People were picked, but the audience is not "chosen". Nothing was posted')
    _chosen = None
    _members = None
    if b.audience == 'members':   # R105: admin AND creator level, and the tier is the creator's own
        from .members_posts import check_create; _members = check_create(db, u, b.minTier)
        if b.collab: raise HTTPException(400, "A members-only post has no collaborator")
    if b.audience == 'chosen':
        if b.collab: raise HTTPException(400, "A Drop for chosen people has no collaborator")
        from .chosen_posts import check as _chosen_check; _chosen = _chosen_check(db, u, b.chosen, b.kind == 'motion' or bool(db.scalar(select(M.MediaFile.id).where(M.MediaFile.id.in_([x['url'].split('/')[-1].split('.')[0] for x in (media or [])] or [(b.mediaUrl or '').split('/')[-1].split('.')[0]]), M.MediaFile.kind == 'video').limit(1))))
    if b.collab and b.audience == "quiet": raise HTTPException(400, "An \"Only me\" post has no collaborator")      # nobody else is asked or named
    mf = db.get(M.MediaFile, b.mediaUrl.split('/')[-1].split('.')[0]) if b.mediaUrl else None
    if b.mediaUrl and not mf: raise HTTPException(400, 'Upload the media first')
    from .routes_media import mark_public
    if publish_at is None: mark_public(db, b.mediaUrl, u)  # own media becomes public; someone else's private chat file is refused
    else: from .routes_schedule import may; may(db, b.mediaUrl, u)
    if b.audience == 'trial': from .trial_videos import check_create as _trial_check; _trial_check(db, u, bool(mf and mf.kind == 'video'), publish_at is not None, bool(b.collab))
    if b.edit and (not mf or mf.kind != "video"): raise HTTPException(400, 'Video edits need an uploaded video')
    if b.collab and not db.scalar(select(M.User).where(M.User.handle == ('@' + b.collab.lstrip('@')).lower())): raise HTTPException(404, 'Collab partner @ID not found')
    data = b.model_dump(); aspect = data.pop('aspect', None); vtype = data.pop('videoType', None); data['media_url'] = data.pop('mediaUrl'); data['tags'] = [t.strip()[:40] for t in data['tags'] if t.strip()]; data['id'] = data['id'] or M.nid('p')
    data['media_kind'] = mf.kind if mf else None
    if not (data.get('place') or '').strip() or data.get('lat') is None or data.get('lng') is None: data['lat'] = data['lng'] = None      # a position is kept with a place only, and whole
    data.pop('recipe', None)
    if (rec := look_recipe.check(db, u, b.recipe, b.lens, bool(mf) and b.kind in ('photo', 'carousel', 'motion'))): data['edit'] = {**(data.get('edit') or {}), look_recipe.EDIT_KEY: rec}
    data['media'] = media; data['publish_at'] = publish_at; data.pop('publishAt', None); ai_made = data.pop('aiMade', None)
    if publish_at: data['at'] = M.now_ms() if voiced else publish_at
    if voiced: data['edit'] = {**data['edit'], 'goLive': wish}
    from .routes_uploads import check_video_length
    vfmt = data.pop('videoFormat', None)
    if vfmt is None: check_video_length(mf, vmax)
    else:   # vlq #378: a Short (Flick) or Full video, measured after trim and speed; only when the app says which
        from .routes_uploads import check_post_video
        check_post_video(mf, b.edit, vfmt, min(vmax, ua_get(ucfg, "limits.shortVideoMaxSec")), vmax, ua_get(ucfg, "limits.videoMinSec"))
    if b.videoType and not (mf and mf.kind == "video") and not any(x["kind"] == "video" for x in (media or [])): raise HTTPException(400, "A video type needs a video")
    if b.poll:
        if any(not o.strip() or len(o) > 60 for o in b.poll.options): raise HTTPException(400, 'Poll options are 1–60 characters')
        data['poll'] = {"q": b.poll.q.strip(), "options": [{"text": o.strip(), "votes": 0} for o in b.poll.options], "voters": {}, **__import__("app.more_chat", fromlist=["quiz_in"]).quiz_in(db, u, b.poll.right, b.poll.why, len(b.poll.options))}
    from .serial import no_coords; no_coords(data.get('place'))   # a place is a name, never a position (vibeloop4 #64)
    if db.get(M.Post, data['id']): raise HTTPException(409, 'Post id exists')
    from .interactions import defaults_for_new
    data.pop('minTier', None); data.pop('hook', None); data.pop('chosen', None); data.pop('link', None)
    from .language_pulse import detect as _lang_of; data['lang'] = _lang_of(data.get('text'))   # L1151: stored for every new post (cheap, no AI); read only while languagePulse is ON
    p = M.Post(author_id=u.id, **data, **defaults_for_new(db, u)); db.add(p); db.flush()   # R44 item 6: the person's own defaults
    if b.audience == 'trial': from .trial_videos import begin as _trial; _trial(db, p, u); db.flush()
    if _chosen is not None: from .chosen_posts import remember as _cr, tell as _ct; _cr(db, p, _chosen); db.flush(); _ct(db, p, u)
    if _members is not None: from .members_posts import remember; remember(db, p, _members)   # R105 minTier
    from .ai_label import set_by_author; set_by_author(db, u, p, ai_made)   # ONE LIST 1507 (features.aiLabels)
    if vtype: p.canvas = {**(p.canvas or {}), 'videoType': vtype}      # shown in post_json's canvas; the app lists by it
    if aspect: p.canvas = {**(p.canvas or {}), 'aspect': aspect}  # #366 crop preset for text (thought) posts; photos/video use Darkroom
    if vfmt and mf and mf.kind == 'video': p.canvas = {**(p.canvas or {}), 'videoFormat': vfmt}  # vlq #378 Short (Flick) vs Full video
    if b.hook and mf and mf.kind == 'video':   # L1101: a ready 3-second hook, shown over the first 3 s by the player (canvas.hook)
        from .hook_templates import active_by_id, fill, SECONDS, _on as _hook_on
        _hook_on(db, u); ht = active_by_id(db, b.hook.id)
        if not ht: raise HTTPException(400, 'That hook is no longer available')
        hook_text = fill(ht['pattern'], b.hook.topic); _safety(db, u, "flicks", hook_text, [], "post")   # shown over a public Flick: the same text rules as the caption
        p.canvas = {**(p.canvas or {}), 'hook': {'id': ht['id'], 'text': hook_text, 'style': ht['style'], 'sec': SECONDS}}
    if b.link and (b.kind or '') != 'link':   # owner 21 Dec (next phase): a website on a photo/video/post; features.postLinks OFF, same checks as link posts
        from .feature_center import may as _may
        if _may(db, u, "postLinks"): from .routes_post_kinds import clean_link; p.canvas = {**(p.canvas or {}), 'link': clean_link(db, b.link)}
    if b.collab:  # EM-13-111: the partner is asked first; the co-author label shows once they accept
        from .routes_collab import ask
        ask(db, p, u)
    from .routes_sounds import link_post_sound; link_post_sound(db, p, u, b.sound)  # sound="snd_…" → catalogue sound
    from . import render
    render.enqueue(db, p, u)  # video Drops: real trim/speed render + faststart + poster in the background
    if not publish_at and b.audience != 'trial':      # a trial tells the people it names when it is shared with everyone
        from .social_notify import mentions as _notify_mentions; _notify_mentions(db, p.text, u, p, "in a post")
    from .media_rights import inherit; inherit(db, u, p)      # the author's "others may save my media" becomes this Drop's choice (features.mediaDownloads)
    if not publish_at: from .hype_circle import after_post as _hype; _hype(db, u, p)      # L731 Hype Circle (features.hypeCircle OFF): the creator's own group gets the card
    from . import safety_words; safety_words.post(db, u, p)      # R127: staff are told, nothing is blocked (features.safetyWords OFF)
    audit(db, u.handle, "post.schedule" if publish_at else "post.create", p.id); db.commit()
    from . import rji_shield; rji_shield.after_post(db, p, u)      # R192 RAJI Shield: a public post that reads like a scam tells the admin (switch OFF)
    return post_json(db, p, u)
@app.delete("/posts/{pid}")
def delete_post(pid: str, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(M.Post, pid)
    if not p or p.author_id != u.id: raise HTTPException(404, "Not found")
    from .routes_archive import taken_away; taken_away(db, p); from .loop_battles import forget_post; forget_post(db, p.id); from .vibe_forge import drop_post as _forge_drop; _forge_drop(db, p.id); from .photo_tags import drop_post; drop_post(db, p.id); db.commit(); return {"ok": True}
from .user_app import FEELS, REACTIONS as STD_REACTIONS
VMOJI_RE = re.compile(r"^m([1-9]\d{0,2}|1000)$")  # any VibeMoji m1..m1000
@app.post("/posts/{pid}/react")
def react_post(pid: str, b: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db), req: Request = None):
    from .ratelimit import enforce_write; enforce_write("react", u.id, client_ip(req) if req else "", db, u)   # counted; guardian consent unchanged (policy question raised separately)
    key = b.get("key")
    if not isinstance(key, str) or not (key in STD_REACTIONS or key in FEELS or VMOJI_RE.match(key)): raise HTTPException(400, "Invalid")
    p = viewable_post(db, pid, u)
    from .interactions import need; need(db, u, "glowLikes", p)   # R44 items 6–7
    want = b.get("on")      # newer apps say what they mean; without it a tap is the opposite of what is there, which takes the like away when another phone gave it
    ex = db.get(M.PostReaction, (u.id, pid), with_for_update=True)
    if key in STD_REACTIONS and key != "heart" and want is not False and not (ex and ex.key == key):      # taking one back always works
        from .user_app import setting as _ua
        if key not in _ua(db, "defaults.glow.reactions", u): raise HTTPException(403, "This reaction is turned off")
    if key in FEELS and want is not False and not (ex and ex.key == key):      # taking one back always works
        from .realtime import feature; from .user_app import setting as _ua
        if not feature(db, u, "fiveFeels") or key[2:] not in _ua(db, "defaults.engines.feelKinds", u): raise HTTPException(403, "This reaction is turned off")
    if want is False or (want is None and ex and ex.key == key):
        if ex and ex.key == key: db.delete(ex)
    elif ex:
        if ex.key != key: ex.key, ex.at = key, M.now_ms()
    else:
        from sqlalchemy.dialects.postgresql import insert as _ins
        new = db.execute(_ins(M.PostReaction).values(user_id=u.id, post_id=pid, key=key, at=M.now_ms()).on_conflict_do_nothing()).rowcount      # a double tap: one like
        if new: from .social_notify import post_reaction; post_reaction(db, u, p); __import__("app.handy_live", fromlist=["attention"]).attention(db, u, p)   # Glow activity + push (first reaction only)
    db.commit()
    from .live_counts import after_react; after_react(db, p)      # L1606: the author's live counter (liveReactionCounts, OFF)
    return post_json(db, p, u)
@app.post("/posts/{pid}/comments")
def comment(pid: str, b: dict, u: M.User = Depends(write_limit("comment")), db: Session = Depends(get_db)):
    from .review_account import names_nobody; names_nobody(db, u, b)
    from .v2common import publishing_open; publishing_open(db)
    from .interactions import need; need(db, u, "glowComments", db.get(M.Post, pid))   # R44 items 6–7 (an unknown post still 404s below)
    # Rich Replies: a comment may be text, a photo (own upload), a VibeMoji, or text plus one of those.
    media_url, moji = b.get("mediaUrl"), b.get("moji")
    if media_url is not None or moji is not None:
        from .realtime import feature
        if not feature(db, u, "richReplies"): raise HTTPException(403, "Photo and VibeMoji replies are switched off")
    if moji is not None and (not isinstance(moji, int) or not 1 <= moji <= 1000): raise HTTPException(400, "Unknown VibeMoji")
    if media_url is not None:
        if not isinstance(media_url, str) or not re.match(r'^/media/[\w.-]+$', media_url): raise HTTPException(400, "Invalid mediaUrl")
        mf = db.get(M.MediaFile, media_url.split("/")[-1].split(".")[0])
        from .gif_library import is_shared_gif
        shared_gif = bool(mf) and mf.owner_id != u.id and feature(db, u, "commentGifs") and is_shared_gif(db, mf.id)      # commentGifs: a GIF a moderator approved for everyone
        if not mf or (mf.owner_id != u.id and not shared_gif) or mf.kind not in ("image", "video"): raise HTTPException(400, "Upload the photo or video first")
        if mf.kind == "video":  # EM-13-053 video replies: short clips only (admin limit, default 30 s)
            from .user_app import setting as _ua
            mx = _ua(db, "limits.commentVideoMaxSec", u) or 30
            if mf.duration_sec and mf.duration_sec > mx + 0.5: raise HTTPException(400, f"Video replies can be up to {mx} seconds")
    text = text_field(b.get("text") or "", "Comment", 1000) if (b.get("text") or media_url or moji) else None
    if not text and not media_url and not moji: raise HTTPException(400, "Invalid")
    text = text or ""
    p = viewable_post(db, pid, u)
    if text and b.get("confirmed") is not True:
        from .ai_abuse import kind_nudge                              # audit A: "are you sure?" before a hurtful comment (features.kindNudge OFF)
        if (why := kind_nudge(db, u, text)):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": why, "code": "kind_nudge", "nudge": True}, status_code=409)
    cid = b.get("id")
    if cid is not None and (not isinstance(cid, str) or not re.match(r'^[\w-]{3,40}$', cid)): raise HTTPException(400, "Invalid id")
    if cid and (ex := db.get(M.Comment, cid)):  # v4 idempotent
        if ex.by != u.id or ex.post_id != pid: raise HTTPException(409, "Comment id exists")
        return {"post": post_json(db, p, u), "held": __import__("app.private_account", fromlist=["writer_told"]).writer_told(db, p.author_id, u.id, ex.held, ex.text), "comment": {"id": ex.id}}
    from .comment_rules import slow; slow(db, p, u)
    reply = b.get("replyTo")
    if reply is not None and (not isinstance(reply, str) or len(reply) > 40): raise HTTPException(400, "Invalid replyTo")
    if reply and (not isinstance(reply, str) or not (rc := db.get(M.Comment, reply)) or rc.post_id != pid): raise HTTPException(400, "Reply target not on this post")
    if reply:
        from .routes_feed import comment_shown
        comment_shown(db, rc, u)
    from .private_account import holds; held = holds(db, db.get(M.User, p.author_id), u, text)
    if media_url:
        from .routes_media import mark_public
        mark_public(db, media_url, u)
    cid = cid or M.nid("cm"); _chat_story.put_slide(db, u, p, cid, b.get("slide"))      # photoComment: about one photo of the set
    cm = M.Comment(id=cid, post_id=pid, by=u.id, text=text[:1000], held=held, reply_to=reply or None, media_url=media_url, moji=moji); db.add(cm)
    db.flush(); from . import safety_words; safety_words.comment(db, u, p, cm)
    from .social_notify import comment as _notify_comment; _notify_comment(db, u, p, cm)   # author, reply target, @mentions
    db.commit()
    from . import rji_auto, rji_shield, word_link
    if not word_link.after_comment(db, p, cm, u): rji_auto.after_comment(db, p, cm, u)      # commentLink (OFF): the link went by message, so RAJI does not answer the same comment
    rji_shield.after_comment(db, p, cm, u)   # R192: the author's RAJI comment rule; RAJI Shield scam check (switches OFF)
    return {"post": post_json(db, p, u), "held": __import__("app.private_account", fromlist=["writer_told"]).writer_told(db, p.author_id, u.id, held, text), "comment": {"id": cm.id}}
@app.post("/posts/{pid}/share")
def share(pid: str, b: dict | None = Body(default=None), u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    p = viewable_post(db, pid, u)
    from .interactions import need; need(db, u, "glowShares")   # R44 item 7
    to = (b or {}).get("to", "external")
    if to not in ("chat", "external"): raise HTTPException(400, "to must be chat or external")
    p.shares = M.Post.shares + 1; audit(db, u.handle, "post.share", f"{pid} {to}"); db.commit(); return post_json(db, p, u)
def end_ties(db: Session, a: str, b: str):
    """A block ends the friendship, the follows and what was asked between the two, both ways. Taking the block off brings nothing back. Blocks from before this
    keep their rows: every reader asks for the block (v2common)."""
    from .biz_inbox import end_for; end_for(db, a, b)      # a chat shared with a business's team stays stopped after an unblock
    for x, y in ((a, b), (b, a)):
        db.execute(delete(M.Friend).where(M.Friend.user_id == x, M.Friend.friend_id == y)); db.execute(delete(M.Edge).where(M.Edge.user_id == x, M.Edge.kind == "follow", M.Edge.target == y))
        for R in (M.FriendRequest, M.FollowRequest): db.execute(delete(R).where(R.from_id == x, R.to_id == y, R.status == "pending"))
@app.post("/edges/{kind}/{target}")
def toggle_edge(kind: str, target: str, u: M.User = Depends(current_user), db: Session = Depends(get_db), b: dict | None = Body(default=None), req: Request = None):   # req last: direct calls (tests, other routes) keep their positions
    """{"on": true | false} says what is wanted: repeated, it changes nothing. Without it (older apps) it is a toggle, except that a block or a restriction
    is not taken off again within two minutes: that is a repeated "on" (lost answer, double tap, a second phone). The answer is always what is true now."""
    if kind not in ("block", "restrict"):      # a block or restriction is never counted or held: people being harassed block in bursts
        from .ratelimit import enforce_write; enforce_write("edge", u.id, client_ip(req) if req else "", db, u)   # counted, never behind guardian consent
    if kind not in ("follow", "save", "block", "restrict", "join", "remind"): raise HTTPException(400, "Unknown")
    if not target or len(target) > 40 or target == u.id: raise HTTPException(400, "Invalid target")
    if kind == "save" and isinstance(b, dict) and b.get("on") is True and not db.get(M.Edge, (u.id, kind, target)):
        # R184 item 2 (vibeloop1): a save of a post that doesn't exist is 404 with no edge, whatever the switch; with postsSave OFF a new save is 403, checked first
        from .realtime import feature
        if not feature(db, u, "postsSave"): raise HTTPException(403, "Saving posts is switched off")
        if db.get(M.Post, target) is None: raise HTTPException(404, "No such post")
    want = b.get("on") if isinstance(b, dict) else None
    if isinstance(b, dict) and "on" in b and not isinstance(want, bool): raise HTTPException(422, "on must be true or false")
    db.scalar(select(M.User.id).where(M.User.id == u.id).with_for_update(key_share=True))   # one change of this person's lists at a time
    e = db.get(M.Edge, (u.id, kind, target), populate_existing=True)
    if want is None: want = not e or (kind in ("block", "restrict") and M.now_ms() - e.at < 120_000)
    if kind == "follow":
        from .private_account import is_private
        from .routes_v6 import follow_toggle
        from .v2common import blocked_between, need_glow
        pend = db.scalars(select(M.FollowRequest).where(M.FollowRequest.from_id == u.id, M.FollowRequest.to_id == target, M.FollowRequest.status == "pending")).all()
        said = isinstance(b, dict) and b.get("on") is not None; private = is_private(db.get(M.User, target))
        if want and not e:
            if said and pend and private: db.commit(); return {"on": False, "state": "requested"}   # asked already
            if not (pend and private):      # an older app taking its request back always may
                need_glow(db, u)
                if blocked_between(db, u.id, target): raise HTTPException(403, "You can't follow this person")
            if (r := follow_toggle(db, u, target)) is not None: return r
        if (said and not want) or (want and not e):   # taken back, or not needed any more
            for r in pend: db.delete(r)
    elif want and not e and kind in ("save", "join", "remind"):      # undoing any of them, and block and restrict, work with Glow off
        from .v2common import need_glow; need_glow(db, u)
    if want == bool(e): db.commit()
    else:
        if e: db.delete(e)
        else:
            db.add(M.Edge(user_id=u.id, kind=kind, target=target))
            if kind == "follow":
                from .social_notify import follow as _notify_follow; _notify_follow(db, u, target)
        if kind == "join": db.execute(update(M.Tribe).where(M.Tribe.id == target).values(members=M.Tribe.members + (1 if want else -1)))
        if kind in ("block", "restrict"): audit(db, u.handle, f"{kind}.{'on' if want else 'off'}", target)
        if kind == "block" and want:
            from . import realtime as _rt
            shown = _rt.presence_shown(db, u.id, target)   # asked before end_ties removes the friendship
            end_ties(db, u.id, target)
        db.commit()
        if kind == "block" and want:
            if shown:
                try: _rt.hide_presence_from(u.id, target)   # R114 port (351c3ae45): an ordinary "offline" to the other side
                except Exception:   # the block itself is saved
                    import logging as _lg; _lg.getLogger("vibeloop").exception("presence after a block failed")
            from .calls import end_between   # a live 1:1 call between the two ends for both (restacked 776390f8)
            try: end_between(db, u.id, target)
            except Exception:   # the block itself stands
                import logging as _lg; db.rollback(); _lg.getLogger("vibeloop").exception("ending calls after a block failed")
            from .routes_addons import watchers_blocked
            try: watchers_blocked(db, u.id, target); db.commit()   # a Safe Arrival that counted on this person
            except Exception:   # the block itself is saved
                import logging
                db.rollback(); logging.getLogger("vibeloop").exception("safe arrival not checked after a block")
    return {"on": want, **({"state": "following" if want else "none"} if kind == "follow" else {})}
@app.post("/reports")
def report(b: dict, u: M.User = Depends(write_limit("report")), db: Session = Depends(get_db)):
    from .report_target import GENERAL, general_ticket, well_formed
    target = well_formed(b.get("target"))
    from .review_account import report_ok; report_ok(db, u, "report", target)
    ticket = general_ticket(db, u, str(b.get("reason", ""))[:120]) if target == GENERAL else None
    r = M.Report(reporter_id=u.id, target=target, reason=str(b.get("reason", ""))[:120]); db.add(r)
    from .ad_view_rules import AD_REPORT_CODES
    if target.startswith("ad:") and b.get("code") in AD_REPORT_CODES: r.reason_code = b["code"]      # owner 15 Dec: the nine ad report reasons
    audit(db, u.handle, "report.create", f"{r.target} · {r.reason}"); db.flush()
    from .user_app import setting as ua_setting
    from .report_desk import hidden_by_reports, kept_at, kept_lately
    if (n := ua_setting(db, "limits.autoHideReports")) > 0 and (p := db.get(M.Post, r.target)) and not p.hidden and not kept_lately(db, p.id):
        from .safety_signals import reporters
        if reporters(db, u, p, n, kept_at(db, p.id)) >= n:
            hidden_by_reports(db, p); audit(db, "system", "moderation.auto_hide", f"{p.id} after {n} reports")
    db.commit(); return {"id": r.id, "status": r.status, **({"ticket": ticket.code} if ticket else {})}
def _legacy_can_contact(db: Session, c: M.Chat, u: M.User):
    """The old 1:1 chats follow the same rule as Hush (routes_chat.one_to_one_ok: block, gone or leaving, "nobody"). Groups are unchanged."""
    from .routes_chat import one_to_one_ok
    others = [i for i in c.members if i != u.id]
    if not c.group and others: one_to_one_ok(db, u, others[0])
@app.post("/chats/{cid}/messages")
def send(cid: str, b: dict, u: M.User = Depends(write_limit("message")), db: Session = Depends(get_db)):
    c = db.get(M.Chat, cid); text = (b.get("text") or "").strip()
    if not c or u.id not in c.members: raise HTTPException(404, "Chat not found")
    if not text: raise HTTPException(400, "Empty message")
    if ((c.state or {}).get(u.id) or {}).get("request"): raise HTTPException(409, "Accept the message request first")
    _legacy_can_contact(db, c, u)
    db.add(M.Message(chat_id=cid, sender=u.id, text=text[:4000])); db.commit(); return chat_json(db, c, u)
@app.post("/chats/{cid}/messages/{mid}/react")
def react_msg(cid: str, mid: str, b: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(M.Message, mid); c = db.get(M.Chat, cid)
    if not m or not c or u.id not in c.members or m.chat_id != c.id: raise HTTPException(404, "Not found")  # IDOR: message must belong to this chat
    moji = b.get("moji")
    if moji is not None and (not isinstance(moji, int) or isinstance(moji, bool) or not 0 <= moji <= 10000): raise HTTPException(400, "Invalid moji")
    _legacy_can_contact(db, c, u)
    m.react = None if m.react == moji else moji; db.commit(); return chat_json(db, c, u)
@app.patch("/chats/{cid}")
def chat_state(cid: str, b: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.get(M.Chat, cid)
    if not c or u.id not in c.members: raise HTTPException(404, "Chat not found")
    st = dict(c.state or {}); mine = dict(st.get(u.id, {})); mine.update({k: bool(v) for k, v in b.items() if k in ("pinned", "muted", "request")}); st[u.id] = mine; c.state = st
    db.commit(); return chat_json(db, c, u)
@app.post("/sparks/{sid}/vote")
def vote(sid: str, b: dict, u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    from .routes_v6 import live_spark
    v = b.get("v")
    try: s = live_spark(db, sid, u)
    except HTTPException: raise HTTPException(400, "Invalid")  # one answer for "doesn't exist" and "not for you"
    if not s.poll or v not in ("a", "b"): raise HTTPException(400, "Invalid")
    db.refresh(s, with_for_update=True)          # one vote at a time: none lost, no double one
    if db.get(M.Edge, (u.id, "vote", sid)): raise HTTPException(409, "Already voted")
    db.add(M.Edge(user_id=u.id, kind="vote", target=sid)); poll = dict(s.poll); poll["va" if v == "a" else "vb"] += 1; s.poll = poll; db.commit(); return s.poll

# ---------- admin (owner only) ----------
@app.get("/admin/overview")
def admin_overview(a: M.User = Depends(perm()), db: Session = Depends(get_db)):
    from . import activity as A
    from . import money_now as MN
    from .perms import user_perms
    from .report_desk import seen_by
    may = user_perms(db, a); money = "finance.read" in may      # sums of money only for staff who may see finance
    c = lambda m, *w: db.scalar(select(func.count()).select_from(m).where(*w))
    mine = seen_by(db, a); O = M.Order
    sold, fees = db.execute(select(func.coalesce(func.sum(O.amount), 0), func.coalesce(func.sum(O.fee), 0)).where(O.status.in_(("paid", "refunded")), O.test_mode.is_(False), O.provider != "credits", O.kind != "part", ~O.note.startswith("demo"))).one() if money else (0, 0)
    t = A.today()
    now = M.now_ms()
    def span(days: int, back: int = 0) -> dict:      # today, the last 7 and the last 30 India days, today counted; test payments left out. back: the same length just before, up to the same time of day
        first, last = A.day_add(t, 1 - days - back), A.day_add(t, -back); lo, hi = A.day_start_ms(first), now - back * 86_400_000 + (0 if back else 60_000); when = lambda col: (col >= lo, col < hi)      # noqa: E731
        n, paise = db.execute(select(func.count(), func.coalesce(func.sum(O.amount), 0)).where(*when(O.paid_at), O.status.in_(("paid", "refunded")), O.test_mode.is_(False), O.provider != "credits", O.kind != "part")).one()
        return {"accounts": c(M.User, *when(M.User.created_at)), "active": A.distinct_between(db, first, last), "posts": c(M.Post, *when(M.Post.at)), "reactions": c(M.Reaction, *when(M.Reaction.at)), "reports": c(M.Report, *when(M.Report.at), *mine), "payments": n if money else None, "paidPaise": int(paise) if money else None, **(MN.of_time(db, lo, hi) if money else {})}
    return {"money": MN.now(db) if money else None, "offered": MN.offered(db, may), "periods": {k: {**span(n), "before": span(n, n)} for k, n in (("day", 1), ("week", 7), ("month", 30))}, "users": c(M.User), "creators": c(M.User, M.User.role == "creator"), "loops": c(M.Loop), "reactions": c(M.Reaction), "posts": c(M.Post),
            "openReports": c(M.Report, M.Report.status.in_(("open", "escalated")), *mine), "pendingPayouts": c(M.Payout, M.Payout.status == "pending_review") if money else None,
            "pendingPrivacy": c(M.PrivacyRequest, M.PrivacyRequest.status == "pending"), "gross": int(sold) / 100 if money else None, "fees": int(fees) / 100 if money else None, "work": _work_meta.home(db, a), "critical": _work_meta.critical(db, a)}      # UX 58: every work queue, and what can't wait

@app.get("/admin/users")
def admin_users(q: str = Query("", max_length=100), limit: int = Query(PAGE_MAX, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(perm("users")), db: Session = Depends(get_db),
                state: str = Query("", max_length=10), status: str = Query("", max_length=12), kind: str = Query("", max_length=14), phone: str = Query("", max_length=8), paid: bool | None = None, plan: str = Query("", max_length=40), group: str = Query("", max_length=60), checked: bool | None = None, verified: bool | None = None, newest: bool = False, more: bool = False):
    from . import people_list as PL
    if status == "reported":
        from .perms import user_perms
        if a.role != "owner" and "moderation.read" not in user_perms(db, a): raise HTTPException(403, "Your role does not show reports")
    s = PL.narrow(select(M.User), state, status, kind, phone, paid, plan, group, checked, verified).order_by(*((M.User.created_at.desc(), M.User.id.desc()) if newest else (M.User.created_at, M.User.id))).offset(offset).limit(page(limit))
    if q: s = s.where(__import__("app.pii", fromlist=["admin_match"]).admin_match(db, a, q, f"%{q}%"))   # R113: email exact once encrypted
    from .staff_security import staff_zones
    if (z := staff_zones(db, a)): s = s.where(M.User.state.in_(z))
    if status == "reported" and a.role != "owner": s = s.where(M.User.id != a.id)      # nobody learns here that they were reported themselves
    from .staff_security import hide_email
    rows = db.scalars(s).all(); x = PL.extras(db, rows) if more else {}
    return hide_email(db, a, [{**user_admin_json(u), **x.get(u.id, {})} for u in rows])
from . import stepup as _stepup  # noqa: E402  HGV2-05 step-up + scoped codes
app.include_router(_stepup.router)
@app.patch("/admin/users/{uid}")
def admin_user(uid: str, b: dict, a: M.User = Depends(perm("users")), db: Session = Depends(get_db), _s=Depends(_stepup.require_step_up("admin_change")), was: str | None = Query(None, max_length=20)):
    was = was if isinstance(was, str) else None      # our own code calls this too, without the question what the page showed
    u = db.get(M.User, uid, with_for_update=bool(was))
    if not u: raise HTTPException(404, "Not found")
    if was:
        from .serial import person_tag
        if was != person_tag(u): raise HTTPException(409, {"code": "changed", "message": "Someone else changed this person after you opened the list, so nothing was saved. The newest is loaded now: check and save again."})
    moved = False
    small_dict(b, "body", 10, 1000)
    if u.role in STAFF_ROLES and a.role != "owner" and u.id != a.id: raise HTTPException(403, "Only the owner can change staff accounts")
    if "role" in b:
        if b["role"] not in ("owner", "creator", "editor", "viewer", "fan") + EDITABLE_ROLES: raise HTTPException(400, "Unknown role")
        if (b["role"] in STAFF_ROLES or u.role in STAFF_ROLES) and a.role != "owner": raise HTTPException(403, "Only the owner can grant or remove staff roles")
        if u.id == a.id and b["role"] != u.role: raise HTTPException(409, "You can't change your own role")
        from .review_account import marked
        if marked(db, u.id) and b["role"] != "creator": raise HTTPException(409, "A review account keeps its role")
        u.role = b["role"]
    if "suspended" in b:
        from .perms import may_suspend; may_suspend(db, a)
        from .private_account import fresh_settings; fresh_settings(db, u, staff=True)
        s = dict(u.settings or {}); was = u.suspended or "suspendedAt" in s; u.suspended = bool(b["suspended"])
        if u.suspended:
            s["suspendedAt"] = M.now_ms()
            from .routes_orbit import end_for; end_for(db, u.id)
        else: s.pop("suspendedAt", None)
        u.settings = s
        if was and not u.suspended:
            from .privacy_act import after_suspension; moved = after_suspension(db, u)
        if was != u.suspended:
            from .account_notices import told as _told
            _told(db, u.id, "account.stopped", until="") if u.suspended else _told(db, u.id, "account.back")
    if "mfaRequired" in b: u.mfa_required = bool(b["mfaRequired"])
    audit(db, a.handle, "admin.user_update", f"{u.handle} {b}"); db.commit()
    from .privacy_act import told_later; told_later(moved, u.id)
    return user_admin_json(u)
class BulkSuspendIn(BaseModel): ids: list[str] = Field(min_length=1, max_length=50); suspended: bool; reason: str = Field(min_length=5, max_length=300)
@app.post("/admin/users/suspend")
def bulk_suspend(b: BulkSuspendIn, a: M.User = Depends(perm("users")), db: Session = Depends(get_db), _s=Depends(_stepup.require_step_up("admin_change"))):
    """Up to 50 accounts at once, each by the same rules as one. Not staff, not oneself; not for staff limited to some states."""
    from .staff_security import staff_zones
    if staff_zones(db, a): raise HTTPException(403, "Your admin access covers some states only: change accounts one by one")
    audit(db, a.handle, "admin.users_bulk", f"{'suspend' if b.suspended else 'restore'} {len(set(b.ids))}: {b.reason}"); db.commit()
    from .child_safety import reported
    from .routes_deactivate import is_deactivated
    done, failed, kept = [], {}, set() if b.suspended else reported(db, b.ids)
    for uid in dict.fromkeys(b.ids):
        x = db.get(M.User, uid)
        if not x or x.id == a.id or x.role in STAFF_ROLES: failed[uid] = "Staff accounts are changed one by one" if x else "Not found"; continue
        if x.suspended == b.suspended and not (b.suspended and is_deactivated(x)):      # deactivated by its owner: signing in would open it again
            try:
                if b.suspended and suspend_days.no_end(db, x): audit(db, a.handle, "safety.no_end", f"{uid} {b.reason[:200]}"); done.append(uid)
                db.commit()
            except HTTPException as e: db.rollback(); failed[uid] = str(e.detail)
            continue
        if uid in kept: failed[uid] = "Restore one by one"; continue      # a child-safety report is on record
        try: admin_user(uid, {"suspended": b.suspended}, a, db, None, was=None); done.append(uid)
        except HTTPException as e: db.rollback(); failed[uid] = str(e.detail)
    return {"done": done, "failed": failed}
@app.get("/admin/reports")
def admin_reports(limit: int = Query(PAGE_MAX, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .report_desk import report_order, seen_by
    from .report_target import states
    s = select(M.Report).where(*seen_by(db, a)).order_by(*report_order()).offset(offset).limit(page(limit))
    rows = db.scalars(s).all(); st = states(db, [r.target for r in rows]); who = __import__("app.staff_security", fromlist=["x"]).may_see(db, a, "moderation.write")      # who reported it: for those who decide
    return [{"id": r.id, "reporter": r.reporter_id if who else None, "target": r.target, "targetState": st[r.target], "reason": r.reason, "reasonCode": r.reason_code, "status": r.status, "at": r.at} for r in rows]
@app.get("/admin/reports-count")
def admin_reports_count(a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    """How many there are in all: the list above is cut after 100."""
    from .report_desk import seen_by
    n = dict(db.execute(select(M.Report.status, func.count()).where(*seen_by(db, a)).group_by(M.Report.status)).all())
    return {"open": n.get("open", 0), "escalated": n.get("escalated", 0), "decided": n.get("approved", 0) + n.get("removed", 0)}
@app.patch("/admin/reports/{rid}")
def admin_report(rid: str, b: dict, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    r = db.get(M.Report, rid)
    if not r: raise HTTPException(404, "Not found")
    from .staff_security import report_in_zones, staff_zones
    if (z := staff_zones(db, a)) and not db.scalar(select(M.Report.id).where(M.Report.id == rid, report_in_zones(z))): raise HTTPException(403, "Your admin access doesn't cover this report")
    if b.get("status") not in ("approved", "removed", "escalated"): raise HTTPException(400, "Status must be approved/removed/escalated")
    if not b.get("reasonCode") or not isinstance(b["reasonCode"], str) or len(b["reasonCode"]) > 20: raise HTTPException(400, "Reason code required (≤20 chars)")
    from .report_desk import decide; note = decide(db, a, r, b["status"], b["reasonCode"])
    db.commit(); return {"ok": True, "note": note}
@app.get("/admin/reports/{rid}")
def admin_report_content(rid: str, a: M.User = Depends(perm("moderation")), db: Session = Depends(get_db)):
    from .staff_security import report_in_zones, staff_zones
    q = select(M.Report).where(M.Report.id == rid)
    if (z := staff_zones(db, a)): q = q.where(report_in_zones(z))
    if not (r := db.scalar(q)): raise HTTPException(404, "Not found")
    from .report_desk import content
    d = content(db, r.target); audit(db, a.handle, "moderation.view", f"{r.id}"); db.commit(); return d
@app.get("/admin/payouts")
def admin_payouts(limit: int = Query(PAGE_MAX, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(perm("payouts")), db: Session = Depends(get_db)):
    from .ledger import PayoutHold
    from .report_desk import payout_order
    rows = db.execute(select(M.Payout, M.User.handle).join(M.User, M.User.id == M.Payout.creator_id).order_by(*payout_order()).offset(offset).limit(page(limit))).all()
    on = {x.creator_id: {"reason": x.reason, "by": x.by, "at": x.at} for x in db.scalars(select(PayoutHold).where(PayoutHold.creator_id.in_({p.creator_id for p, _ in rows} or {""})))}
    from . import payout_tax as PT; t = PT.many(db, [p.id for p, _ in rows])
    return [{"id": p.id, "creator": h, "creatorId": p.creator_id, "amount": p.amount, "status": p.status, "at": p.at, "reviewedBy": p.reviewed_by, "hold": on.get(p.creator_id), **PT.rupees(p.amount_paise, (t.get(p.id) or {}).get("tax") or 0)} for p, h in rows]   # approving and sending wait while it is on (ledger.payable)
class Decide(BaseModel): decision: str = Field(max_length=20); approvalToken: str = Field(max_length=2048)
@app.post("/admin/payouts/{pid}/decide")
def admin_decide(pid: str, b: Decide, a: M.User = Depends(perm("payouts.approve")), db: Session = Depends(get_db)):
    from .payouts import locked as _payout_locked
    p = _payout_locked(db, pid)
    if not p or p.status != "pending_review": raise HTTPException(409, "Payout is not pending")
    if b.decision not in ("approved", "rejected"): raise HTTPException(400, "Invalid decision")
    if b.decision == "approved": from .v2common import payouts_stopped; payouts_stopped(db); from .ledger import payable; payable(db, p.creator_id)   # rejecting stays possible: it only gives the amount back
    consume_approval(db, a, b.approvalToken, "payout", f"decide:{pid}:{b.decision}")
    p.status, p.reviewed_by = b.decision, a.handle
    if b.decision == "rejected":
        from .ledger import settle_payout; settle_payout(db, p.id, "reversed")  # reserved amount returns to available
    db.add(M.Notice(user_id=p.creator_id, kind="earning", title=f"Payout {b.decision}", body=f"₹{p.amount:g}", route="Earnings"))
    audit(db, a.handle, f"payout.{b.decision}", p.id); db.commit(); return {"ok": True, "status": p.status}
@app.post("/admin/approvals")
def admin_approval(b: ApprovalIn, a: M.User = Depends(perm("finance.write")), db: Session = Depends(get_db)):
    signed, tok = issue_approval(db, a, b.action, b.payload); audit(db, a.handle, "token.issue", f"{b.action} · {tok.jti}"); db.commit()
    return {"token": signed, "id": tok.jti, "expiresAt": tok.expires_at}
@app.get("/admin/audit")
def admin_audit(q: str = Query("", max_length=100), limit: int = Query(PAGE_MAX, ge=1), before: int | None = None, ref: str = Query("", max_length=80), role: str = Query("", max_length=40), a: M.User = Depends(perm("audit.read")), db: Session = Depends(get_db)):
    """Newest first, ≤100 per page (larger limits are clamped); page back with before=<smallest id seen>."""
    s = select(M.Audit).order_by(M.Audit.id.desc()).limit(page(limit))
    if before is not None: s = s.where(M.Audit.id < before)
    if q: s = s.where(or_(M.Audit.actor.ilike(f"%{q}%"), M.Audit.action.ilike(f"%{q}%"), M.Audit.detail.ilike(f"%{q}%"), M.Audit.more["ref"].as_string() == q))
    from . import audit_fields as AF
    return [{"id": x.id, "at": x.at, "actor": x.actor, "action": x.action, "detail": x.detail, **({"more": m} if (m := AF.shown(x)) else {})} for x in db.scalars(s.where(*AF.where(ref, role)))]
@app.get("/admin/kv/{ns}")
def kv_get(ns: str, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if ns == "integrations": raise HTTPException(400, "Use /admin/integrations")  # never hand out (even encrypted) provider secrets
    from .staff_security import SETTINGS_KV
    if ns not in SETTINGS_KV: raise HTTPException(403, "Only settings can be read here")      # the others hold people's data: voice message texts, addresses, hashes of codes
    return {k.key: k.value for k in db.scalars(select(M.KV).where(M.KV.ns == ns).limit(1000))}
@app.put("/admin/kv/{ns}/{key}")
def kv_put(ns: str, key: str, value: dict, a: M.User = Depends(perm("config")), db: Session = Depends(get_db)):
    if ns == "roles": raise HTTPException(400, "Use /admin/roles (owner only)")
    if ns not in ("flag", "kill", "settings", "emoji", "feature", "reserved"): raise HTTPException(400, "Unknown namespace")
    if ns == "reserved": key = bare_handle(key)[:20]
    if len(key) > 80: raise HTTPException(400, "key too long")
    small_dict(value, "value", 200, 65_536)
    if ns == "kill":
        from . import makerchecker as MC
        cur = db.get(M.KV, (ns, key), with_for_update=True, populate_existing=True)
        from .v2common import stopped
        if not isinstance(value.get("on"), bool): raise HTTPException(400, "on must be true or false")
        if cur and stopped(cur.value) and value.get("on") is not True:
            # R29: resuming one of the fee switches waits for a second person with that switch's permission while feeSwitches is on (vibeloop2 M1)…
            if key in MC.FEE_SWITCHES and (g := MC.gate(db, a, "fee", "kill.switch", {"key": key, "value": value}, 0, f"resume {key}")): return g
            # …and owner decision 50: taking ANY stop off is the owner or two people, also while maker-checker is off. Stopping never waits.
            if (g := MC.stop_off(db, a, "kill.off", {"key": key}, f"take the stop '{key}' off")): return g
    db.merge(M.KV(ns=ns, key=key, value=value)); audit(db, a.handle, f"{ns}.set", f"{key}={value}"); db.commit()
    if ns == "emoji":
        from .cache import cache
        from .vibemoji_art import HIDDEN
        cache.delete(HIDDEN)
    return {"ok": True}
def _kill_off(db: Session, p: dict, ap: M.User):
    db.merge(M.KV(ns="kill", key=p["key"], value={"on": False})); audit(db, ap.handle, "kill.set", f"{p['key']}=off (second person)"); db.commit(); return {"ok": True}
from . import makerchecker as _MCk0; _MCk0.register("kill.off")(_kill_off)
def _mc_kill():
    from . import makerchecker as MC
    MC.register("kill.switch")(lambda db, p, ap: kv_put("kill", p["key"], p["value"], ap, db))
_mc_kill()
@app.get("/admin/privacy")
def admin_privacy(limit: int = Query(PAGE_MAX, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    from .privacy_act import open_infos
    from .report_desk import privacy_order
    rows = db.execute(select(M.PrivacyRequest, M.User).join(M.User, M.User.id == M.PrivacyRequest.user_id).order_by(*privacy_order()).offset(offset).limit(page(limit))).all()
    return [{"id": r.id, "user": x.handle, "kind": r.kind, "status": r.status, "at": r.at, **i} for (r, x), i in zip(rows, open_infos(db, rows))]
@app.post("/admin/privacy/{rid}/{action}")
def admin_privacy_act(rid: str, action: str, b: dict | None = Body(default=None), a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    from .privacy_act import act
    return act(db, rid, action, a, str((b or {}).get("reason") or "")[:1000])
@app.post("/admin/retention/dry-run")
def retention_dry_run(b: dict, a: M.User = Depends(perm("privacy")), db: Session = Depends(get_db)):
    try: days = max(1, min(int(b.get("days", 365)), 36500))
    except (TypeError, ValueError): raise HTTPException(400, "days must be a number")
    cutoff = M.now_ms() - days * 86_400_000
    n = {"posts": db.scalar(select(func.count()).select_from(M.Post).where(M.Post.hidden == True, M.Post.at < cutoff)),  # noqa: E712
         "notices": db.scalar(select(func.count()).select_from(M.Notice).where(M.Notice.read == True, M.Notice.at < cutoff))}  # noqa: E712
    audit(db, a.handle, "retention.dry_run", f"{days}d → {n}"); db.commit(); return {"days": days, "wouldDelete": n, "deleted": 0}
@app.get("/admin/announcements")
def ann_list(limit: int = Query(PAGE_MAX, ge=1), offset: int = Query(0, ge=0), a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    return [{"id": x.id, "title": x.title, "body": x.body, "audience": x.audience, "by": x.by, "at": x.at} for x in db.scalars(select(M.Announcement).order_by(M.Announcement.at.desc(), M.Announcement.id).offset(offset).limit(page(limit)))]
ANNOUNCE_AUDIENCES = ("all", "creators", "fans", "staff")
def announcement_audience(aud: str):
    """Who a Megaphone broadcast reaches (decided 1 Dec, vibeloop1 for the owner; reversible):
    creators = non-staff accounts with a published Drop/Flick (a post that isn't hidden or still scheduled) or any Blink, or a
               professional/organisation account mode (creator tools on);  fans = every other non-staff account;
    staff = staff roles;  all = every non-staff account. Push and e-mail stay off: it is an in-app notice only."""
    from .routes_account_mode import NS as ACCT_NS
    now = M.now_ms()
    posted = select(M.Post.author_id).where(M.Post.author_id.isnot(None), M.Post.hidden == False, or_(M.Post.publish_at.is_(None), M.Post.publish_at <= now))  # noqa: E712
    blinked = select(M.Spark.author_id).where(M.Spark.author_id.isnot(None))   # no NULL can turn NOT IN into "nobody" (vibeloop2 L1)
    pro = select(M.KV.key).where(M.KV.ns == ACCT_NS, M.KV.value["mode"].as_string().in_(("professional", "organisation")))
    creator = or_(M.User.id.in_(posted), M.User.id.in_(blinked), M.User.id.in_(pro))
    # people who can read it: not suspended (deleted accounts are suspended too), not deleted (vibeloop2 L2)
    people = and_(M.User.role.notin_(STAFF_ROLES), M.User.suspended == False, M.User.settings["deletedAt"].as_string().is_(None))  # noqa: E712
    return {"all": people, "creators": and_(people, creator), "fans": and_(people, ~creator), "staff": M.User.role.in_(STAFF_ROLES)}[aud]
def _aud(v) -> str:
    v = (v or "all") if isinstance(v, str) else v
    if v not in ANNOUNCE_AUDIENCES: raise HTTPException(400, "audience must be all, creators, fans or staff")
    return v
@app.post("/admin/announcements")
def ann_create(b: dict, a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    b = {"title": text_field(b.get("title"), "title", 200, True), "body": text_field(b.get("body"), "body", 5000, True), "audience": _aud(b.get("audience", "all"))}
    from . import makerchecker as MC
    if (g := MC.gate(db, a, "publish", "announce.send", {**b, "by": a.id}, 0, f"announcement to {b['audience']}: {b['title']}")): return g
    x = M.Announcement(**b, by=a.handle); db.add(x)
    # Fan-out insert in one statement (INSERT … SELECT) instead of one ORM object per user. At very large scale this belongs in a job queue.
    from sqlalchemy import insert, literal
    db.flush()
    ins = select(func.concat("n_", func.substr(func.md5(func.concat(M.User.id, literal(x.id))), 1, 12)), M.User.id, literal("system"), literal(x.title), literal(x.body),
                 literal(False), literal(M.now_ms()), literal("social")).where(announcement_audience(x.audience))
    db.execute(insert(M.Notice).from_select(["id", "user_id", "kind", "title", "body", "read", "at", "module"], ins))
    audit(db, a.handle, "announcement.broadcast", x.title); db.commit(); return {"id": x.id}
from . import makerchecker as _MCK  # noqa: E402
_MCK.register("announce.send")(lambda db, p, ap: ann_create(p, _MCK.asker(db, p, "content.write"), db))
@app.get("/admin/search")
def admin_search(q: str = Query(min_length=1, max_length=100), a: M.User = Depends(perm("users.read")), db: Session = Depends(get_db)):
    """Sections the caller can't open elsewhere come back empty and are not queried (same permissions as their own pages)."""
    from .perms import user_perms
    mine = user_perms(db, a)
    like = f"%{q}%"
    from .staff_security import staff_zones
    z = staff_zones(db, a); near = M.User.state.in_(z) if z else M.User.id.is_not(None)      # staff with a state limit: people of those states and what they made, and no audit rows or uploads
    theirs = lambda col: col.in_(select(M.User.id).where(near)) if z else col.is_not(None)      # noqa: E731
    from .staff_security import hide_email
    audit(db, a.handle, "admin.search", q[:100]); db.commit()  # 19 Dec spec: every staff search is kept in the audit log
    return {"users": hide_email(db, a, [user_admin_json(u) for u in db.scalars(select(M.User).where(near, __import__("app.pii", fromlist=["admin_match"]).admin_match(db, a, q, like)).limit(20))]),
            "posts": [{"id": p.id, "text": p.text} for p in db.scalars(select(M.Post).where(M.Post.text.ilike(like), theirs(M.Post.author_id), *([] if "moderation.read" in mine else [M.Post.hidden.is_(False)])).limit(20))] if "content.read" in mine else [],
            "loops": [{"id": l.id, "title": l.title} for l in db.scalars(select(M.Loop).where(M.Loop.title.ilike(like), theirs(M.Loop.owner_id)).limit(20))] if "content.read" in mine else [],
            "audit": [{"id": x.id, "action": x.action, "detail": x.detail} for x in db.scalars(select(M.Audit).where(or_(M.Audit.action.ilike(like), M.Audit.detail.ilike(like))).limit(0 if z else 20))] if "audit.read" in mine else [],
            "promos": [{"id": x.id, "title": x.title, "active": x.active, "placement": x.placement} for x in db.scalars(select(M.Promo).where(or_(M.Promo.title.ilike(like), M.Promo.body.ilike(like), M.Promo.id.ilike(like))).limit(20))] if "marketing.read" in mine else [],
            "uploads": [{"id": m.id, "name": m.name, "kind": m.kind, "mime": m.mime, "size": m.size} for m in db.scalars(select(M.MediaFile).where(or_(M.MediaFile.name.ilike(like), M.MediaFile.id.ilike(like))).limit(0 if z else 20))] if "ops.read" in mine else [],
            "shop": __import__("app.shop_desks", fromlist=["find"]).find(db, a, q)}
from . import routes_schedule; app.include_router(routes_schedule.router)  # multi-photo + scheduled posts
from . import moods; app.include_router(moods.router)  # Mood settings, staff page
from . import routes_user_app; app.include_router(routes_user_app.router)  # User App Settings schema
from . import join_fee as _join_fee; app.include_router(_join_fee.router)  # the joining fee (OFF)
from . import verify_text as _verify_text; app.include_router(_verify_text.router)  # words of each verification amount
from . import coupons as _cpn; app.include_router(_cpn.router)  # coupon codes for plans (OFF)
from . import costs as _costs; app.include_router(_costs.router)  # E/099 what LoopVib itself costs
from . import burn_rate; app.include_router(burn_rate.router)  # money out, money in and months of money left (finance staff)
from . import media_costs; app.include_router(media_costs.router)  # what photos, videos and calls would cost a month (mediaCostModel OFF)
from . import stream_margin as _stream_margin; app.include_router(_stream_margin.router)  # L1498 cost and margin per income stream (OFF)
from . import creator_affiliate as _creator_affiliate; app.include_router(_creator_affiliate.router)  # L1495 creator affiliate links (OFF, statement only, no payouts)
from . import rji_outreach as _rji_outreach; app.include_router(_rji_outreach.router)  # RAJI Outreach (OFF): drafts for businesses with a page gap, sent only on approval
from . import rji_leads as _rji_leads; app.include_router(_rji_leads.router)  # RAJI lead replies (OFF): a draft first message to a new lead, sent only on the owner's tap
from . import ato as _ato; app.include_router(_ato.router)  # staff unlock of a paused account (features.atoAdminUnlock, OFF)
from . import pulse_score as _pulse; app.include_router(_pulse.router)  # Pulse Score + Trust Horizon (41 decisions #36; features.pulseScore, trustHorizon, OFF)
from . import module_stats as _mst; app.include_router(_mst.router)  # item 34: use of each part of the app
from . import routes_roles; app.include_router(routes_roles.router)  # granular admin roles (Role Matrix)
from . import demo_seed; app.include_router(demo_seed.router)  # staging demo data (owner, sandbox only)
from . import pay_pages as _pay_pages; app.include_router(_pay_pages.router)  # PhonePe, Paytm, PayU: page, return and signed events
from . import sandbox as _sandbox; app.include_router(_sandbox.router)  # staging/dev money sandbox (SANDBOX_MONEY; refused in prod)
from .pay_orders import request_key as _pay_request_key, PayError as _PayError, pay_error_response as _pay_error_response
from . import pay_parts as _parts; app.include_router(_parts.router); from .pay_parts import wanted as _in_parts      # payParts (OFF)
app.add_exception_handler(_PayError, _pay_error_response)
from . import boot_bundle as _bb; _bb.install(app)  # bootstrapBundle (OFF): first-paint reads ride along with /bootstrap
from . import config_version_header as _cvh; _cvh.install(app)  # platform audit: open apps reload the config after an admin change
class _SandboxBase:
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http": r = Request(scope); _sandbox.remember_base(r); _pay_request_key.set(r.headers.get("idempotency-key", "")); _in_parts.set(r.headers.get("x-pay-parts") == "1")
        await self.app(scope, receive, send)
app.add_middleware(_SandboxBase)
from . import payouts; app.include_router(payouts.router)  # creator KYC + provider payouts (RazorpayX / Cashfree Payouts)
from . import makerchecker; app.include_router(makerchecker.router)  # maker-checker approvals for sensitive money actions
from . import routes_journal; app.include_router(routes_journal.router)  # double-entry journal: entries, trial balance, integrity, reversal, backfill
from . import place_prices as _places; app.include_router(_places.router)  # prices by place
from . import sales_report as _sales; app.include_router(_sales.router)  # audit C-72: sold by item and state
from . import shop_reports_more as _shop_reports_more  # noqa: F401  owner 27 Dec: more shop reports, its switch must be known from the start (bookingReports OFF, staff)
from . import sales_split as _sales_split; app.include_router(_sales_split.router)  # owner 27 Dec: sales by month, zone, place, step and plan; renewals ahead (salesSplit OFF, staff)
from . import routes_risk; app.include_router(routes_risk.router)  # MC7 fraud & financial risk flags, scan, review, auto payout holds
from . import settings_centre as _setc; app.include_router(_setc.router)  # the 24 kinds of settings, each with its one place (settingsCentre, OFF)
from . import risk_more  # noqa: F401,E402  more fraud warnings (bookings, drivers, invites, new accounts, staff; each OFF on the fraud page)
from . import risk_cases; app.include_router(risk_cases.router)  # owner 20 Dec: who works each flag + staff notes (riskCases, OFF)
from . import approval_flows; app.include_router(approval_flows.router)  # owner 20 Dec: approval steps on top of maker-checker (approvalFlows, OFF)
from . import config_propagation; app.include_router(config_propagation.router)  # owner 20 Dec: propagation board (configPropagation, OFF)
from . import routes_ranking; app.include_router(routes_ranking.router)  # feed v2 ranking, Not interested, why, admin ranking config
from . import routes_earn; app.include_router(routes_earn.router)  # LoopVib Earn: monetization approval, gifts, memberships, history
from . import routes_creator_money; app.include_router(routes_creator_money.router)  # PRD monetisation extras: tip jar goals, pause, refund policy, fan LTV, forecast (vlq #228)
from . import routes_advertisers; app.include_router(routes_advertisers.router)  # Adworks: business accounts, ad wallet, campaigns, delivery, review
from . import business_brands; app.include_router(business_brands.router)  # A01 several brands under one advertiser
from . import routes_subs; app.include_router(routes_subs.router)  # subscription lifecycle: cancel/resume/renew/grace/expiry/plan change
from . import creator_fees; app.include_router(creator_fees.router)  # R137 creator fees (OFF)
from . import creator_income; app.include_router(creator_income.router)  # longer and given memberships (memberTerms, memberGifts, OFF)
from . import routes_income; app.include_router(routes_income.router)  # creators' income: one engine (income.py), the page and the desk (incomePage, viewIncome, adShare, OFF)
from . import routes_books; app.include_router(routes_books.router)  # payout settlement, liability, statements, settlement reports
from . import routes_recon; app.include_router(routes_recon.router)  # payments reconciliation + refunds
from . import reach_stop; app.include_router(reach_stop.router)  # Vibe Reach one-press emergency stop (ads + promotions + campaign sends)
from . import recon_exceptions; app.include_router(recon_exceptions.router)  # reconciliation exceptions inbox (assign / note / resolve)
from . import loop_battles; app.include_router(loop_battles.router)  # Loop Battles (A/L3), features.loopBattles OFF
from . import loop_release; app.include_router(loop_release.router)  # PRD release: notes from reactions, public↔private link, Drop expiry (vlq #229)
from . import disputes; app.include_router(disputes.router)  # chargebacks: dispute → payout hold → won / lost (ledger reversal)
from . import user_themes; app.include_router(user_themes.router)  # APPEAR-3: personal colour studio (WCAG AA) + shareable themes
from . import ad_location; app.include_router(ad_location.router)  # R144 location for ads, opt-in (OFF)
from . import legal_drafts; app.include_router(legal_drafts.router)
from . import legal_versions; app.include_router(legal_versions.router)  # legal policies: second-person publish, acceptance by version  # vibeloop1 4 Dec: Privacy and Terms as unpublished CMS drafts for the lawyer
from . import media_ready; app.include_router(media_ready.router)  # gap L1544: uploads refused while they can't be processed (features.uploadHealthGate OFF)
from . import ad_pools; app.include_router(ad_pools.router)  # R170 (a): house and external campaigns on the one engine (features.adPools OFF)
from . import ad_zone_rules; app.include_router(ad_zone_rules.router)  # R170 (c): named ad zones (features.adZones OFF)
from . import ad_parts; app.include_router(ad_parts.router)  # 15 Dec: what worked, by day, area, look and group (adsDayReports OFF)
from . import ad_groups; app.include_router(ad_groups.router)  # L1549: ad groups (features.adGroups OFF)
from . import biz_webhooks; app.include_router(biz_webhooks.router)  # L277: outbound signed webhooks (features.bizWebhooks OFF)
from . import dev_docs; app.include_router(dev_docs.router)  # owner 20 Dec: developer page, docs only (devDocs, OFF)
from . import short_id as _sid, emergency; app.include_router(_sid.router); app.include_router(emergency.router)  # R138 short ID + emergency info (OFF)
from . import brand_desk; app.include_router(brand_desk.router)  # one section for each brand, REST_23 W 51
from . import access, people_groups, wallet; app.include_router(people_groups.router); app.include_router(access.router); app.include_router(wallet.router)  # R136 access resolver + wallet credits (OFF)
from . import marketing_plans; app.include_router(marketing_plans.router)  # R136 item 5 (OFF)
from . import access_requests; app.include_router(access_requests.router)  # R136 item 3: asking for a feature (OFF)
from . import studio_write; app.include_router(studio_write.router)  # R132 writing help (features.studioWrite, OFF)
from . import studio_jobs; app.include_router(studio_jobs.router); from . import studio_project; app.include_router(studio_project.router); from . import studio_smart; app.include_router(studio_smart.router); from . import studio_desk; app.include_router(studio_desk.router); from . import studio_templates; app.include_router(studio_templates.router)  # R132 Studio job queue (features.studioJobs, OFF)
from . import safety_words; app.include_router(safety_words.router)   # R127 word check of public text, for staff review
from . import safety_rules; app.include_router(safety_rules.router); from . import suspend_days, device_block, join_alerts, near_copies, live_counts, business_notify  # noqa: E702,F401  (here, so that their switches exist from the start)  R132 safety rules, alerts, actions (features.safetyRules, OFF), suspensions with an end (suspendDays, OFF)
from . import message_info; app.include_router(message_info.router)  # R114 port: message info (features.messageInfo, OFF)
from . import routes_password; app.include_router(routes_password.router)  # change and reset a password (features.passwordChange, OFF)
from . import related_posts; app.include_router(related_posts.router)  # G17 more like this (features.relatedPosts, OFF)
from . import social_more; app.include_router(social_more.router)  # six features people know from other apps (vibeloop6, OFF)
from . import chosen_posts; app.include_router(chosen_posts.router)  # Drops and Flicks for chosen people (vibeloop6, OFF)
from . import contact_match; app.include_router(contact_match.router)  # O3 people by phone number (features.contactMatch, OFF)
from . import connections; app.include_router(connections.router)  # R172 Friends & Connections (features.connectionsCenter, OFF)
from . import group_stickers; app.include_router(group_stickers.router)  # L736 Inside Joke: a group's own sticker labels (features.groupStickers, OFF)
from . import comment_rules; app.include_router(comment_rules.router)
from . import colour_search; app.include_router(colour_search.router)
from . import routes_installs; app.include_router(routes_installs.router)
from . import ad_numbers  # noqa: F401  registers its switch
from . import r72_parts  # noqa: F401  R72 slice 3 screen parts, each OFF
from . import photo_tags; app.include_router(photo_tags.router)
from . import product_variants; app.include_router(product_variants.router)  # R72 product colours (features.productVariants, OFF)
from . import sealed_sender; app.include_router(sealed_sender.router)  # L1514 sealed sender (features.sealedSender, OFF)
from . import franking; app.include_router(franking.router)  # L1531 proven reports of sealed messages (features.messageFranking, OFF)
from . import reposts; app.include_router(reposts.router)  # R72 reposts only when the author allows (features.reposts, OFF)  #  # R72 tag people on a photo, approve before showing (features.photoTags, OFF)
from . import face_lenses  # noqa: F401  face tints: switches only, the face is found on the phone (features.faceLenses, OFF)
from . import media_library; app.include_router(media_library.router)  # R179 Media Library list (features.mediaLibrary, OFF) + the player and downloads switches
from . import wm_copy  # noqa: F401  registers its switch
from . import group_notices  # noqa: F401  registers its switch
from . import blink_limits; app.include_router(blink_limits.router)
from . import rising; app.include_router(rising.router)
from . import indic_search  # noqa: F401  its switch
from . import voice_effects; app.include_router(voice_effects.router)
from . import job_expire  # noqa: F401  its switch
from . import feed_stats; app.include_router(feed_stats.router)
from . import store_revoke; app.include_router(store_revoke.router)
from . import search_pause; app.include_router(search_pause.router)
from . import error_codes; error_codes.install(app)
from . import business_site; app.include_router(business_site.router)
from . import account_kinds; app.include_router(account_kinds.router)  # what each kind of account gets: read only
from . import biz_webpage, biz_extra; app.include_router(biz_webpage.router); app.include_router(biz_extra.router)  # a business's website page; suppliers, places, "I am coming" (bizWebPage, bizSuppliers, bizPlaces, bizEvents, OFF)
from . import biz_kit; app.include_router(biz_kit.router)  # reorder, health, season tips, card kit (bizReorder, bizHealth, bizSeasonTips, bizCardKit, OFF)
from . import biz_growth; app.include_router(biz_growth.router)  # referral, customers, automation (bizReferral, bizBuyers, bizAutomation, OFF)
from . import blink_order; app.include_router(blink_order.router)
from . import ideas; app.include_router(ideas.router)
from . import flashcards; app.include_router(flashcards.router)
from . import notif_reset; app.include_router(notif_reset.router)
from . import notify_look; app.include_router(notify_look.router)  # owner GO 15 Dec: LoopVib notifications (features.notifyLook, OFF)
from . import conv_merge  # noqa: F401  two changes to one chat at the same moment: both stay
from . import routes_app_feedback; app.include_router(routes_app_feedback.router)
from . import passkeys; app.include_router(passkeys.router)  # A11 passkey sign-in (features.passkeys, OFF)
from . import trusted_devices; app.include_router(trusted_devices.router)  # R114 port: CAT10K M027 trusted devices (checkup = Vibe Shield)
from . import geo_india_ready; app.include_router(geo_india_ready.router)
from . import quest_checkin; app.include_router(quest_checkin.router)
from . import vibequest; app.include_router(vibequest.router)  # R167.11 VibeQuest missions (features.vibeQuest, OFF)
from . import vibe_sphere; app.include_router(vibe_sphere.router)  # R167.2 VibeSphere (features.vibeSphere, OFF)  # R167.11 VibeQuest check-ins (features.vibeQuest, OFF)  # R114 port: two staff declare the place list ready (location_gate asks it)
from . import vibe_bridge; app.include_router(vibe_bridge.router)  # R167.19 VibeBridge (features.vibeBridge, OFF)
from . import routes_analytics; app.include_router(routes_analytics.router)  # DAU/WAU/MAU, retention, funnel
from . import routes_highlights; app.include_router(routes_highlights.router)  # Blink archive + profile highlights
from . import post_tags as _post_tags  # noqa: F401  R104: post_tags table + its flush hook (kept with posts.tags)
from . import routes_search2; app.include_router(routes_search2.router)  # search v2: fuzzy people, hashtags, Loops/Hoods, suggest, history
from . import routes_insights; app.include_router(routes_insights.router)  # creator analytics + privacy dashboard
from . import routes_wellbeing; app.include_router(routes_wellbeing.router)  # wellbeing: limits, bedtime, quiet, usage
from . import routes_copyright; app.include_router(routes_copyright.router)  # copyright notice-and-takedown
from . import routes_blink_stickers; app.include_router(routes_blink_stickers.router)  # interactive Blink stickers
from . import routes_ledger; app.include_router(routes_ledger.router)  # commission rules + creator ledger (LoopVib Earn)
from . import maker; app.include_router(maker.router)  # Design maker + Story maker (owner 13 Dec), OFF
from . import design_library; app.include_router(design_library.router)  # ready-made designs for the Design maker (features.designLibrary, OFF)
from . import travel_lines; app.include_router(travel_lines.router)  # metro and bus lines, an optional live feed (travelLines, travelLive, travelBookLinks: OFF)
from . import travel_status; app.include_router(travel_status.router)  # owner 20 Dec: live train status + fares, booking provider (travelPnr, travelBooking: OFF; keys in Plugs)
from . import trip_go; app.include_router(trip_go.router)  # ways to go between two places, without any key (features.travelGo, OFF)
from . import city3d; app.include_router(city3d.router)  # VibeMap in 3D and map videos (features.travelCity3d, travelMapVideo, OFF)
from . import clean_saves; app.include_router(clean_saves.router)  # saving without the watermark: free, by plan or paid (features.cleanSaves, OFF)
from . import ad_pictures; app.include_router(ad_pictures.router)  # Ad pictures and short ad videos (features.adPictures, adPictureVideo, OFF)
from . import maker_video; app.include_router(maker_video.router)  # Story slides as a 60-second video (features.storyVideo, OFF)
from . import biz_stamps; app.include_router(biz_stamps.router)  # Stamp card for a shop's customers (features.bizStampCard, OFF)
from . import family_shield, biz_winback, biz_visits  # Family Scam Shield, Win back, QR to shop visits (features.familyShield, bizWinBack, bizQrVisits, all OFF)
for _m in (family_shield, biz_winback, biz_visits): app.include_router(_m.router)
from . import biz_plan as _biz_plan; app.include_router(_biz_plan.router)  # a business plans one message for customers who agreed; a second person says yes (bizMessagePlan, OFF)
from . import biz_week as _biz_week; app.include_router(_biz_week.router)  # one week of a business on one page; the writer's own check of an ad (bizWeek, adPreCheck, OFF)
from . import travel; app.include_router(travel.router)  # R154 places and travel, OFF
from . import trips; app.include_router(trips.router)  # R154 trips, OFF
from . import trip_route, trip_local, trip_extras, photo_maker, my_style; [app.include_router(x.router) for x in (trip_route, trip_local, trip_extras, photo_maker, my_style)]  # directions by vehicle and trip cost (owner 14 Dec), OFF
from . import travel_search; app.include_router(travel_search.router)  # VibeMap places by name, for you, in plain words, OFF
from . import vibemap; app.include_router(vibemap.router)  # VibeMap control centre + Google Maps as a second source, OFF
from . import travel_guide; app.include_router(travel_guide.router)  # R154 area guide, alerts, day plans, OFF
from . import routes_places; app.include_router(routes_places.router)  # Places: Google Maps search/preview, nearby (features.places)
from . import moments; app.include_router(moments.router)  # Moments/Sparks: names, show time, replays, shorter Moods (vlq #335)
from . import filter_catalog; app.include_router(filter_catalog.router)  # one filter catalog: preview filters + lenses + magic filters (features.filterCatalog, OFF)
from . import magic_filters; app.include_router(magic_filters.router)  # magic filters baked by FFmpeg (vlq #329, features.magicFilters)
from . import text_styles; app.include_router(text_styles.router)  # fonts, text styles, icons, own fonts (features.magicFonts, OFF)
from . import magic_edit; app.include_router(magic_edit.router)  # Magic Edit: eraser, remove and fix text, sizes (features.magicEdit, OFF)
from . import hls; app.include_router(hls.router)  # HLS renditions (EM-18-020, features.hlsRenditions)
from . import follow_lists; app.include_router(follow_lists.router)  # followers / following lists (EM-17-086/087)
from . import gif_library; app.include_router(gif_library.router)  # GIFs from uploads only, shared pack is moderated (EM-12-017, features.gifLibrary)
from . import service_status; app.include_router(service_status.router)  # EM-17-128 public service status + staff notices
from . import speech; app.include_router(speech.router)  # voice typing via self-hosted whisper (EM-09-003, features.speechInput)
from . import local_ai; app.include_router(local_ai.router)  # self-hosted read aloud (Piper) + translation (LibreTranslate), off by default
from . import avatar_maker; app.include_router(avatar_maker.router)  # R164 avatar maker (features.avatarMaker, OFF)
from . import spotlight; app.include_router(spotlight.router)  # R164 Spotlight (features.spotlight, OFF)
from . import vibe_id; app.include_router(vibe_id.router)  # R167-01 VibeID (features.vibeId, OFF)
from . import vibe_constellation; app.include_router(vibe_constellation.router)  # R167-04 (features.vibeConstellation, OFF)
from . import vibe_trace; app.include_router(vibe_trace.router)  # R167-07 (features.vibeTrace, OFF)
from . import vibe_capsule_place; app.include_router(vibe_capsule_place.router)  # R167-08 place capsules (features.vibeCapsulePlace, OFF); before vibe_capsule: /vibe-capsules/place
from . import vibe_capsule; app.include_router(vibe_capsule.router)  # R167-08 (features.vibeCapsule, OFF)
from . import vibe_echo; app.include_router(vibe_echo.router)  # R167-09 (features.vibeEcho, OFF)
from . import mood_archive; app.include_router(mood_archive.router)  # old Moods, the person's own only (features.moodArchive, OFF)
from . import vibe_archive; app.include_router(vibe_archive.router)  # R167-10 (features.vibeArchive, OFF)
from . import vibe_flow; app.include_router(vibe_flow.router)  # R167-15 (features.vibeFlow, OFF)
from . import vibe_stage; app.include_router(vibe_stage.router)  # R167-16 (features.vibeStage, OFF)
from . import snap_score; app.include_router(snap_score.router)  # R164 snap score (features.snapScore, OFF, adults only)
from . import routes_vitals; app.include_router(routes_vitals.router)  # Vitals: real system health for Admin → Vitals (ops.read)
from . import ads_delivery; app.include_router(ads_delivery.router)   # R114 port: why an ad did or did not show
from . import what_next; app.include_router(what_next.router)  # audit A/L2 viewer picks the next video (OFF)
from . import ghost_mood  # noqa: F401  audit A/MO7 Ghost Mood switch (OFF)
from . import passport; app.include_router(passport.router)  # Creator Passport (OFF)
from . import profile_song; app.include_router(profile_song.router)  # audit A/P4 profile song (OFF)
from . import profile_theme; app.include_router(profile_theme.router)  # audit A/P2 profile looks (OFF)
from . import app_switches  # noqa: F401  switches of app-only parts (OFF)
from . import transparency; app.include_router(transparency.router); app.include_router(transparency.site)  # audit A/L3 public transparency report (OFF)
from . import public_site, business_site; app.include_router(public_site.router); app.include_router(public_site.me_router)
from . import site_extras; app.include_router(site_extras.router); app.include_router(site_extras.site)
from . import landing_extras; app.include_router(landing_extras.router)   # vl9 22 Dec: website counter, languages, stories (each OFF)
from . import sites as _sites; app.include_router(_sites.router); app.include_router(_sites.site)
from . import sites_manager as _sm; app.include_router(_sm.router); app.include_router(_sm.site)
from . import links_more as _lm; app.include_router(_lm.router)  # vl9 21 Dec: website ideas, each OFF  # public website (SEO/GEO) under /_site + /me/seo
from . import web_views; app.include_router(web_views.router)  # web opens of a Drop, for its author (features.publicSite.views, OFF)
from . import media_scope  # noqa: F401  piece two: its before_flush listener narrows in the same transaction
from . import media_cases; app.include_router(media_cases.router)  # evidence and proofs: each through its own case, never by a link
from . import routes_lifereel; app.include_router(routes_lifereel.router)  # LifeReel: personal history, PDF + share (features.lifeReel)
from . import routes_signals; app.include_router(routes_signals.router)  # Pulse Signals: post views + watch time (features.watchEvents)
from . import sound_clip; app.include_router(sound_clip.router)  # Soundlab: crop songs, video to audio (OFF); before /sounds/{id}
from . import routes_sounds; app.include_router(routes_sounds.router)  # Soundboard: sound catalogue, sound pages, Sound Library (features.sounds)
from . import film_songs; app.include_router(film_songs.router)  # film songs under a music company's licence (features.filmSongs, OFF)
from . import routes_recovery; app.include_router(routes_recovery.router)  # email change + staff-assisted account recovery
from . import own_email; app.include_router(own_email.router)  # a phone-only account proves its own address
from . import routes_channels; app.include_router(routes_channels.router)  # Hush broadcast channels (features.broadcastChannels)
from . import channel_threads as _chan_threads; app.include_router(_chan_threads.router)  # comments under channel posts (channelThreads, OFF)
from . import channel_stats as _chan_stats; app.include_router(_chan_stats.router)  # channel numbers for the owner (channelStats, OFF)
from . import models_onetap, routes_onetap_orders; app.include_router(routes_onetap_orders.router)  # noqa: F401  # models_onetap registers its tables with the models on import. OneTap orders (all switches off; nothing is connected)
from . import account_notices, family_people, group_kinds; app.include_router(account_notices.router); app.include_router(family_people.router)  # noqa: F401 (group_kinds puts its switch in the list)  # what people are told about their account (accountNotices, OFF); a family of people (familyPeople, OFF)
from . import own_people; app.include_router(own_people.router)  # for my family, order together, my food choices and the way to my door (ownFamily, ownTogether, ownNotes, ownLost: OFF)
from . import own_raji; app.include_router(own_raji.router)  # RAJI for them, lunch week, a store's one list, how videos did (all OFF); before own_apps: /own-apps/ask
from . import own_plans; app.include_router(own_plans.router)  # a dish on a video, an event plan, a trip with friends (OFF)
from . import own_apps; app.include_router(own_apps.router)  # the owner's own apps: open, join, their orders and jobs (ownApps, OFF)
from . import onetap_requests; app.include_router(onetap_requests.router)  # One Tap requests to LoopVib businesses: flights, hotels, grocery, gifts, parcel, deals (all OFF)
from . import price_compare; app.include_router(price_compare.router)  # R143 price compare + partner product reviews (both off)
from . import routes_worthit; app.include_router(routes_worthit.router)  # WorthIt (features.worthit, worthitReviews: both off)
from . import routes_shoptags; app.include_router(routes_shoptags.router)  # shopping tags on Drops (features.shoppingTags)
from . import routes_device_login; app.include_router(routes_device_login.router)  # sign in with a code / approval from a signed-in device
from . import botcheck; app.include_router(botcheck.router)  # sign-up bot check: GET /auth/challenge
from . import routes_account_mode; app.include_router(routes_account_mode.router)  # HGV2-02 general/professional/organisation + Hush/Glow + work switch
from . import routes_pro_profile; app.include_router(routes_pro_profile.router)  # HGV2-03 professional profile + verification desk
from . import routes_org; app.include_router(routes_org.router)  # HGV2-04 organisation workspace on the business account
from . import models_hiring  # noqa: E402,F401  hiring tables
from . import routes_hiring; app.include_router(routes_hiring.router)  # HGV2-19/20 hiring: jobs, applications, pipeline, reports
from . import routes_meetings; app.include_router(routes_meetings.router)  # HGV2-21 official meetings + interviews
from . import loop_sessions; app.include_router(loop_sessions.router)  # R155 shared sessions (OFF)
from . import loop_quiz; app.include_router(loop_quiz.router)  # R155 LearnLive quizzes (OFF)
from . import loop_posts; app.include_router(loop_posts.router)  # R155 shared posts (OFF)
from . import loop_help, loop_queue; app.include_router(loop_help.router); app.include_router(loop_queue.router)  # R155 SafeCircle, QueueLive (OFF)
from . import loop_alerts; app.include_router(loop_alerts.router)  # R155 alerts for new public ones (OFF), numbers for staff
from . import loop_chat; app.include_router(loop_chat.router)  # R155 tasks, approvals and expense reminders in a chat (OFF)
from . import routes_services; app.include_router(routes_services.router)  # EM-21-013 professional service offerings → meeting bookings
from . import routes_company_enquiry; app.include_router(routes_company_enquiry.router)  # EM-15-011 business enquiry form
from . import routes_directory; app.include_router(routes_directory.router)  # EM-11-017 regional business directory
from . import routes_business_buzz; app.include_router(routes_business_buzz.router)  # SOC-125 Local Business Buzz
from . import routes_pro_hub; app.include_router(routes_pro_hub.router)  # EM-15-001 professional hub
from . import routes_qr; app.include_router(routes_qr.router)  # HGV2-09 scoped QR invite tokens (features.qrTokens)
from . import media_rights; app.include_router(media_rights.router)  # §5 media downloads + watermark-free/UHD entitlements (features.mediaDownloads)
from . import badges; app.include_router(badges.router)  # #348 verification badge types (admin on/off, paid review SKU off)
from . import motion_cfg; app.include_router(motion_cfg.router)  # 266-place motion & graphics (owner approved 28 Nov)
from . import live_page; app.include_router(live_page.router)
from . import me3d_page; app.include_router(me3d_page.router)  # my 3D person (owner 27 Dec): one page in the same locked view, OFF  # the live engines (owner 26 Dec): the page the app shows in a locked view, all OFF
from . import effects_engine; app.include_router(effects_engine.router); from . import playable_ad; app.include_router(playable_ad.router)  # effects engine (owner yes 26 Dec): effectsEngine, adEffects, all OFF
from . import vibemarks; app.include_router(vibemarks.router)  # R166 VibeMarks: one VL_* mark library + admin drafts/publish/rollback (features.vibeMarks, OFF)
from . import creator_team; app.include_router(creator_team.router); from . import creator_deals, creator_peers; app.include_router(creator_deals.router); app.include_router(creator_peers.router); from . import brand_cross; app.include_router(brand_cross.router); from . import creator_rewards; app.include_router(creator_rewards.router)  # gap L1557 creator team roles (features.creatorTeams, OFF)
from . import biz_inbox; app.include_router(biz_inbox.router)  # 41 decisions #31: shared business inbox (features.bizInbox, OFF)
from . import drop_series; app.include_router(drop_series.router)  # gap L850 creator series (features.dropSeries, OFF)
from . import sticker_store; app.include_router(sticker_store.router)  # gap L199 sticker store (features.stickerStore, OFF; no packs until the admin uploads art)
from . import vibe_forge; app.include_router(vibe_forge.router)  # R167-06 VibeForge roles: may_edit() for co-editing (features.vibeForge, OFF)
from . import loop_seasonal  # noqa: F401  festival Loop templates follow the admin festival theme (features.loopSeasonal, OFF)
from . import chat_gestures  # noqa: F401  double tap and pull to reply (chatDoubleTap, chatPullReply), OFF
from . import r171_make  # noqa: F401  R171 Make/camera/editor switches (tab vibeloop6), all OFF
from . import looks_meta  # noqa: F401  registry rows + per-person off for look switches (admin-switch audit)
from . import low_battery  # noqa: F401  low-battery mode switch (features.lowBatteryMode, OFF)
from . import map_shapes  # noqa: F401  drawn map areas for zones (features.mapZones, OFF)
from . import admin_layout_v2  # noqa: F401  Admin Manager V2 layout switch (OFF; the owner turns it on)
from . import routes_keys; app.include_router(routes_keys.router)  # All Keys: one inventory of every key (owner 27 Nov)
from . import raji_meaning as _raji_meaning  # noqa: F401  RAJI finds my notes by other words (rajiMeaning, OFF): the switch is there from the start
from . import key_notice as _key_notice  # noqa: F401  a notice before the last day of a key (keyNotices, OFF)
from . import admin_exact as _admin_exact; app.include_router(_admin_exact.router)  # one account or order by its ID (adminFindById, OFF)
from . import routes_deactivate; app.include_router(routes_deactivate.router)  # EM-17-044 temporary deactivation, reactivate on sign-in
from . import link_safety; app.include_router(link_safety.router)  # curated #016 safe links: staff blocklist (checks run on device)
from . import routes_admin_extras; app.include_router(routes_admin_extras.router)  # CAT10K admin: audit/roles CSV, warn user, cache stats
from . import routes_transfers; app.include_router(routes_transfers.router)  # HGV2-16 folder transfers + per-account caps/quota
from . import staff_security; app.include_router(staff_security.router)  # EM-19 staff scope, session lifetime, IP allow-list, break-glass
from . import refresh_tokens; app.include_router(refresh_tokens.router)  # EM-20-006 refresh-token rotation + reuse detection
from . import studio_fx; app.include_router(studio_fx.router)  # Studio FFmpeg effects: audiogram, image-to-motion, freeze, lower third, counter, EDL export (features.videoRender)
from . import layer_export; app.include_router(layer_export.router)  # R187 layers burned into exported photos (features.exportLayers, OFF)
from . import hush_touch; app.include_router(hush_touch.router)  # a Mood made by hand, replies to a Mood, drag to share (moodByHand, moodReplies, dragShare), OFF
from . import chat_markup; app.include_router(chat_markup.router)  # L1706 draw on a photo before sending it in a chat (features.chatMarkup, OFF)
from . import routes_em12; app.include_router(routes_em12.router)  # EM-12 Hush gaps: live @ID check, Vibe reactions
from . import routes_creator_tools; app.include_router(routes_creator_tools.router)  # Creator PRD tools without AI (features.creatorTools)
from . import city_live; app.include_router(city_live.router)  # street stage, fan river, one window (all OFF)
from . import routes_live; app.include_router(routes_live.router)  # #97 Glow Live on the self-hosted SFU (screens.Live)
from . import group_call_rooms; app.include_router(group_call_rooms.router)  # #298 group-call lobby, host controls, screen share, SFU above 6
from . import all_business as _all_business; app.include_router(_all_business.router)  # all kinds of business in one list (businessList OFF)
from . import site_check as _site_check; app.include_router(_site_check.router)  # Check my website, only with proof (siteCheck OFF)
from . import lead_more as _lead_more; app.include_router(_lead_more.router)  # tags, tasks, one person in two forms, undo (leadMore OFF)
from . import routes_leadforms; app.include_router(routes_leadforms.router)  # HGV2-13 lead forms (features.leadForms)
from . import device_handoff; app.include_router(device_handoff.router)  # owner 12 Dec (e): send to my devices (deviceHandoff OFF)
from . import device_qr_pair; app.include_router(device_qr_pair.router)  # owner 12 Dec (e): sign the web app in by QR from your phone (qrPair OFF)
from . import reel_suggest; app.include_router(reel_suggest.router)  # owner 12 Dec (c): reel hashtag/caption suggestions (reelSuggest OFF)
from . import script_together; app.include_router(script_together.router)  # L1257 Script Together (scriptTogether OFF)
from . import lead_billing as _lead_billing; app.include_router(_lead_billing.router)  # #347 lead billing, join caps, limits
from . import lead_price as _lead_price; app.include_router(_lead_price.router)  # lead price rules + revenue by source (leadPriceRules OFF)
from . import routes_invoice_register as _inv_reg; app.include_router(_inv_reg.router)  # R193 invoice register (invoiceRegister, OFF)
from . import tax_rules as _tax_rules, payout_tax as _payout_tax; app.include_router(_tax_rules.router); app.include_router(_payout_tax.router)
from . import early_access as _early; app.include_router(_early.router)  # L1415 creator early access (earlyAccess, OFF)  # owner decision 2: TDS/TCS, SAC, promo credit (taxRules, OFF)
from . import shop_shipping as _shop_ship; app.include_router(_shop_ship.router)  # owner decision 5: delivery of chat orders + seller KYC (shopShipping, OFF)
from . import shop_proof as _shop_proof; app.include_router(_shop_proof.router)  # owner 16 Dec: packing photos and the buyer's answer (orderProof, OFF)
from . import shop_print as _shop_print; app.include_router(_shop_print.router)  # owner 16 Dec: printing and Xerox at a store (shop + shopPrint, OFF)
from . import plan_pause as _plan_pause, buyer_gst as _buyer_gst, debit_notes as _debit_notes; app.include_router(_plan_pause.router); app.include_router(_buyer_gst.router); app.include_router(_debit_notes.router)  # OFF
from . import audit_fields as _audit_fields, pay_standing as _pay_standing; assert _audit_fields and _pay_standing      # auditFields (OFF): the action log with fields of its own
from . import money_match as _money_match; app.include_router(_money_match.router)  # payMatch (OFF)
from . import pay_more as _pay_more; app.include_router(_pay_more.router)  # events, files, month close (PAYMENTS_GAPS_16DEC)
from . import company_account as _company_account; app.include_router(_company_account.router)  # owner 16 Dec: all income goes to the company's own account
from . import own_bills as _own_bills; app.include_router(_own_bills.router)  # one list of bills: our apps and the shop (ownBills OFF)
from . import transactions as _transactions; app.include_router(_transactions.router)  # Z3: every payment with its bill (transactions, billPhoto, billSend, billHush OFF)
from . import money_bills as _money_bills, money_book as _money_book, brand_books as _brand_books; app.include_router(_money_bills.router); app.include_router(_money_book.router); app.include_router(_brand_books.router)  # modules 47, 57, 59: money books, bills of a business, one report over our brands (moneyBook, moneyTogether, bizBills, bizBillsMail, brandBooks, OFF)
from . import second_copy as _second_copy; app.include_router(_second_copy.router)  # ENT-10: backups in a second place (OFF)
from . import pay_live as _pay_live; app.include_router(_pay_live.router)  # owner 13 Dec: live customer payments refused until the owner allows them
from . import password_forgot as _password_forgot; app.include_router(_password_forgot.router)  # vl5 audit #31: forgot password by code (features.forgotPassword, OFF)
from . import lead_invites as _lead_invites; app.include_router(_lead_invites.router)  # bulk group invitations from lead forms (accept/decline, ≤1,000 per batch)
from . import routes_sealed; app.include_router(routes_sealed.router)  # #54 Sealed E2EE key directory (features.sealed)
from . import e2ee_devices; app.include_router(e2ee_devices.router)  # R164 linked devices: a new one reads E2EE chats once a trusted one confirmed it (features.e2eeDeviceCheck OFF)
from . import routes_blueprint; app.include_router(routes_blueprint.router)  # EM-03 Blueprint server-driven screens (features.blueprint)
from . import push_report; app.include_router(push_report.router)  # delivery report of notices on phones
from . import deadletter; app.include_router(deadletter.router)  # EM-21-031 dead-letter queue (admin list / retry / drop)
from . import ai_label; app.include_router(ai_label.router)  # ONE LIST 1507 AI-made label (features.aiLabels)
from . import call_links; app.include_router(call_links.router)  # EM-12-043 Hush call links (features.callLinks)
from . import routes_shield; app.include_router(routes_shield.router)  # EM-14-006 Vibe Shield privacy & safety checkup
from . import interactions as _interactions; app.include_router(_interactions.router)  # R44 items 6–7: switches (ON) + per-Drop off (OFF) + postDefaults
from . import screen_protect; app.include_router(screen_protect.router)  # R44 item 3 screenshot protection per mode (off by default)
from . import comfort_sync; app.include_router(comfort_sync.router)  # curated P19 accessibility choices follow the person (features.comfortSync OFF)
from . import chat_privacy; app.include_router(chat_privacy.router)  # R44 item 4 chat privacy mode: bounds, status, sweep, audited holds
from . import public_groups; app.include_router(public_groups.router)  # R44 item 2 public groups (features.publicGroups OFF): discover, join, bans
from . import game_rounds; app.include_router(game_rounds.router)  # R78 knowledge and logic rounds inside games (features.gameRounds OFF)
from . import routes_learn_route; app.include_router(routes_learn_route.router)  # R186 Learn Route categories and listings (learnRoute, OFF)
from . import routes_ad_qr; app.include_router(routes_ad_qr.router)  # Brand QR Connect (adworks.qrConnect, OFF)
from . import routes_experiment_log; app.include_router(routes_experiment_log.router)  # L1644 experiment log (experimentLog, OFF)
from . import made_games as _made_games; app.include_router(_made_games.router)  # before chat_games: /games/{gid} would take /games/made
from . import chat_games; app.include_router(chat_games.router)  # R44 item 8 / R51 games in chats (features.chatGames OFF)
from . import arcade as _arcade; app.include_router(_arcade.router)  # Highway Dash, Signal Express, Akhada Bout (OFF): minutes a day and age.
from . import games_tuning as _gtune; app.include_router(_gtune.router)  # R79 admin-only difficulty tuning (never sent to the app)
from . import game_history; app.include_router(game_history.router)  # R78 match history (features.gameHistory OFF)
from . import game_play; app.include_router(game_play.router)  # R77 real-time ticks, host snapshot, matchmaking (on game_sessions)
from . import video_edit; app.include_router(video_edit.router)  # R49 edit document (features.videoTimeline OFF) + SRT/VTT (features.captionExport OFF)
from . import dual_camera; app.include_router(dual_camera.router)  # M15 (features.dualCamera OFF)
from . import ai as _ai; app.include_router(_ai.router)  # R71 own small models: registry, gate, activate, rollback (all OFF)
from . import ai_suggest  # noqa: F401  R71 people-you-may-know (features.ai_suggest, OFF)
from . import ai_fraud, ai_spam  # noqa: F401  R71 order of fraud flags, spam comments (features.ai_fraud, features.ai_spam, OFF); loaded here so the AI models page lists them
from . import ai_feed  # noqa: F401  R71 learned feed weights (features.ai_feed, OFF)
from . import ai_abuse  # noqa: F401  R71 hurtful-comment fold (features.ai_abuse, OFF)
from . import ai_saathi  # noqa: F401  R71 Saathi model (registers features.ai_saathi, OFF)
from . import public_help_ask; app.include_router(public_help_ask.router)  # owner 4 Dec: landing AI help box from our help articles (features.landingHelpAsk OFF)
from . import ai_search; app.include_router(ai_search.router)  # R71 click-trained Glow search order (features.ai_search OFF)
from . import competitions; app.include_router(competitions.router)  # R78 competitions, badges, Gaming Passport (features.competitions/passport OFF)
from . import ai_signup; app.include_router(ai_signup.router)  # R71 sign-up spam score → staff review (features.ai_signup OFF)
from . import media_helpers; app.include_router(media_helpers.router)  # R71 area 12: cover candidates (features.mediaHelpers OFF)
from . import green_screen; app.include_router(green_screen.router)  # green screen (features.greenScreen, OFF; owner 5 Dec)
from . import slow_magic; app.include_router(slow_magic.router)  # Slow Magic (features.slowMagic, OFF; gap L1107)
from . import loop_magic; app.include_router(loop_magic.router)  # Loop Magic (features.loopMagic, OFF; gap L948)
from . import video_ops; app.include_router(video_ops.router)  # R49 automatic edit suggestions (silence, scenes; OFF) + usage
from . import dubbing; app.include_router(dubbing.router)  # R49/R125 dubbing with our own models (autoDub, OFF)
from . import post_insights; app.include_router(post_insights.router)  # R53 time-based reach per Drop, growth, audience quality (OFF)
from . import routes_connect; app.include_router(routes_connect.router)  # EM-10 Vibe Connect: provider policies, routes, emergency off, usage
from . import promo_links; app.include_router(promo_links.router)  # EM-16-011 promotional short links /l/{code} (off by default)
from . import my_algorithm; app.include_router(my_algorithm.router)  # Your algorithm: topics people want more or less of (features.myAlgorithm, OFF)
from . import glow_discovery; app.include_router(glow_discovery.router)  # V2 F002 TimeBox + F015 Discovery Reset (vlq #349)
from . import glow_asks; app.include_router(glow_asks.router)  # V2 F008 Community Questions + F012 Creator Requests (vlq #349)
from . import glow_trails; app.include_router(glow_trails.router)  # V2 F003 LoopTrail + F011 Skill Journey (vlq #349)
from . import glow_premiere; app.include_router(glow_premiere.router)  # V2 F014 Community Premiere (vlq #349)
from . import routes_brand_enquiry; app.include_router(routes_brand_enquiry.router)  # EM-13-112 brand enquiry forms ("Work with me")
from . import routes_post_kinds; app.include_router(routes_post_kinds.router)  # EM-13-008/009 question + link posts (features.questionPosts / linkPosts, off by default)
from . import duress; app.include_router(duress.router)  # ONE LIST 192: decoy PIN for Hush (features.duressPin, off by default)
from . import link_preview; app.include_router(link_preview.router)  # ONE LIST 191: link previews fetched by the server, SSRF-safe (features.linkPreviews, off by default)
from . import onboarding_art; app.include_router(onboarding_art.router)  # EM-04-028 onboarding illustrations
from . import voice_consent; app.include_router(voice_consent.router)  # EM-09-048 Saathi voice consent (features.saathiVoice; no voice processing)
from . import routes_loop_extras; app.include_router(routes_loop_extras.router)  # Creator PRD Loop extras: Q&A, notes, exit, thanks, report, heatmap, join requests (features.loopExtras)
from . import routes_my_orders; app.include_router(routes_my_orders.router)  # EM-17-110/111/113 my payments: history, status, receipt, safe retry
from . import routes_reach_overview; app.include_router(routes_reach_overview.router)  # EM-16-001 Vibe Reach overview (read-only over Adworks + promotions + notify)
from . import safe_search; app.include_router(safe_search.router)  # EM-13-098 safe search (features.safeSearch, off by default)
from . import routes_soc_originals; app.include_router(routes_soc_originals.router)  # SOC originals: Secret Cheer, First 100 Club, Color Day, 60-Second Fame (features.socOriginals)
from . import monetize_eligibility; app.include_router(monetize_eligibility.router)  # EM-13-115 monetization eligibility criteria + self-check
from . import me_links; app.include_router(me_links.router)  # /me/media-prefs (Vibe Lite, features.vibeLite OFF) + /links/resolve (vibeloop8)
from . import glow_library; app.include_router(glow_library.router)  # V2 F021 Library: history, saved (features.library, vlq #371)
from . import job_board; app.include_router(job_board.router); app.include_router(job_board.staff)  # R90 jobs marketplace + interviews (features.jobs, OFF; vibeloop8)
from . import credits; app.include_router(credits.router)  # R90 credits wallet: points only, never money (features.credits, OFF; vibeloop8)
from . import group_perms; app.include_router(group_perms.router)  # owner 14 Dec: who may post, add and invite in groups and Hoods (groupPermissions, hoodPermissions, groupAddChoice OFF)
from . import hood_plus; app.include_router(hood_plus.router)  # audit A HD2/HD4/HD5: Hood rules re-accept, events + RSVP, reputation (features.hoodPlus OFF; vibeloop8)
from . import assessments; app.include_router(assessments.router); app.include_router(assessments.staff)  # R78 Assessment Centre (features.assessments OFF; 18+; vibeloop8)
from . import notice_words; app.include_router(notice_words.router)  # C/77: staff change the words of money and plan notices (vibeloop5)
from . import site_look; app.include_router(site_look.router)  # C/79: banner, links and search details per website
from . import look_versions; app.include_router(look_versions.router)  # 27 Dec: versions of a website's look (lookVersions, OFF)
from . import call_extras; app.include_router(call_extras.router)  # messages and emoji during a call: switches (OFF), the admin's emoji
from . import call_summary; app.include_router(call_summary.router)  # the summary of a call: chat, PDF, Word, picture, link (OFF)
from . import clear_sound, media_checks as _media_checks; app.include_router(clear_sound.router); app.include_router(_media_checks.router)  # Clear sound and picture: switches (OFF), the admin's range
from . import media_player; app.include_router(media_player.router)  # the media player everywhere: switches (OFF), the admin's limits
from . import party_plus; app.include_router(party_plus.router)  # Party: join by code, invites, waiting room, admin limits (all OFF)
from . import simple_places; app.include_router(simple_places.router)  # Simple LoopVib: each tool on Home, under Tools, or not listed
from . import plain_names; app.include_router(plain_names.router)  # one list of plain names for the admin panel, the Ads website and the landing site
from . import vibemoji_art; app.include_router(vibemoji_art.router)  # V4: pictures for VibeMoji (off)
from . import legal_settings; app.include_router(legal_settings.router)  # R111a legal.businessName (one admin setting for the registered business name; vibeloop3)
from . import legal_rules; app.include_router(legal_rules.router)  # owner decision 39: six legal rules as admin settings + legal approval register (legalRules, OFF)
from . import trust as _trust; app.include_router(_trust.router)  # R123 Trust & Seals server (features.trust, OFF; design .coord/R123_DESIGN_vibeloop8.md)
from . import child_safety; app.include_router(child_safety.router)  # vlq #355 child-safety launch gate + case workflow
from . import safety_now; app.include_router(safety_now.router)  # R132 screen 59: fixed safety rules beside what runs now (features.safetyRules OFF; vibeloop7)
from . import holidays; app.include_router(holidays.router)  # C/8 the staff's holiday list for anyone choosing a date (features.holidayDates OFF; vibeloop3)
from . import app_packages; app.include_router(app_packages.router)  # owner decision 5: switches and pins for certificate pinning, receiving shares, 360° sphere (all OFF; native parts wait for the install; tab vibeloop4)
from . import service_pay; app.include_router(service_pay.router)  # paying for a booked service (servicePay, OFF)
from . import phone_trials; app.include_router(phone_trials.router)  # phones we tried, typed in by staff
from . import follow_alerts; app.include_router(follow_alerts.router)  # R72 slice 4: opt in to brand drop alerts, follow an info page (features.dropAlerts, pageFollow OFF; tab vibeloop4)
from . import trust_score; app.include_router(trust_score.router)  # R72 slice 4: own trust score and today's vibe, seen only by the person (features.trustScore, vibeMeter OFF; tab vibeloop4)
from . import word_cards; app.include_router(word_cards.router)  # R72 slice 4: team-written word cards in Indian languages (features.wordCards OFF; tab vibeloop4)
from . import campaign_budget; app.include_router(campaign_budget.router)  # R177: running-campaign budget change (adsBudgetChange OFF)
from . import business_notices; app.include_router(business_notices.router)  # R176 35: the Ads Manager notifications (adsManager, /business/*)
from . import more_chat, more_glow; app.include_router(more_chat.router); app.include_router(more_glow.router)  # ten more parts people know from other apps (vibeloop5, OFF)
from . import trial_videos; app.include_router(trial_videos.router)  # a video shown to people who don't follow its author first (features.trialVideo OFF)
from . import shared_board; app.include_router(shared_board.router)  # people of a chat, call or class draw together, sealed (features.sharedBoard OFF)
from . import walk_home; app.include_router(walk_home.router)  # Walk me home (features.walkHome OFF; stands on live location)
from . import my_places; app.include_router(my_places.router)  # Home, Work and others, one person's own list (features.myPlaces OFF)
from . import live_location; app.include_router(live_location.router)  # live location in a chat (features.liveLocation OFF; the place gate too)
from . import chat_upi; app.include_router(chat_upi.router)  # owner decision 4: UPI in chat (features.chatUpi OFF)
from . import biz_tools; app.include_router(biz_tools.router)  # R163 business chat tools (features.bizAway/bizGreeting/bizLabels/bizReplies/bizStats OFF; vibeloop3)
from . import content_plan as _content_plan; app.include_router(_content_plan.router)  # owner 27 Dec: 12 weeks of posts, teach, prove, invite (contentPlan OFF)
from . import shop_hush as _shop_hush, shop_chat_order as _shop_chat_order; app.include_router(_shop_hush.router); app.include_router(_shop_chat_order.router)  # order in the store's own Hush chat (features.shopInHush OFF): cards, the order's line and steps in that chat
from . import biz_shop; app.include_router(biz_shop.router)  # LoopVib Business: own catalogue, orders list, enquiries, bookings (features.bizBooking OFF; vibeloop3)
from . import biz_quotes; app.include_router(biz_quotes.router)  # quotations in a Hush business chat (features.bizQuotes OFF; vibeloop4)
from . import app_tours; app.include_router(app_tours.router)  # guided tours and how-to videos for every module (features.appTour OFF; vibeloop4)
from . import app_taglines; app.include_router(app_taglines.router)  # taglines on splash, sign-in, empty pages and each part (features.taglines OFF; vibeloop7)
from . import account_life; app.include_router(account_life.router)  # account states (features.accountLife OFF; vibeloop4)
from . import ops_desk; app.include_router(ops_desk.router)  # staff shifts and time limits (features.opsDesk OFF; vibeloop4)
from . import savings_goal; app.include_router(savings_goal.router)  # festival savings goal: a tracker only, money stays in the person's bank (features.festivalSavings OFF; vibeloop4)
from . import lead_plus; app.include_router(lead_plus.router)  # leads: team turns, consented Hush welcome, quality, phone search, export limit + log (features.leadPlus OFF; vibeloop4)
from . import next_ads; app.include_router(next_ads.router)
from . import marketing_plus; app.include_router(marketing_plus.router)  # performance marketing (owner yes 21 Dec; all OFF; vibeloop4)
from . import places_next; app.include_router(places_next.router)  # Places group of the 45 ideas (all OFF; vibeloop4)
from . import leads_next; app.include_router(leads_next.router)  # Leads group of the 45 ideas (all OFF; vibeloop4)
from . import ads_plus; app.include_router(ads_plus.router)  # Ads Manager group of the 45 ideas (all OFF; vibeloop4)  # next phase ads: election quiet, weather, festival, packs, districts, budget guard, footfall (all OFF; vibeloop4)
from . import governance; app.include_router(governance.router)  # waiting list, who can do what, module health, refused ad views (features.adminGovernance OFF; vibeloop4)
from . import media_cdn; app.include_router(media_cdn.router)  # public media through a CDN address (features.mediaCdn OFF; vibeloop7)
from . import place_blinks; app.include_router(place_blinks.router)  # gap L1327 City Blinks: live Blinks for everyone at one place name (features.placeBlinks OFF; vibeloop4)
from . import finance_close; app.include_router(finance_close.router)  # L1487 daily financial close (features.financeClose OFF; vibeloop3)
from . import voice_bits; app.include_router(voice_bits.router)  # AI-area gaps L1272/L1166: voice intro on a profile, voice note on a photo post (features.voiceIntro, voiceCaption OFF; tab vibeloop4)
from . import loop_why; app.include_router(loop_why.router)  # AI-area gap L1627: plain reasons after a low Loop Score, owner only (features.loopWhy OFF; tab vibeloop4)
from . import vibesync; app.include_router(vibesync.router)  # R167-03 VibeSync: open Glow sessions starting soon across the session modules (features.vibeSync OFF; tab vibeloop4)
from . import vibe_market; app.include_router(vibe_market.router)  # R167-18 VibeMarket (features.vibeMarket OFF, own off; vibeloop3)
from . import vibe_pulse; app.include_router(vibe_pulse.router)  # R167-12 VibePulse: one personal activity dashboard, own eyes only (features.vibePulse OFF)
from . import one_tap_room; app.include_router(one_tap_room.router)  # gap L1287 One Tap Room: an invite-only group plus its QR link in one tap (features.oneTapRoom OFF; vibeloop2)
from . import circle_bridge; app.include_router(circle_bridge.router)  # gap L1066 Circle Bridge: invite chosen chat friends into a Hood (features.circleBridge OFF; vibeloop2)
from . import town_library; app.include_router(town_library.router)  # gap L1246 Town Library: a Hood's shared links (features.townLibrary OFF; vibeloop2)
from . import glow_lists; app.include_router(glow_lists.router)  # Glow gaps batch 1: Festival Flow, Foodie Streets, Most Saved/Discussed, colour/mood/emoji search (tab vibeloop7, all OFF)
from . import glow_profile; app.include_router(glow_profile.router)  # Glow gaps batch 2: long thoughts, thought chains, profile preview, layout, hidden metrics (tab vibeloop7, all OFF)
from . import glow_creator; app.include_router(glow_creator.router)  # Glow gaps batch 3: media kit, per-Loop rules, viewer survey, contact notes, spoken-word search (tab vibeloop7, all OFF)
from . import glow_admin; app.include_router(glow_admin.router)  # Glow gaps batch 4: ranking simulator, usage per creator, product experiments (tab vibeloop7, all OFF)
from . import glow_business; app.include_router(glow_business.router)  # R169 5.2 Glow Business settings (features.glowBusiness OFF; vibeloop3)
from . import admin_settings_registry; app.include_router(admin_settings_registry.router)  # R168 VibeGovern admin side (vibeloop5 bg)
from . import r171_hush  # noqa: F401  R171 Hush redesign switches (callsHub OFF; vibeloop2)
from . import audit_chain; app.include_router(audit_chain.router)  # R169 6.5 tamper-evident audit (features.auditChain, OFF; vibeloop5 bg)
from . import ad_why; app.include_router(ad_why.router)  # R170 why an ad did not show: the first failing condition, staff only (vibeloop5 bg)
from . import post_desk; app.include_router(post_desk.router)  # R94 AD3 admin post desk: browse and take down (adminPostDesk OFF; vibeloop5 bg)
from . import loop_learning; app.include_router(loop_learning.router)  # Glow gaps L1617 Loop vs previous (features.loopCompare OFF) and L1613 Learning Archive (features.learningArchive OFF)
from . import mood_song; app.include_router(mood_song.router)  # R171 Status with a song (features.moodSong OFF; vibeloop2)
from . import pay_saved as _pay_saved; app.include_router(_pay_saved.router)      # saved ways to pay, a plan that renews by itself (OFF, test mode)
from . import routes_auto_topup; app.include_router(routes_auto_topup.router)  # R175 advertiser automatic top-up (test mode; money switch adAutoTopup OFF)
from . import location_rules; app.include_router(location_rules.router)  # R185 location rules on features (narrow only); the emergency switch needs a second person
from . import place_rules; app.include_router(place_rules.router)  # owner #35: languages and creator shares per state (placeLanguages, placePayouts: OFF)
from . import owner_setup; app.include_router(owner_setup.router)  # owner #18-23: what only the owner can enter, set or not set (read-only)
from . import live_tickets; app.include_router(live_tickets.router)  # L1659 tickets for a scheduled live (liveTickets OFF)
from . import installtrack; app.include_router(installtrack.router)  # R170 InstallTrack (+R169 AppLaunch): install funnel per product, kept once per event (features.installTrack OFF; tab vibeloop4)
from . import business_appeals  # noqa: E402,F401  R169 refused businesses appeal through /appeals (features.businessAppeals OFF; vibeloop5 bg)
from . import mood_bubble; app.include_router(mood_bubble.router)  # L1268 Mood Bubble: my bubbles in one chat take a mood colour for a day (features.moodBubble OFF; vibeloop4)
from . import chat_moods; app.include_router(chat_moods.router)  # owner 26 Dec LoopVib Chat effects engine: mood emoji, send effects, chat mood (chatMoodSet, chatSendFx, chatRoomMood OFF; vibeloop8)
from . import hype_circle; app.include_router(hype_circle.router)  # L731 Hype Circle: a creator's new public Drops go to one group they own (features.hypeCircle OFF; vibeloop4)
from . import content_licence; app.include_router(content_licence.router)  # L1421 content licensing terms: an author picks reuse terms, the list is an admin setting (features.contentLicensing OFF; vibeloop5)
from . import rji_ai, rji_plans, rji_models, rji_chat, rji_voice, rji_auto, rji_content, rji_shield, rji_phone, rji_support, rji_studio, rji_editor, rji_admin, rji_match, rji_brief, rji_vision, rji_translate, rji_agent, rji_assist, rji_team, rji_learn, rji_insights, lawful_requests  # RAJI (owner GO 12 Dec): the assistant; features.rji + 15 engine switches, all OFF
from . import shop_driver_tips; app.include_router(shop_driver_tips.router)  # thank-you to the delivery person (owner 19 Dec), OFF
from . import trip_tickets; app.include_router(trip_tickets.router)  # My tickets + refund tracker (owner 19 Dec), OFF
from . import travel_more; app.include_router(travel_more.router)  # language card, hidden gems, plan from a post (owner 21 Dec), OFF
from . import trip_facts; app.include_router(trip_facts.router)  # staff-typed trip story facts: heights, tolls, tides (owner 21 Dec), OFF
from . import raji_commerce_switches  # noqa: F401  Hush x RAJI commerce switches (19 Dec, OFF)
from . import rji_extra, raji_paper, raji_folders; app.include_router(raji_folders.router); app.include_router(rji_extra.router); app.include_router(raji_paper.router); from . import raji_trust, rji_pictures; app.include_router(raji_trust.router); app.include_router(rji_pictures.router)      # Catch me up, Talk to RAJI, marketing helper (16 Dec; all OFF)
app.include_router(rji_ai.router); app.include_router(rji_plans.router); app.include_router(rji_models.router); app.include_router(rji_chat.router); app.include_router(rji_voice.router); app.include_router(rji_auto.router); app.include_router(rji_content.router); app.include_router(rji_shield.router); app.include_router(rji_phone.router); app.include_router(rji_support.router); app.include_router(rji_studio.router); app.include_router(rji_admin.router); app.include_router(rji_editor.router); app.include_router(rji_match.router); app.include_router(rji_brief.router); app.include_router(rji_vision.router); app.include_router(rji_translate.router); app.include_router(rji_agent.router); app.include_router(rji_assist.router); app.include_router(rji_team.router); app.include_router(rji_learn.router); app.include_router(rji_insights.router); app.include_router(lawful_requests.router)
from . import raji_hush; app.include_router(raji_hush.router)
from . import look_compact  # noqa: F401  the 19 Dec compact look, features.lookCompact OFF
from . import track_links, shop_dispatch; app.include_router(track_links.router); app.include_router(shop_dispatch.router)
from . import live_home; app.include_router(live_home.router)  # lantern sky, colour storm, family frame (live engines)
from . import engine_friends; app.include_router(engine_friends.router)  # friend orbit, daily moment, week recap, vibe deck (social engines page)
from . import engine_chat; app.include_router(engine_chat.router)  # voice bubble, vanishing chat, flame freeze (social engines page)
from . import secret_chat; app.include_router(secret_chat.router)
from . import shop_loyalty; app.include_router(shop_loyalty.router); from . import shop_rewards; app.include_router(shop_rewards.router)  # loyalty points (owner 19 Dec), features.shopLoyalty OFF  # Secret chat (owner 19 Dec), features.secretChat OFF
from . import rji_limits as _rji_limits; app.include_router(_rji_limits.router); from . import raji_yes as _raji_yes; app.include_router(_raji_yes.router); from . import raji_tasks as _raji_tasks; app.include_router(_raji_tasks.router); from . import raji_why as _raji_why, raji_bills as _raji_bills; assert _raji_bills; app.include_router(_raji_why.router)  # prices by area and person, monthly limits (OFF)
from . import play_billing as _play; app.include_router(_play.router)  # Google Play payment for plans in the Play Store app (playBilling, OFF)
from . import raji_ads as _raji_ads; app.include_router(_raji_ads.router)  # ideas for taglines and headlines (adsTaglineIdeas, OFF)
from . import rji_call; app.include_router(rji_call.router)  # RAJI on a call (owner 15 Dec): both say yes, adults, no sound kept; rjiOnCall OFF
from . import rji_party; app.include_router(rji_party.router)  # RAJI suggests the next party video (host only; partyHost + raji01, OFF)
from . import rji_label as _rji_label; app.include_router(_rji_label.router)  # the assistant's name, version and line from admin (rajiLabel release, OFF)
from . import rji_tools; app.include_router(rji_tools.router)
from . import raji_crew; app.include_router(raji_crew.router)
from . import raji_crew2; app.include_router(raji_crew2.router)
from . import raji_helpers; app.include_router(raji_helpers.router)
from . import raji_topics, raji_plans, rji_texts; app.include_router(raji_topics.router); app.include_router(raji_plans.router); app.include_router(rji_texts.router)  # page 99 (26 Dec): finds the topic, plans step by step, fair questions and text versions; all OFF
from . import studio_chapters; app.include_router(studio_chapters.router)
from . import studio_engine; app.include_router(studio_engine.router)
from . import studio_angles; app.include_router(studio_angles.router)
from . import version_pairs; app.include_router(version_pairs.router)  # owner 21 Dec: RAJI skills, skill maker, crew, LoopVib research; all OFF
from . import near_copies as _near; app.include_router(_near.router)      # the same video posted twice: a staff list (OFF)
from . import ads_plan as _apl; app.include_router(_apl.router)      # Ads Manager by plan (adsManagerPlan, OFF)
from . import view_quality as _cv; app.include_router(_cv.router)      # which views count for income (qualifiedViews, OFF)
from . import rji_sites; app.include_router(rji_sites.router)      # RAJI website helper (OFF)
from . import call_plans; app.include_router(call_plans.router)   # planned calls in a chat (callSchedule, OFF)   # RAJI Intelligence: ten tools on the shared engine (OFF)
from . import rji_gateway; app.include_router(rji_gateway.router); from . import rji_languages; app.include_router(rji_languages.router)   # RAJI's own model server: queue, limits, counts, install (admin only)
from . import paid_ai; app.include_router(paid_ai.router)   # the owner's lock over every paid AI service (OFF)
from . import rji_zero; app.include_router(rji_zero.router)   # RAJI 1.0: basic questions, fixed answers only when asked (OFF)
from . import pet_care; app.include_router(pet_care.router)   # Pets, part 1: feelings, health signs, food, RAJI for pets (OFF)
from . import pet_fun; app.include_router(pet_fun.router)   # Pets, part 3: sounds, stickers, magic looks (OFF)
from . import rji_day; app.include_router(rji_day.router)   # My Day part "raji": the next hours and tomorrow from own reminders (OFF)
from . import raji_save; app.include_router(raji_save.router)   # save a RAJI answer as PDF or Excel; ideas for a lead form's questions (both OFF)
from . import rji_biz; app.include_router(rji_biz.router)   # RAJI for business 1.0: tools hub, description, reply draft, brief (OFF)
from . import loopvib_business; app.include_router(loopvib_business.router)   # the Business master switch and the one way in (OFF)
from . import business_more as _business_more; app.include_router(_business_more.router)  # LoopVib Business step 4: numbers, reviews, customers (OFF)
from . import mobility as _mobility; app.include_router(_mobility.router)  # stays, tours, parking, and one request for them and for vehicles (travelListings, travelRequests, rentalRecord: OFF)
from . import shop_vehicles as _shop_vehicles; app.include_router(_shop_vehicles.router)  # rental shops add their own vehicles (OFF)
from . import biz_api as _biz_api; app.include_router(_biz_api.router)  # Business Messaging API: keys we give to businesses (bizApi, OFF)
from . import ads_money as _ads_money; app.include_router(_ads_money.router)  # ads: earned against cost, spend jumps, event sign-up, account limits, staff totals
from . import ad_view_rules as _ad_view_rules; app.include_router(_ad_view_rules.router)  # how often a person sees an ad + staff counts (adViewRules, OFF)
from . import chat_story_extras as _chat_story; app.include_router(_chat_story.router)  # groupHistory, voiceOnce, replyPrivately, storyComments, photoComment, yourActivity (all OFF)
from . import photo_paper_extras as _photo_paper; app.include_router(_photo_paper.router)  # paperScan, movingPhotos, storyMentionShare, storyAddYours (all OFF)
from . import hush_night as _hush_night  # noqa: F401 -- imported for its side effect: registers the hushNight switch (default ON) in BASE and META
from . import elder_mode as _elder; app.include_router(_elder.router)  # Elder Mode: four big buttons, my own choice (elderMode, OFF)
from . import launch_control as _launch; app.include_router(_launch.router)  # Launch control: what is ready, all ready on, undo (extends the feature centre)
from . import watermark as _wm_r; app.include_router(_wm_r.router)  # a creator's own watermark choices
from . import button_rules as _buttons_r; app.include_router(_buttons_r.router)  # every button of the app and the ads website, for the on/off page
from . import place_launch as _place_launch; app.include_router(_place_launch.router)  # city and state launch checklist (owner audit 20 Dec), features.placeLaunch OFF
from . import rji_pay_help as _rph; app.include_router(_rph.router)  # RAJI help with payments (features.rajiPayHelp, OFF)
from . import raji_box as _rbox; app.include_router(_rbox.router)  # RAJI own computer: switch + admin only (features.rajiOwnComputer, OFF)
from . import rji_reel_cart as _rrc; app.include_router(_rrc.router)  # RAJI reel to shopping list (features.rajiReelCart, OFF)
from . import raji_life as _rlf; app.include_router(_rlf.router)  # RAJI life helpers: errands, packer, gifts, recap, coach (all OFF)
from . import content_keywords as _ckw; app.include_router(_ckw.router)  # keyword intelligence: per-post keywords, creator suggestions, SEO score, search signal (all OFF)
from . import meaning_search as _msr; app.include_router(_msr.router)  # meaning search: re-orders Glow post results by meaning (free model, OFF)
from . import raji_bills as _rbl; app.include_router(_rbl.router)  # RAJI bill due dates from the person's own paid list (rajiBillDue, OFF)
from . import rji_connectors as _rcon; app.include_router(_rcon.router)  # RAJI outside connectors, OAuth (features.rajiConnectors, OFF)
from . import models_local as _mloc; app.include_router(_mloc.router)
from . import rji_series as _rser, picture_style as _pstyle; app.include_router(_rser.router); app.include_router(_pstyle.router)  # one standing photoreal picture style for every drawing path (features.photorealStyle, OFF; owner 29 Dec)  # RAJI series posts: cards + caption from the person's words, drawn on our picture server (features.rajiSeries, OFF; owner 28 Dec)  # the model files in the models folder: present, switch, what waits (owner 27 Dec)
from . import comms_calendar as _comms_cal; app.include_router(_comms_cal.router)  # what goes out to many people, by day (owner audit 20 Dec), features.commsCalendar OFF
from . import shop_pay as _shop_pay; app.include_router(_shop_pay.router); app.include_router(_shop_pay.money_sending.router); _shop_pay.ready()  # the shop's money: wallets, plans, bills, money to stores, reports (features.shop, OFF)
from . import shop_gift as _shop_gift; app.include_router(_shop_gift.router); _shop_gift.ready()  # gift cards (shopGifts, OFF)
from . import shop_hubs as _shop_hubs; app.include_router(_shop_hubs.router)  # quick-delivery hubs (shopHubs, OFF)
from . import shop_pantry as _shop_pantry; app.include_router(_shop_pantry.router)  # LoopVib15 27 Dec: ingredients, waste, what a dish needs (shopPantry, OFF)
from . import shop_supply as _shop_supply; app.include_router(_shop_supply.router)  # suppliers, stock orders, return pickup (shopSuppliers, shopReturnPickup, OFF)
from . import next_shop as _next_shop; app.include_router(_next_shop.router)  # next phase shop lane: starter list, helper record, trusted nearby, group buy (all OFF)
from . import module_rules as _module_rules; app.include_router(_module_rules.router)  # rules, names, icons, hours of modules and sections (moduleRules, OFF)
from . import shop_parcel_more as _shop_parcel_more; app.include_router(_shop_parcel_more.router)  # parcel proof, size, returns (parcelProof/Size/Returns, OFF)
from . import shop_gift_wrap as _shop_gift_wrap; app.include_router(_shop_gift_wrap.router)  # gift wrap and note (shopGiftWrap, OFF)
from . import shop_order_split as _shop_order_split; app.include_router(_shop_order_split.router)  # split shipments, part cancel (orderSplit, OFF)
from . import shop_admin as _shop_admin, shop_reviews_desk as _shop_reviews_desk, shop_opening as _shop_opening, shop_couriers as _shop_couriers, shop_late_desk as _shop_late_desk, shop_times as _shop_times, shop_paper_rules as _shop_paper_rules, shop_languages as _shop_languages, shop_guides as _shop_guides, shop_guide_film as _shop_guide_film, shop_own_apps as _shop_own_apps, lift_desks as _lift_desks; app.include_router(_shop_guides.router); app.include_router(_shop_guide_film.router); app.include_router(_shop_opening.router); app.include_router(_shop_admin.router)  # noqa: F401  some only register themselves; the Shop desks of the admin, their places and switches (features.shop, OFF)
from . import social_extras as _social_extras; app.include_router(_social_extras.router)  # nine additions to Glow and Hush, each with its own switch (OFF)
from . import paid_hoods; app.include_router(paid_hoods.router)  # L196 paid Hoods: joining needs the owner's membership tier, prices inside admin tier limits (features.paidHoods OFF; vibeloop6)
from . import creator_bridge; app.include_router(creator_bridge.router)  # item 30 Creator Bridge: up to 5 creators on one Drop, each accepts first (features.creatorBridge OFF; vibeloop6)
from . import creator_cards; app.include_router(creator_cards.router)  # L1538 Collab Map + Creator Trust Card, read-only (features.collabMap / creatorTrustCard OFF; vibeloop6)
from . import job_control; app.include_router(job_control.router)      # one list of the automatic jobs for staff (jobsDesk, OFF)
from . import special_accounts; app.include_router(special_accounts.router)      # one special account for brands, creators, ambassadors and editions (specialAccounts, OFF)
from . import learn_certificate; app.include_router(learn_certificate.router)
from . import learn_done; app.include_router(learn_done.router)      # finished marks and a certificate per guide section (guideDone, OFF)      # a number for a finished course (learnRouteCertificate, OFF)
from . import routes_learn_route_more; app.include_router(routes_learn_route_more.router)  # R186 Learn Route: saved, planner, map point, landing names (each switch OFF; vibeloop5)
from . import learn_route_ads; app.include_router(learn_route_ads.router)  # R186 Learn Route ads (learnRouteAds + learnRouteAdsWeb / learnRouteAdsMobile, OFF)
from . import ads_guide21  # noqa: F401  R191 part 5: the 21-step campaign guide on the Ads website (features["adworks.guide21"] OFF; vibeloop5)
from . import shop_me; app.include_router(shop_me.router)
from . import shop_quick; app.include_router(shop_quick.router)  # gap part 9: missing items and swaps (quickStore OFF)
from . import shop_prices; app.include_router(shop_prices.router)  # gap part 11: price history + alerts (priceHistory OFF)  # the shop: what one person wants to see (shop OFF)
from . import main_switches; app.include_router(main_switches.router); app.add_middleware(main_switches.RjiOff); from . import turn_on; app.include_router(turn_on.router); app.add_middleware(turn_on.SwitchOffHeader); from . import admin_helper; app.include_router(admin_helper.router)  # owner 13 Dec: the six main switches on one card, each writing the switch that already exists (vibeloop5)
# The browser reads an answer only with this layer's header, so it stands outside all the others: a closed RAJI door, a full server (503), a slow one (504) and too many
# calls (429) are then said in words in the admin panel, the Ads Manager and the web app, not as "no internet". A layer added below this line fails tests/test_browser_answers.py.
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key", "X-Country", "If-None-Match", "Accept-Language", "X-App-Version", "X-Device-Id", "X-Module", "X-Device-Name", "X-Platform", "X-Step-Up", "X-Reason", "X-Private-Unlock", "X-Access-Key", "X-Chunk-SHA256", "X-App-Channel", "X-Pay-Parts"],
                   expose_headers=["X-Request-ID", "X-Order-Id", "ETag", "Retry-After", "X-Next-Cursor", "X-Error-Code", "X-Config-Version", "X-Switch-Off", "X-Raji-Switch"], max_age=600)
from . import config_person_layer; app.include_router(config_person_layer.router)  # R67: read one person's settings layer for the admin editor (vibeloop5)
from . import support_age; app.include_router(support_age.router)  # R67 row 62: support ticket rules by age (features.supportAgeRules OFF; vibeloop5)
from . import enterprise, enterprise_admin, enterprise_budgets, enterprise_campaigns, enterprise_money; app.include_router(enterprise.router); app.include_router(enterprise_budgets.router); app.include_router(enterprise_campaigns.router); app.include_router(enterprise_money.router); app.include_router(enterprise_admin.router)  # LoopVib for Enterprise: companies, branches, requests (features.enterprise OFF; vibeloop4)
from . import my_day as _my_day, shared_jars as _shared_jars, raji_parts as _raji_parts, reads as _reads, word_link as _word_link, studio_more as _studio_more; app.include_router(_studio_more.router); app.include_router(_raji_parts.router); app.include_router(_reads.router); app.include_router(_word_link.router); app.include_router(_my_day.router); app.include_router(_shared_jars.router)  # My Day: switches, access and prices, recipes (features.myDay OFF; health data stays on the phone)
from . import myday_moves as _mdm; app.include_router(_mdm.router)  # My Day: workouts and yoga texts, hidden until checked (myDayWorkouts, myDayYoga OFF)
from . import staff_google as _staff_google; app.include_router(_staff_google.router)  # staff sign-in with Google (features.staffGoogleSignIn OFF; allowed list; second step stays)
from . import enterprise_sso as _ent_sso; app.include_router(_ent_sso.router)  # Company sign-in with OpenID Connect (features.entSso OFF)
from . import enterprise_help as _ent_help; app.include_router(_ent_help.router)  # Enterprise help pages (features.entHelp OFF)
from . import routes_people_desk as _people_desk; app.include_router(_people_desk.router)  # People and money desk: counts about accounts for the admin (features.peopleDesk OFF)
from . import routes_site_visits as _site_visits; app.include_router(_site_visits.router)  # Website visits: plain page-open counters for the admin (features.siteVisits OFF)
from . import models_shop as _models_shop, models_shop_drivers as _models_shop_drivers, models_food as _models_food  # noqa: F401  The shop's tables (every shop switch OFF)
from . import shop_money as _shop_money, routes_shop as _shop, routes_shop_store as _shop_store, shop_keys as _shop_keys, shop_more as _shop_more; app.include_router(_shop_more.router); from . import shop_flash as _shop_flash; app.include_router(_shop_flash.router); app.include_router(_shop.router); app.include_router(_shop_store.router); app.include_router(_shop_keys.router); from . import shop_store_tools as _shop_tools; app.include_router(_shop_tools.router); from . import shop_help as _shop_help, shop_reading as _shop_reading; app.include_router(_shop_help.router); app.include_router(_shop_reading.router); from . import rji_make as _rji_make; app.include_router(_rji_make.router)  # noqa: F401  The shop: buyer, store, other companies' keys (features.shop and its parts OFF)
from . import make_pictures as _make_pictures; app.include_router(_make_pictures.router)  # owner 16 Dec: pictures and films for "Make and send" (makeSend, OFF)
from . import shop_hoods as _shop_hoods; app.include_router(_shop_hoods.router)  # owner 16 Dec: products and paid posts on a Hood's board (shopHoods, OFF)
from . import shop_many_pictures as _shop_many_pictures; app.include_router(_shop_many_pictures.router)  # owner 16 Dec: ad pictures of many products at once (shopManyPictures, OFF)
from . import shop_creators as _shop_creators; app.include_router(_shop_creators.router)  # owner 16 Dec: buying from a post, creators' picks (shopPosts, shopCreators, OFF)
from . import home_services as _home; app.include_router(_home.router)  # owner 17 Dec: home helpers, cooks and guides (shop + shopHome, OFF)
from . import catering_money as _cater_money; app.include_router(_cater_money.router)  # 28 Dec: Catering & Events, the money side: fees to LoopVib, receivables, registration fees, plans (OFF)
from . import shop_days as _shop_days; app.include_router(_shop_days.router)  # special days of stores and staff (shopDays, OFF)
from . import shop_problems as _shop_problems  # noqa: F401  problems of all services in one staff list (vibeloop10, problemDesk, OFF)
from . import shop_price_many as _shop_price_many; app.include_router(_shop_price_many.router)  # all prices of a store at once, lowest price of 30 days (vibeloop10, shopPriceMany, OFF)
from . import shop_agreements as _shop_agreements; app.include_router(_shop_agreements.router)  # agreements with stores, delivery people and partners (vibeloop10, shopAgreements, OFF)
from . import shop_checks as _shop_checks, shop_trial as _shop_trial; app.include_router(_shop_checks.router); app.include_router(_shop_trial.router); from . import shop_place as _shop_place; app.include_router(_shop_place.router); from . import shop_bids as _shop_bids; app.include_router(_shop_bids.router)  # who we may call, no new stores, price jumps, test stores (shopContact, storeJoinStop, priceJump, storeTrial, OFF)
from . import shop_pickup as _shop_pickup; app.include_router(_shop_pickup.router)  # collecting at the store, planned (shopPickupPlan, OFF)
from . import shop_cooking as _shop_cooking; app.include_router(_shop_cooking.router)  # what will you cook, for how many: a checked recipe into the cart (shopCookFor, OFF)
from . import shop_finding as _shop_finding; app.include_router(_shop_finding.router)  # finding food: cuisines, veg, open now, collect near me (shopFoodFind, OFF)
from . import shop_book as _shop_book; app.include_router(_shop_book.router)  # owner 16 Dec: bookings with a QR (shop + shopBookings, OFF)
from . import shop_book_more as _shop_book_more, shop_tables as _shop_tables, shop_wait as _shop_wait; [app.include_router(x.router) for x in (_shop_book_more, _shop_tables, _shop_wait)]  # owner 27 Dec: tables, waiting list, rules and fee of a booking (tablePlan, tableWait, bookRules, bookFee, bookAgain, bookDays, all OFF)
from . import chat_things as _chat_things; app.include_router(_chat_things.router)  # owner 27 Dec: a booking, order, ride, ticket, event or offer as a card in a chat (chatThings, OFF)
from . import shop_arrive as _shop_arrive; app.include_router(_shop_arrive.router)  # owner 27 Dec: entrance, parking, pickup point; the way kept with a booking (arriveSpots, bookingWay, OFF)
from . import shop_reviews as _shop_reviews; app.include_router(_shop_reviews.router)  # the shop: reviews, compare, other stores, prices, reporting (shopReviews, shopCompare OFF)
from . import shop_cases as _shop_cases; app.include_router(_shop_cases.router)  # warnings, money off, blocking and "my side" (owner 16 Dec): never behind a switch for the person
from . import shop_desks as _shop_desks  # noqa: F401  Desks of the shop's base in the admin: products, kinds, orders, numbers
from . import story3d as _story3d; app.include_router(_story3d.router)  # the 3D story of the Story maker and its invitation links (story3d, story3dInvite, OFF); the guest page is on the public site
from . import make_send as _make_send; app.include_router(_make_send.router)  # make and send: one form, several places, bin, staff's parts (makeSend, OFF)
from . import shop_banners as _shop_banners; app.include_router(_shop_banners.router)  # places, bookings and banners of the shop, on the Promotion Centre (shop, shopFeatured, OFF)
from . import shop_partners as _shop_partners; app.include_router(_shop_partners.router)  # other brands: a link and a promotion (shop, shopBrands, OFF)
from . import shop_links as _shop_links, shop_brands as _shop_brands; app.include_router(_shop_links.router); app.include_router(_shop_brands.router)  # products of other stores, brand check (shop, OFF)
from . import ring as _ring, shop_alerts as _shop_alerts; app.include_router(_ring.router); app.include_router(_shop_alerts.router)  # orders that ring, for stores and drivers (features.shopRing OFF)
from . import shop_drivers as _shop_drivers; app.include_router(_shop_drivers.router)  # drivers of the shop, their jobs and the buyer's map (features.shop, shopDrivers, shopLiveMap OFF)
from . import shop_send as _shop_send; app.include_router(_shop_send.router)  # by courier or post: the slip, send by, the days, late (features.shop, shopNormal OFF)
from . import shop_order_times as _shop_order_times; app.include_router(_shop_order_times.router)  # times of an order, the store's hand-over code (shopTimesShown, shopHandCode OFF)
from . import shop_live as _shop_live, shop_live_desk as _shop_live_desk; app.include_router(_shop_live.router)  # noqa: F401  some only register themselves; the live map before ordering (features.shopLiveMap OFF)
from . import shop_parcels as _shop_parcels; app.include_router(_shop_parcels.router)  # parcels of people and stores (features.shop, shopParcels OFF)
from . import driver_day as _driver_day, help_now as _help_now; app.include_router(_driver_day.router); app.include_router(_help_now.router)  # My driver day; help in danger (driverMyDay, helpNow OFF)
from . import shop_drivers_desk as _shop_drivers_desk  # noqa: F401  Desks: drivers, drivers who need help
from . import models_lift as _models_lift, lift as _lift, lift_drive as _lift_drive; app.include_router(_lift.router); app.include_router(_lift_drive.router)  # noqa: F401  Lift: go or send with people on the way (features.lift and its parts, all OFF)
from . import business_cases as _biz_cases; app.include_router(_biz_cases.router)  # a complaint about a business without an order (bizCases, OFF)
from . import shop_store_reviews as _ssr; app.include_router(_ssr.router)  # stars for a store, a visit and a delivery, and the rules of reviews (storeReviews, reviewRules, OFF)
from . import shop_ask as _shop_ask  # noqa: F401  asking for a review after an order or a visit (shopReviewAsk, OFF); runs with the shop's clock
from . import lift_stars as _lift_stars; app.include_router(_lift_stars.router)  # stars after it, one for each side (lift, OFF)
from . import driver_stars as _driver_stars; app.include_router(_driver_stars.router)  # what people say about the driver, for the driver only (driverStars, OFF)
from . import lift_more as _lift_more; app.include_router(_lift_more.router)  # split fare, driver targets, rest (vibeloop6, OFF)
from . import map_guard as _map_guard; app.include_router(_map_guard.router)  # service areas, fake and old places (vibeloop6, gap 6, OFF)
from . import sms_track as _sms_track; app.include_router(_sms_track.router)  # SMS status, delivery reports, OTP desk rates (vibeloop6, 20 Dec, OFF)
from . import zone_moves as _zone_moves; app.include_router(_zone_moves.router)  # zones: what a change would do, settings of the zones above (zoneMoves, zoneParents, OFF)
from . import zone_heat as _zone_heat; app.include_router(_zone_heat.router)  # zone heat, order zones, balancing suggestions (vibeloop6, 20 Dec, OFF)
from . import city_jobs as _city_jobs; app.include_router(_city_jobs.router)  # giving deliveries: by itself, rounds, first, early, "I have it" (vibeloop15, OFF)
from . import city_rides as _city_rides; app.include_router(_city_rides.router)  # planned rides: new time, rounds, weekly hours, limits (vibeloop15, OFF)
from . import city_fare as _city_fare  # noqa: F401  # a ride's price in parts, waiting, kinds of vehicle (vibeloop15, OFF; desks only)
from . import city_zone as _city_zone; app.include_router(_city_zone.router)  # zones that decide, closed days, one place checked (vibeloop15, OFF)
from . import city_driver as _city_driver; app.include_router(_city_driver.router)  # pages for drivers: my town and fares, no cash jobs (vibeloop15, OFF)
from . import lift_rides as _lift_rides; app.include_router(_lift_rides.router)  # busy hours, hour packages, stops, book for someone (vibeloop6, OFF)
from . import lift_parcels as _lift_parcels; app.include_router(_lift_parcels.router)  # parcels: sizes, photos at each hand-over (liftParcels, OFF); fills the hooks of lift
from . import lift_times as _lift_times  # noqa: F401  when the driver comes, the start and the arrival, and which codes are asked (liftTimes OFF)
from . import lift_money as _lift_money; app.include_router(_lift_money.router); _lift_money.ready()  # the fees of Lift, money back, receipts, tips as a note (lift, liftTips OFF)
from . import lift_raji as _lift_raji, read_aloud as _read_aloud; app.include_router(_lift_raji.router); app.include_router(_read_aloud.router)  # RAJI in Lift (liftRaji), a ringing order read aloud (readAloud), all OFF
from . import lift_chat as _lift_chat  # noqa: F401  the one chat of a lift, its alerts and calls (lift, OFF); runs with the shop's clock
from . import loop_passport as _loop_passport; app.include_router(_loop_passport.router)  # LoopVib Passport: profile, store, rides and parcels (loopPassport, OFF)
from . import shop_fee_papers as _shop_fee_papers; app.include_router(_shop_fee_papers.router)  # LoopVib's monthly tax invoice to a store (shop, OFF; only with GST and its numbers on)
from . import shop_chat as _shop_chat  # noqa: F401  the chat of a shop order: its steps and the bill (shopOrderChat, OFF)
from . import paper_log as _paper_log; app.include_router(_paper_log.router)  # every decision about a paper, kept for good
from . import pay_upi as _pay_upi; app.include_router(_pay_upi.router)  # pay with the person's own UPI app (upiIntent, OFF)
from . import profile_post_more as _ppm; app.include_router(_ppm.router)  # vl5: profile + posting ideas from vl7 preview, all OFF
from . import videos_more as _vm; app.include_router(_vm.router)  # vl5: Videos 10 ideas (vl3 preview), all OFF
from . import report_files as _rf; app.include_router(_rf.router)  # vl5: every admin report as CSV, Excel or PDF, OFF
from . import affiliate_payout as _ap; app.include_router(_ap.router)  # vl5: affiliate commission payout rule, OFF
from . import utr_statement as _us; app.include_router(_us.router)  # vl5: direct UPI paid only on the bank statement, OFF
from . import pay_help as _ph; app.include_router(_ph.router)  # vl5: payment help centre + bank transfer details, OFF
from . import pay_config as _pc; app.include_router(_pc.router)  # vl5: business UPI/bank details, encrypted, maker-checker + cooling-off, OFF
from . import biz_money as _biz_money; app.include_router(_biz_money.router)  # vl5: business morning card, GST month, khata reminder, closing (OFF)
from . import money_next as _money_next; app.include_router(_money_next.router)  # vl5 next phase: 31 money switches, all OFF
from . import pay_accounts; app.include_router(pay_accounts.router)  # the company's UPI IDs, one the default (payDirectUpi, OFF)
from . import pay_own_test; app.include_router(pay_own_test.router)  # one real rupee to our own UPI ID, by finance, before people can pay there
from . import plan_terms; app.include_router(plan_terms.router); from . import plan_seats; app.include_router(plan_seats.router); from . import plan_give; app.include_router(plan_give.router); from . import rule_changes; app.include_router(rule_changes.router)  # lengths, agreed prices, days to pay late
from . import plan_slots; app.include_router(plan_slots.router)  # the eight plans on the Payments page
from . import pay_direct as _pay_direct; app.include_router(_pay_direct.router)  # pay way per kind; company UPI ID + UTR check (payDirectUpi, OFF)
from . import teacher_check as _teacher_check; app.include_router(_teacher_check.router)  # "Checked by us" for tutors (teacherCheck, OFF)
from . import ad_bundles as _ad_bundles, hood_sponsor as _hood_sponsor, loop_paths as _loop_paths; app.include_router(_ad_bundles.router); app.include_router(_hood_sponsor.router); app.include_router(_loop_paths.router)  # old wishes of 25 Nov (adBundles, hoodSponsor, loopPaths, all OFF)
from . import profile_notes as _profile_notes; app.include_router(_profile_notes.router)  # a 24 h line on the profile (profileNotes, OFF)
from . import route_index as _route_index; _route_index.install(app.router)  # last: each request asks only the routers that can answer its address
from . import bookings_all as _bookings_all; app.include_router(_bookings_all.router)  # owner 27 Dec: all bookings in one list, first page numbers (bookingDesk OFF, staff)
from . import my_bookings as _my_bookings; app.include_router(_my_bookings.router)  # booking list C8: all my bookings (myBookings OFF)
from . import booking_notices as _booking_notices; app.include_router(_booking_notices.router)  # booking list C8: words, ways and once for notices about bookings (bookingNotices OFF)
from . import shop_street as _shop_street; app.include_router(_shop_street.router)  # booking list D2: one delivery fee for a street (shopStreetFee OFF)
from . import shop_gap20 as _shop_gap20; app.include_router(_shop_gap20.router)  # owner audit 20 Dec gaps (all OFF)
from . import order_try as _order_try; app.include_router(_order_try.router)  # owner list 27: try a whole order before a fee is published (shopRuleDesk OFF, staff)

from . import user360 as _user360; app.include_router(_user360.router)  # S20 one page per person for staff
from . import state_season as _state_season; app.include_router(_state_season.router)  # festivals, state language, exam weeks per state (vibeloop6, next phase, OFF)
from . import state_holidays as _state_holidays; app.include_router(_state_holidays.router)  # the days banks and state offices are closed, from the states' own lists (behind festivalLooks)
from . import festival_more as _festival_more; app.include_router(_festival_more.router)  # what stands on them: greeting on the phone, staff reminder, planned looks, district days, RAJI, website (LoopVib15, all OFF); before the next, whose /admin/festivals/... it shares
from . import festival_looks as _festival_looks; app.include_router(_festival_looks.router)  # festivals of every state dress the app by themselves (LoopVib15, OFF)
from . import family_circle as _family_circle; app.include_router(_family_circle.router)  # family check-ins in a Hush group (vibeloop6, next phase, OFF)
from . import walk_unlock as _walk_unlock; app.include_router(_walk_unlock.router)  # next phase #24: shop offers that open on arrival (vibeloop3, OFF)
from . import post_extras as _post_extras; app.include_router(_post_extras.router)  # owner 21 Dec ideas: captions in more languages, before/after, festival frame (all OFF)
from . import map_notes as _map_notes; app.include_router(_map_notes.router)
from . import map_marks as _map_marks; app.include_router(_map_marks.router)
from . import comment_mood as _comment_mood; app.include_router(_comment_mood.router)
_il.import_module(".teen_quiet", __package__)  # registers teenQuiet
from . import safety_more as _safety_more; app.include_router(_safety_more.router)  # proof on reports, safe-word SOS, fake-account facts (vibeloop3, OFF)
from . import glow_more as _glow_more; app.include_router(_glow_more.router)  # street of the day, then and now, photo walk, drafts on two phones, local hero (vibeloop3, OFF)
from . import trusted_contacts as _trusted; app.include_router(_trusted.router)  # Safety: trusted contacts vouch during recovery (vibeloop3, OFF)  # engagement manager: mood of the comments under my own Drop (vibeloop3, OFF)  # people's map marks: ramps, lit streets, shade, clean toilets, water (vibeloop3, OFF)  # next phase #2/#12/#51: map memories, trip story, road notes (vibeloop3, OFF)
from . import shop_hygiene as _shop_hygiene; app.include_router(_shop_hygiene.router)  # owner 21 Dec: kitchen hygiene checks (shopHygiene OFF)
from . import more_parts as _more_parts; app.include_router(_more_parts.router)  # owner 21 Dec: vl8 preview ideas, 29 parts for Shop, Vibe Store, Lift and home (all OFF)
from . import shop_doors as _shop_doors; app.include_router(_shop_doors.router)  # owner 27 Dec: came from, and growth of a store (leadDoors, growthView OFF)
from . import driver_rules as _driver_rules; app.include_router(_driver_rules.router)  # owner 27 Dec: a delivery person's own rules, package page partner.tsx (driverRules OFF)
from . import catering as _catering  # noqa: F401  owner 28 Dec: Food, Catering & Events, the price engine, switches and fee kinds (catering OFF); routes in catering_routes
from . import catering_routes as _catering_routes; app.include_router(_catering_routes.router)  # owner 28 Dec: caterers and event planners, bookings, quotes, papers, admin (catering OFF)
from . import catering_raji as _catering_raji  # noqa: F401  RAJI help for catering and events (vibeloop10, rajiCatering OFF): loaded here so its switch stands in the registry
from . import shop_growth as _shop_growth; app.include_router(_shop_growth.router)  # owner growth spec 21 Dec: product feed, outside shop sync, cart to order, sales (all OFF)
from . import town_ask as _town_ask; app.include_router(_town_ask.router)  # vibeloop4 26 Dec: Ask my town (OFF)
from . import near_now as _near_now; app.include_router(_near_now.router)  # vibeloop4 26 Dec: Right now nearby, My cart is here (OFF)
from . import handy_real as _handyr, handy as _handy, handy_live as _handyl; [app.include_router(x.router) for x in (_handyr, _handy, _handyl)]  # vibeloop4 26 Dec: Handy answers, 240 small answers with their own rules (all OFF)
from . import town_needs as _town_needs; app.include_router(_town_needs.router)  # vibeloop4 26 Dec: power, water and network cuts; blood help (OFF)
from . import group_plan as _group_plan; app.include_router(_group_plan.router)  # vibeloop4 26 Dec: Plan in one chat (OFF)
from . import fair_draw as _fair_draw, fair_queue as _fair_queue, stock_ahead as _stock_ahead, street_issues as _street_issues, town_mural as _town_mural  # vibeloop9 26 Dec: engines, batch 2 (all OFF)
from . import step_down as _step_down, what_if as _what_if, if_then as _if_then
from . import deck_share as _deck_share, photo_sums as _photo_sums, live_sky as _live_sky, photo_colours as _photo_colours, spin_view as _spin_view, doodle as _doodle, edited_signs as _edited_signs, picture_words as _picture_words
for _m in (_fair_draw, _fair_queue, _stock_ahead, _street_issues, _town_mural, _step_down, _what_if, _if_then,
           _deck_share, _photo_sums, _live_sky, _photo_colours, _spin_view, _doodle, _edited_signs, _picture_words): app.include_router(_m.router)
from . import engine_packs as _engine_packs, eye_page as _eye_page; app.include_router(_engine_packs.router); app.include_router(_eye_page.router)      # the camera page and its files (engines26, batch 4)
from . import my_avatar as _my_avatar; app.include_router(_my_avatar.router)      # my own avatar (owner 26 Dec), OFF
from . import avatar_use as _avatar_use; app.include_router(_avatar_use.router)      # films, clips, stickers and pictures with it or with our drawn people, OFF
from . import look_checks as _look_checks, people3d as _people3d; app.include_router(_look_checks.router); app.include_router(_people3d.router)      # checks with what to do; the 3D workshop of staff, OFF
from . import family_care as _family_care; app.include_router(_family_care.router)  # vibeloop4 26 Dec: medicine and home check; story book (OFF)
from . import pairs_more as _pairs_more; app.include_router(_pairs_more.router)  # vibeloop4 26 Dec: skill swap pairs; memory capsule for two (OFF)
from . import post_tools as _post_tools; app.include_router(_post_tools.router)  # vibeloop4 26 Dec: voices, buy from the video, checked captions, best time, shop words, WhatsApp button (OFF)
from . import cross_post as _cross_post; app.include_router(_cross_post.router)  # vibeloop4 26 Dec: post once everywhere; one inbox (OFF)
from . import cross_more as _cross_more, ad_place_rules as _ad_place, lead_list as _lead_list, own_places as _own_places; [app.include_router(x.router) for x in (_cross_more, _ad_place, _lead_list, _own_places)]  # page 99, business part: more of the linked apps, picture and area rules, customer list, places for our own machines (all OFF)
from . import credit_repost as _credit_repost; app.include_router(_credit_repost.router)  # vibeloop4 26 Dec: repost with credit (OFF)
from . import work_meta as _work_meta; app.include_router(_work_meta.router)  # vibeloop8 26 Dec (UX 49, 59): priority, owner, due date and triage state on staff work queues
from . import admin_exports as _admin_exports; app.include_router(_admin_exports.router)  # vibeloop8 26 Dec (UX 52): admin files made in the background, kept an hour
from . import staff_fields as _staff_fields; app.include_router(_staff_fields.router)  # vibeloop6 27 Dec (G5): questions staff add to the store and driver forms (OFF)
from . import switch_needs as _switch_needs  # noqa: F401  vibeloop3 27 Dec: needs a switch had but did not say; stays the last import

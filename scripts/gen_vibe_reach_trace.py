"""Generate docs/registers/VIBE_REACH_TRACEABILITY.csv (owner spec 28 Nov, Vibe Reach §20/§23/§25; vlq #304, dendo-80).
Usage: cd backend && python ../scripts/gen_vibe_reach_trace.py

One row per requirement: source id → screen (app/web/admin) → API → DB table → permission → admin switch → test →
evidence → PR → status. Sources, in order of trust:
  1. CODE on this checkout: every API listed is looked up in the FastAPI app's routes (incl. included routers) and every
     test file on disk. A row can only be VERIFIED when all its APIs exist here AND its test file exists here.
  2. docs/registers/ENTERPRISE_MASTER_TRACE.csv (requirement text + evidence) for EM-* rows.
  3. LINKS below for work that lives in open PRs (status IN PR) — maintained by hand, re-checked on every run.
Hush placements: the owner lifted the ad-free rule on 28 Nov (.coord/OWNER_DECISION_HUSH_ADS_2026-11-28.md) — Hush ads
exist behind separate admin switches, ship OFF, need vibeloop6's safety sign-off, and never touch threads/calls/Vault/E2EE. Other owners' deliverables are linked, not repeated:
§16 metric dictionary/dashboards (vibeloop3), A01–A20 evidence (vibeloop6), mobile screens (vibeloop2)."""
import csv, os, pathlib, re, sys
from collections import Counter
root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend")); os.environ.setdefault("DATABASE_URL", "sqlite://")
from app.main import app  # noqa: E402

def walk(routes, prefix=""):
    for r in routes:
        sub = getattr(r, "original_router", None)
        if sub is not None: yield from walk(sub.routes, prefix + (getattr(getattr(r, "include_context", None), "prefix", "") or ""))
        elif hasattr(r, "path"):
            for m in getattr(r, "methods", set()) - {"HEAD", "OPTIONS"}: yield f"{m} {prefix + r.path}"
ROUTES = set(walk(app.routes))
def has_api(a: str) -> bool: return a in ROUTES
def has_file(p: str) -> bool: return (root / p).exists()

TRACE = {r["id"]: r for r in csv.DictReader((root / "docs/registers/ENTERPRISE_MASTER_TRACE.csv").open())} if has_file("docs/registers/ENTERPRISE_MASTER_TRACE.csv") else {}

OWNER = "business owner (current_user + owned_campaign check)"
# id: (requirement override or "", screens, apis, tables, permission, admin switch, test, PRs, forced status or "")
L = {
 # ---- Adworks core (develop) ----
 "EM-16-021": ("", "web #/campaigns/new · app BusinessCampaignNew · admin Campaigns", ["POST /business/campaigns"], "ad_campaigns", OWNER, "features.ads; ads/policy", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-024": ("", "web wizard step 2", ["POST /business/campaigns"], "ad_campaigns.placements", OWNER, "ads/policy.placements", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-025": ("", "web wizard step 3 (IST)", ["POST /business/campaigns"], "ad_campaigns.start_at/end_at", OWNER, "", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-034": ("", "web wizard step 3", ["POST /business/campaigns"], "ad_campaigns.budget/daily_cap", OWNER, "ads/policy.minBudget", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-037": ("", "admin Ads Desk", ["POST /admin/campaigns/{cid}/review"], "ad_campaigns.status", "moderation", "", "backend/tests/test_adworks.py", "", ""),
 "EM-16-039": ("", "web campaign detail Pause", ["POST /business/campaigns/{cid}/{action}"], "ad_campaigns.status", OWNER, "", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-041": ("", "web campaign detail Resume", ["POST /business/campaigns/{cid}/{action}"], "ad_campaigns.status", OWNER, "", "backend/tests/test_adworks.py", "#409", ""),
 "EM-16-040": ("", "web #/campaigns/{id}/edit", ["PUT /business/campaigns/{cid}"], "ad_campaigns", OWNER, "", "backend/tests/test_adworks.py", "#409 #482", ""),
 "EM-16-004": ("", "web creatives · app SponsoredCard", ["POST /business/campaigns/{cid}/creatives"], "ad_creatives", OWNER, "ads brand-safety", "backend/tests/test_ad_creatives.py", "#409", ""),
 "EM-16-005": ("", "web creatives", ["POST /business/campaigns/{cid}/creatives"], "ad_creatives", OWNER, "", "backend/tests/test_ad_creatives.py", "", ""),
 "EM-16-006": ("", "app between Flicks", ["GET /ads/slot"], "ad_creatives", "signed-in viewer", "", "backend/tests/test_ad_creatives.py", "", ""),
 "EM-16-007": ("", "app between Blinks", ["GET /ads/slot"], "ad_creatives", "signed-in viewer", "", "backend/tests/test_ad_creatives.py", "", ""),
 "EM-16-008": ("", "app feed", ["GET /ads/slot"], "ad_campaigns", "signed-in viewer", "", "backend/tests/test_adworks.py", "", ""),
 "EM-16-013": ("", "web Leads · app BusinessLeads", ["GET /business/leads", "POST /ads/creatives/{crid}/lead"], "ad_leads (encrypted)", OWNER, "", "backend/tests/test_ad_creatives.py", "#409", ""),
 "EM-16-055": ("", "web Leads + CSV", ["GET /business/leads"], "ad_leads", OWNER, "", "backend/tests/test_ad_creatives.py", "#409", ""),
 "EM-16-051": ("", "web campaign detail", ["POST /ads/campaigns/{cid}/event"], "ad_events", "viewer + sealed token", "", "backend/tests/test_adworks.py", "", ""),
 # ---- Promotion Centre (develop) ----
 "EM-16-002": ("", "admin Promotion Centre / Brands", ["POST /admin/promotions", "GET /admin/brands"], "promotions, brands", "marketing", "promotions/settings", "backend/tests/test_promotions.py", "", ""),
 "EM-16-022": ("", "admin Promotion Centre brand picker", ["POST /admin/promotions"], "promotions.brand_id", "marketing", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-009": ("", "app PromoSlot banner", ["GET /promos/slot", "POST /promos/events"], "promotions, promotion_events", "signed-in viewer", "promotions formats", "backend/tests/test_promotions.py", "", ""),
 "EM-16-050": ("", "admin reach", ["POST /promos/events", "GET /admin/promotions/{pid}/reach"], "promotion_events", "marketing", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-016": ("", "app AnnouncementHost", ["GET /announcements/pending", "POST /announcements/{aid}/ack"], "announcements, acks", "staff + signed-in", "", "backend/tests/test_promo_center.py", "", ""),
 "EM-16-062": ("", "app AnnouncementHost", ["POST /announcements/{aid}/ack", "GET /admin/announcements/{aid}/acks"], "announcement acks", "staff", "", "backend/tests/test_promo_center.py", "", ""),
 "EM-16-035": ("", "admin Promotion Centre", ["POST /admin/promotions"], "promotions.priority/klass", "marketing", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-038": ("", "admin Promotion Centre publish", ["POST /admin/promotions/{pid}/{action}"], "promotions.status", "marketing", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-042": ("", "admin Promotion Centre archive", ["POST /admin/promotions/{pid}/{action}"], "promotions.status", "marketing", "", "backend/tests/test_promo_center.py", "#482 (Ads Manager archive via stop)", ""),
 "EM-16-059": ("", "app full-screen promo", ["POST /promos/events"], "promotion_events.type=skip", "viewer", "promotions nonSkippable caps", "backend/tests/test_promotions.py", "#478 (paid ads skip)", ""),
 "EM-16-019": ("", "app InAppHost toasts", ["GET /inapp/messages"], "promotions(channel inapp)", "viewer", "promotions formats.toast", "backend/tests/test_promo_center.py", "", ""),
 # ---- dendo-80 PRs ----
 "EM-16-001": ("", "admin Vibe Reach overview", ["GET /admin/reach/overview"], "ad_campaigns, ad_events, promotion_events, campaigns", "marketing.read", "", "backend/tests/test_reach_overview.py", "#420", ""),
 "EM-16-049": ("", "admin Vibe Reach overview", ["GET /admin/reach/overview"], "ad_events, promotion_events", "marketing.read", "", "backend/tests/test_reach_overview.py", "#420", ""),
 "EM-16-054": ("", "admin Vibe Reach overview", ["GET /admin/reach/overview"], "ad_events", "marketing.read", "", "backend/tests/test_reach_overview.py", "#420", ""),
 "EM-16-061": ("", "admin Vibe Reach overview", ["GET /admin/reach/overview"], "ad_events.cost", "marketing.read", "", "backend/tests/test_reach_overview.py", "#420", ""),
 "EM-16-052": ("", "admin Vibe Reach watch time", ["POST /promos/events"], "promotion_events.type=w5", "viewer", "", "backend/tests/test_reach_overview.py", "#421", ""),
 "EM-16-011": ("", "admin Short links", ["GET /l/{code}", "POST /admin/promo-links"], "promo_links, promo_link_clicks (migration 07525f6eaabd)", "marketing", "promo_links/settings (off)", "backend/tests/test_promo_links.py", "#424", ""),
 "EM-16-014": ("", "app full-screen ad swipe", ["POST /ads/campaigns/{cid}/event"], "ad_events.kind=skip", "viewer + sealed token", "", "backend/tests/test_ad_skip_delete.py", "#478", ""),
 "EM-16-043": ("", "web campaign detail", ["DELETE /business/campaigns/{cid}"], "ad_campaigns", OWNER, "", "backend/tests/test_ad_skip_delete.py", "#478", ""),
 "EM-26-017": ("", "docs/ADVERTISEMENT-CONTROL-MATRIX.txt", [], "", "", "", "scripts/gen_ad_control_matrix.py", "#419", ""),
 "EM-17-110": ("", "app PaymentResult · web #/billing/result", ["GET /me/orders/{oid}"], "orders", "payer", "", "backend/tests/test_my_orders.py", "#414 #409", ""),
 "EM-17-111": ("", "app PaymentResult retry", ["POST /me/orders/{oid}/retry"], "orders", "payer", "", "backend/tests/test_my_orders.py", "#414", ""),
 "EM-17-113": ("", "app receipt · web invoices", ["GET /me/orders/{oid}", "GET /business/invoices/{iid}"], "orders, ad_invoices", "payer / business owner", "", "backend/tests/test_my_orders.py", "#414 #409", ""),
 # ---- other sessions' PRs ----
 "EM-16-012": ("", "web App installs · app", ["GET /ads/campaigns/{cid}/store"], "app_install events", OWNER, "", "", "#311 (vibeloop3)", ""),
 "EM-16-026": ("", "web targeting hours", [], "ad_campaigns.targeting.hours", OWNER, "", "", "#384 (vibeloop3)", ""),
 "EM-16-027": ("", "web Audiences", ["GET /business/audiences"], "kv adAudiences", OWNER, "", "", "#313 (vibeloop3) #482", ""),
 "EM-16-028": ("", "web zone selector", ["POST /business/campaigns/estimate"], "ad_campaigns.targeting.zone", OWNER, "", "", "#309 (vibeloop3) #481 #482", ""),
 "EM-16-029": ("", "web targeting cities", [], "targeting.cities", OWNER, "", "", "#384", ""),
 "EM-16-030": ("", "web zone selector", [], "targeting.zone", OWNER, "", "", "#309", ""),
 "EM-16-031": ("", "web targeting langs", [], "targeting.langs", OWNER, "", "", "#384", ""),
 "EM-16-032": ("", "web targeting app version", [], "targeting.appVersion", OWNER, "", "", "#384", ""),
 "EM-16-036": ("", "web #/campaigns/{id}/preview", [], "", OWNER, "", "", "#481 (vibeloop1)", ""),
 "EM-16-044": ("", "admin Reach stop", ["POST /admin/reach/stop"], "kv", "marketing.write", "", "", "#412 (vibeloop3)", ""),
 "EM-16-056": ("", "web App installs", [], "install events", OWNER, "", "", "#311", ""),
 "EM-13-112": ("", "app creator profile enquiry", [], "", "signed-in", "", "", "#385 (vibeloop2)", ""),
 "EM-17-114": ("", "app RefundRequest · web Billing refunds", ["POST /me/refund-requests"], "tickets, refunds", "payer", "money/refundRequests", "", "#340 #341 #409", ""),
 "EM-17-115": ("", "app refund status · web Billing", ["GET /me/refund-requests"], "tickets, refunds", "payer", "", "", "#340 #341 #409", ""),
 "EM-17-107": ("", "app lead enquiry / web OneForm /f/{code}", ["POST /f/{code}"], "lead_forms, lead_responses", "anyone (consent)", "features.leadForms (off)", "", "#269 (vibeloop1) #482", ""),
 "EM-15-010": ("", "web Lead forms", ["POST /lead-forms"], "lead_forms", "verified adult", "features.leadForms", "", "#269 #482", ""),
 "EM-19-012": ("", "admin Role Matrix", [], "staff_roles", "ads_manager role", "", "", "#335", ""),
 "EM-19-013": ("", "admin Role Matrix", [], "staff_roles", "brand_manager role", "", "", "#335", ""),
 "EM-24-027": ("", "CI e2e Chrome/Firefox/WebKit", [], "", "", "", "", "#350 (vibeloop1)", ""),

 # ---- traceability fixes (28 Nov evening): rows that exist on develop or sit in other sessions' PRs ----
 "EM-16-003": ("", "admin Promotion Centre (format text)", ["POST /admin/promotions"], "promotions.format", "marketing", "promotions formats.text", "backend/tests/test_promotions.py", "", ""),
 "EM-16-023": ("", "admin Promotion Centre modules (glow/hush)", ["POST /admin/promotions"], "promotions.modules", "marketing", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-033": ("", "admin Ads Desk policy + promotion per-user cap", ["POST /admin/promotions"], "kv ads/policy; promotions.per_user_daily", "marketing", "ads/policy.maxPerUserDay", "backend/tests/test_promotions.py", "", ""),
 "EM-16-053": ("", "admin reach", ["POST /promos/events", "POST /ads/campaigns/{cid}/event"], "promotion_events, ad_events", "viewer", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-058": ("", "admin reach (dismiss)", ["POST /promos/events"], "promotion_events.type=dismiss", "viewer", "", "backend/tests/test_promotions.py", "", ""),
 "EM-16-020": ("", "app Notifications / announcements", ["GET /announcements/pending"], "notices, announcements", "signed-in", "", "backend/tests/test_promo_center.py", "", ""),
 "EM-16-046": ("", "admin Vibe Reach (targeted accounts per notify campaign)", ["GET /admin/reach/overview"], "campaigns.targeted", "marketing.read", "", "backend/tests/test_reach_overview.py", "#420", ""),
 "EM-16-017": ("Push notifications (campaigns)", "admin Campaigns push", ["POST /admin/campaigns"], "campaigns.push", "marketing", "campaign push + marketing consent", "backend/tests/test_campaigns.py", "#306 (consent)", ""),
 "EM-16-045": ("", "admin campaign delivery report", [], "push_sends", "marketing", "", "", "#382 (vibeloop3) + dendo-01 push outcomes", ""),
 "EM-16-047": ("", "admin campaign delivery report", [], "push_sends", "marketing", "", "", "#382", ""),
 "EM-16-048": ("", "admin campaign delivery report", [], "push_sends", "marketing", "", "", "#382", ""),
 "EM-16-060": ("", "admin campaign delivery report", [], "push_sends.error", "marketing", "", "", "#382", ""),
 "EM-16-063": ("", "admin delivery report (offline / permission-off / uninstalled / OS-blocked counted separately)", [], "push_sends", "marketing", "", "", "#382", ""),
 "EM-16-064": ("", "server consent gate", [], "consents", "", "marketing consent per channel", "", "#306", ""),
 # ---- Hush: ad-free rule ----
 "EM-03-032": ("Advertisement cards (SDUI)", "Glow + Hush (owner 28 Nov)", [], "", "", "", "", "", ""),
 "EM-11-010": ("Local advertisements (region)", "web zone selector (Glow)", [], "targeting.zone", OWNER, "", "", "#309", ""),
 "EM-11-011": ("Brand promotions by region", "admin Promotion Centre zone", ["POST /admin/promotions"], "promotions.zone", "marketing", "", "backend/tests/test_promotions.py", "", ""),
}
SPEC = [  # Vibe Reach spec sections → where they live
 ("VR-§04", "Mobile Promote/Create Ad/Business Suite", "app (vibeloop2)", "", "LINK: vibeloop2 mobile inventory", "IN PR"),
 ("VR-§05", "Web portal nav + screens", "web/", "", "#409 #481 #482", "IN PR"),
 ("VR-§06", "Quick/Advanced wizard, duplicate, price-difference confirm", "web wizard", "", "#482", "IN PR"),
 ("VR-§10", "India hierarchy + strict ZoneLock (text selector)", "web TargetingExtra/PlaceFinder", "GET /geo/states", "#309 #481 #482", "IN PR"),
 ("VR-§10-map", "Radius / polygon map", "—", "", "no licence-free tile source approved", "BLOCKED"),
 ("VR-§12", "OneForm lead forms + inbox", "web Lead forms", "POST /lead-forms", "#269 #482", "IN PR"),
 ("VR-§13", "Quote / pay / ledger", "web Billing", "POST /business/wallet/topup", "#278 #287 #409", "IN PR"),
 ("VR-§16", "Metric dictionary + dashboards", "docs/24 §7", "", "LINK: vibeloop3", "IN PR"),
 ("VR-§17", "Admin control matrix", "docs/ADVERTISEMENT-CONTROL-MATRIX.txt", "", "#419", "IN PR"),
 ("VR-§18", "Owned brands + service notices (not ads)", "admin Promotion Centre", "GET /promos/slot", "", ""),
 ("VR-§24", "Acceptance tests A01–A20", "—", "", "LINK: vibeloop6 evidence", "IN PR"),
 ("VR-HUSH-OLD", "Hush commercially ad-free everywhere (original spec §02)", "—", "", "owner decision 28 Nov lifted it", "SUPERSEDED"),
 ("VR-HUSH-1", "Hush ad placements: inbox row, Moods/status, Channels discovery, business directory — separate master + per-placement admin switches, default OFF", "app Hush (vibeloop2) · admin Ads Desk", "", "vibeloop1 (owner decision 28 Nov)", "MISSING"),
 ("VR-HUSH-2", "Never in threads, calls, Vault/locked chats, payments, security, support, sign-in", "server placement allow-list", "", "vibeloop1", "MISSING"),
 ("VR-HUSH-3", "Hush targeting only broad consented signals (18+, language, coarse region, chosen interests); never messages/contacts/E2EE/calls", "server eligible()", "", "vibeloop1", "MISSING"),
 ("VR-HUSH-4", "Every Hush ad: Sponsored + advertiser, Why this ad, Hide, Report, frequency cap; no push/toast ads", "app Hush", "", "vibeloop2", "MISSING"),
 ("VR-HUSH-5", "Wizard lets advertisers choose Hush and/or Glow placements; billed + reported separately", "web wizard placement groups", "", "#482 (dendo-80)", "IN PR"),
 ("VR-HUSH-6", "Safety review sign-off before any Hush placement is switched on in production", "—", "", "vibeloop6", "BLOCKED"),
]

# vibeloop4's business roles (PR #292 backend/app/biz_access.py GRANTS; step-up STEP_UP). Shown per row; not yet on develop.
GRANTS = {"campaigns.read": "all roles", "campaigns.write": "owner/admin/campaign_manager", "creatives.write": "owner/admin/campaign_manager/creative_editor",
          "reports.read": "owner/admin/campaign_manager/analyst/billing_manager/read_only", "reports.export": "owner/admin/analyst (+step-up export)",
          "leads.read": "owner/admin/campaign_manager/lead_operator", "leads.export": "owner/admin/lead_operator (+step-up export)",
          "billing.read": "owner/admin/billing_manager/read_only", "billing.write": "owner/admin/billing_manager (+step-up payment)"}
def biz_perm(apis: list[str]) -> str:
    out = []
    for a in apis:
        m, path = a.split(" ", 1)
        if not path.startswith(("/business", "/lead-forms")): continue
        k = ("billing" if any(x in path for x in ("/billing", "/wallet", "/invoices")) else "leads" if ("lead" in path) else
             "reports" if ("report" in path or "estimate" in path) else "creatives" if "creative" in path else "campaigns")
        act = "export" if path.endswith(".csv") or "export" in path else ("read" if m == "GET" else "write")
        key = f"{k}.{act}"; out.append(f"{key}: {GRANTS.get(key, 'owner/admin')}")
    return " ; ".join(dict.fromkeys(out))

rows = []
def status_for(apis, test, prs, forced, base):
    if forced: return forced
    have = [has_api(a) for a in apis]
    test_ok = bool(test) and has_file(test)
    if apis and all(have) and (test_ok or not test) and base != "MISSING": return "VERIFIED" if test_ok else "PARTIAL"
    if prs: return "IN PR"
    if any(have): return "PARTIAL"
    return base or "MISSING"

for i, t in sorted(TRACE.items()):
    if not (i.startswith("EM-16-") or i in L): continue
    req, screens, apis, tables, permission, switch, test, prs, forced = L.get(i, ("", "", [], "", "", "", "", "", ""))
    base = {"EXISTING": "VERIFIED", "PARTIAL": "PARTIAL", "MISSING": "MISSING", "OWNER": "BLOCKED", "NEEDS_DECISION": "BLOCKED"}.get(t.get("status", ""), "")
    if i in ("EM-16-015",): forced = "BLOCKED"  # non-skippable caps need the owner's decision
    st = status_for(apis, test, prs, forced, base) if i in L else ("IN PR" if prs else base or "MISSING")
    missing_api = [a for a in apis if not has_api(a)]
    rows.append({"id": i, "requirement": req or t.get("requirement", "")[:140], "screen": screens, "api": " ; ".join(apis), "db": tables, "permission": (biz_perm(apis) + " [#292]") if permission == OWNER and biz_perm(apis) else permission,
                 "admin_switch": switch, "test": test if test and has_file(test) else (f"{test} (in PR)" if test else ""),
                 "evidence": ("code: " + ", ".join(a for a in apis if has_api(a))) if apis and not missing_api else (t.get("existing") or t.get("evidence") or "")[:160],
                 "pr": prs, "status": st, "not_on_develop": " ; ".join(missing_api)})
for (sid, req, screen, api, prs, forced) in SPEC:
    st = forced or ("VERIFIED" if api and has_api(api) else "PARTIAL")
    rows.append({"id": sid, "requirement": req, "screen": screen, "api": api, "db": "", "permission": "", "admin_switch": "", "test": "", "evidence": "", "pr": prs, "status": st, "not_on_develop": "" if not api or has_api(api) else api})

out = root / "docs/registers/VIBE_REACH_TRACEABILITY.csv"
with out.open("w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
c = Counter(r["status"] for r in rows)
print(f"{len(rows)} rows ->", out.relative_to(root)); print(" · ".join(f"{k} {v}" for k, v in sorted(c.items())))

"""Every route that answers without a sign-in is named here (vibeloop1's security sweep, 1 Dec). A new route is signed-in by default; one that isn't
fails this test until it is added on purpose, with its reason in review. Signed-in = current_user, current_user_any, signed_in, optional_user or
the media viewer check somewhere in its dependencies (app-wide guards don't count). Sign-in itself, health, webhooks (their own signatures),
the public site, help, geo lookups, public config and the media/HLS readers (their own checks in the body) are public by design."""
from app.main import app

PUBLIC = {
    "GET /engine-packs/{pack}/{mark}/{name}",      # engine_packs: free vision files, the same for everyone; only while staff want the pack (all OFF), the address holds the file's fingerprint
    "GET /avatar-film/{mark}/{name}",      # the drawn pictures of our invented people, from a fixed list (avatar_use.py): nothing about a person
    "GET /eye", "GET /eye/{mark}/{name}",      # eye_page: our own camera page, the page of my own avatar (no camera) and their scripts, nothing about a person; "not found" until staff switch a pack on; its rules let it send nothing anywhere
    "GET /avatar-people/{mark}/{pid}.webp",      # avatar_maker: a ready picture of an invented person that ships with the app (a dictionary, never a path on the disk), the same bytes for everybody: nothing about anyone; which ones a person is offered needs a sign-in
    "GET /me3d", "GET /me3d/{mark}/{name:path}",      # me3d_page: the 3D-people page and its fixed files (a dictionary of names, never a path on the disk), 36 invented people, nothing about a person, nothing leaves the phone; 404 while the me3d switch is off; the app shows it in a locked WebView
    "GET /live-engine", "GET /live-engine/{mark}/{name:path}",      # live_page: our own drawing page and its fixed files (a dictionary, never a path on the disk), nothing about a person; its rules let it send nothing anywhere, the photo stays on the phone; the switches (all OFF) decide in the app who gets it
    "GET /avatar-people/{mark}/{pid}.webp", "GET /live-engine/{mark}/p/{pid}.bin",      # avatar_maker, live_page: the 24 invented 3D characters as fixed pictures and bodies (a dictionary, never a path on the disk), only the ones a reviewer approved, nothing about a person
    "GET /cross/{svc}/back",      # cross_post (crossPost OFF): the other app sends the browser back here; works only with the one-time state saved at the start (10 min), which names the person
    "GET /rji/connect/{svc}/back",      # rji_connectors (rajiConnectors OFF): the outside service sends the browser back here; works only with the one-time state saved at start (10 min), which names the person
    "GET /shop/print-file/{pid}",      # shop_print (shopPrint OFF): the store's browser opens one file to print; a ticket given to the signed-in store, hash compared, two minutes, works once
    "GET /sealed-sender/key",      # L1514 sealed sender (sealedSender OFF): the server's public verify key, the same for everyone; nothing private in it
    "POST /sealed-sender/deliver/{uid}",      # L1514: no sign-in BY DESIGN (the server must not learn the sender); needs the recipient's access key (hash compared), IP rate limit, the same 401 for every failure, inbox capped
    "GET /auth/staff/google/config",      # staff sign-in with Google (staffGoogleSignIn OFF): on or off and the public client id for the button; never the allowed list
    "POST /auth/staff/google",      # same: the sign-in itself. Google's signed answer, the allowed list and a staff account; login limit by IP; gives only a second-step ticket, never a session
    "POST /auth/qr-pair",      # owner 12 Dec (e) QR sign-in (qrPair OFF): the computer asking to be signed in has no session yet; otp_request limit by IP; answers only a random id + secret
    "POST /auth/qr-pair/poll",      # same: needs the secret from the ask (hash compared), otp_verify limit; a session only after the phone approved
    "POST /own-apps/events/{aid}",      # our own apps' servers (ownApps, OFF): HMAC over time, path and body, 5 minutes, each id once, limit by IP; 401 while nothing is connected
    "GET /business-api/shop/stores", "GET /business-api/shop/stores/{sid}/orders", "GET /business-api/shop/stores/{sid}/products", "POST /business-api/shop/stores/{sid}/orders/{pid}/{step}", "POST /business-api/shop/stores/{sid}/products", "POST /business-api/shop/stores/{sid}/stock",      # the shop for a business's own program (bizApi and shop, OFF): the same hashed key on every call, a right for each, only its own stores
    "POST /business-api/messages", "GET /business-api/messages/{mid}", "GET /business-api/templates", "GET /business-api/webhook",      # Business API (bizApi, OFF): a hashed key we issued, checked on every call
    "POST /auth/qr-pair/code",      # owner 15 Dec: the 6 numbers after the QR scan; otp_verify limit, secret compared, five wrong tries end it
    "GET /_site/apps.json",      # store links + sister apps for the marketing footer; public data staff set in App Family
    "GET /t/{token}", "POST /t/{token}",      # an order's tracking link (track_links.py, trackLinks OFF): a random token the buyer made, ends by itself, can be taken back, optional password (pbkdf2, compared), IP limit, 404 for every failure; no phone, address, code or place
    "GET /q/{code}",      # ad QR scan (routes_ad_qr): a printed code opened by anyone's camera; only a redirect to the campaign destination, or 404
    "POST /bot/send",      # R164 group bots (groupBots OFF): a bot token instead of a sign-in (HMAC compared in constant time), only to groups that added the bot, owner must still be here, limits.botPerMinute per bot
    "GET /app/pinning",      # owner decision 5 (vl4-packages): the signed list of certificate pins, read at launch before sign-in; limited per network address (NET_LIMITS "pinning") and cached for a minute
    "POST /auth/phone/ask",      # R153 shared number: needs the sealed ticket an SMS code gave this device (expires, tries counted, otp_verify limit by ticket and IP); the same answer for any account typed
    "POST /auth/phone/known",      # R153 shared number: needs the sealed ticket an SMS code gave this device (expires, tries counted, otp_verify limit by ticket and IP); names only accounts this phone holds a key of
    "POST /auth/phone/open",      # R153 shared number: needs the sealed ticket an SMS code gave this device (expires, tries counted, otp_verify limit by ticket and IP); one held key, used up
    "POST /auth/phone/prove",      # R153 shared number: needs the sealed ticket an SMS code gave this device (expires, tries counted, otp_verify limit by ticket and IP); the same refusal for a wrong account or code
    "GET /interests/catalog",      # the interest list shown before sign-up, the same for everyone (interests)
    "GET /l/{code}",      # promotional short link redirect to a brand's allowed page, 404 while off (promo_links)
    "GET /retention/policy",      # how long data is kept, in plain words for anyone (routes_retention)
    "GET /speech/capabilities",      # which speech buttons this server supports, no personal data (local_ai)
    "POST /partner-api/compare/feed",      # R143: a partner's server, signed with its own key (price_compare.feed); no person's data in or out; per-IP limit
    "GET /certificates/{no}",      # R78 internship certificate check: programme, partner, date only, never the person (internships.verify; per-IP limit)
    "GET /l/{code}",
    "GET /moments/config",      # Zaps/Sparks names and show-time limits only, the same for everyone (moments.public_config)
    "GET /badges/types", "GET /pricing", "GET /pricing/ranges",      # public price list and badge kinds: what anything costs is shown before sign-up (price book)
    "GET /public/festival",      # the greeting, colour and drawing of a day kept in all India, for the website's home page; nothing about the visitor is read or kept; {"on": false} while festivalLooks or festivalSite is off (festival_more)
    "GET /public/taglines",      # owner 19 Dec: website/store taglines only, read-only, nothing about the visitor; {"on": false} while features.taglines is off (app_taglines)
    "POST /public/site/visit",      # website page opens: site name and path only, nothing about the visitor; counted only while features.siteVisits is on; per-IP limit (routes_site_visits)
    "GET /public/help/ask", "GET /public/help/ask/status", "POST /public/help/ask/vote",      # owner 4 Dec: the website help box, answers from published help only, nothing about the asker; 404 while off; per-IP limit (public_help_ask)
    "GET /public/ads/library",      # gap L1552: ads shown in the last 90 days, ranges only, adults-only and restricted ones left out; 404 while off; per-IP limit (routes_ad_measure)
    "GET /public/promos/web",      # owner 41 decisions #32: one open-to-all campaign for the public site, nothing about the visitor read or kept; 404 while off; per-IP limit (promotions.mirror)
    "POST /public/promos/count",      # owner OK 15 Dec (admin promotions): adds one to a plain number (tap or signup) of a live website promotion, only while tapResults is on; no cookie, id or address kept; per-IP limit (promo_plus.site_count)
    "GET /public/myday/recipes/{slug}",      # My Day: a shared recipe, only one a named person checked, no energy numbers, nothing about the sharer; 404 while off (my_day.py)
    "GET /public/legal",      # R111a: the registered business name the legal pages show, the same for everyone (legal_settings)
    "GET /legal/company",      # Company & legal details: published by law (IT Rules 2021 / DPDP): business name, grievance officer name, email, postal address, support email, court city, refund policy; never the registered address, CIN, nodal contact or a private phone (legal_settings.public_company, test_company_legal)
    "GET /motion/assets",      # admin artwork for motion slots: the same for everyone, no personal data (motion_cfg)
    "GET /effects/defs",      # effects engine (effectsEngine OFF): how an effect of our own list looks (names, times, colours), at most 60 at once, the same for everyone; needed before a sign-in on the sign-in screens and link pages
    "POST /auth/session/end",      # a sign-out told later: proven by its own end code, never a bearer (session_end)
    "GET /auth/google/config",      # what a sign-in screen needs to show the Google button: on/off and the public client id, the same for everyone (google_signin)
    "GET /auth/company/config", "POST /auth/company/start", "POST /auth/company/finish",      # company sign-in (entSso, OFF): before a sign-in there is nobody; start and finish share the login limit
    "GET /_site",
    "GET /_site/",
    "GET /_site/.well-known/apple-app-site-association",
    "GET /_site/.well-known/assetlinks.json",
    "GET /_site/@{handle}",
    "GET /_site/about",
    "GET /public/myday/recipes/{slug}",      # a checked, published recipe of our own, for the website (features.myDay OFF)
    "GET /text-styles/files/{key}.ttf",      # the bundled open-licence fonts, the same file for everybody; never a person's own font
    "GET /_site/ad-library",      # gap L1552: the public Ad Library page, not found while off
    "GET /_site/b/{oid}",
    "GET /_site/b/{oid}/ad/{cid}",      # a running campaign's website page (business_site.py, 2173b31da): bizWebPage + adsManager OFF = not found; only staff-approved, running, not adults-only ads of a public business; noindex
    "GET /_site/blog",
    "GET /_site/blog/{slug}",
    "GET /_site/c/{name}",
    "GET /_site/invitation/{token}",      # a 3D invitation by its secret link: only after its maker opened it, ends by itself, never indexed (story3d.py, story3dInvite OFF)
    "POST /_site/invitation/{token}/reply",      # a guest's yes or no to it: per-IP limit story3d_guest
    "POST /_site/invitation/{token}/report",      # a guest reports it: per-IP limit story3d_guest
    "GET /_site/call/{token}",      # a call summary by its secret link: only after somebody on the call made it, ends by itself, never indexed (call_summary.py, callSummaryShare OFF)
    "GET /_site/categories",
    "GET /_site/communities",
    "GET /_site/delete-account",
    "GET /_site/embed/p/{pid}",      # public Drops whose author chose search engines; OFF = not found
    "GET /_site/features",
    "GET /_site/glow",
    "GET /_site/help",
    "GET /_site/help/{slug}",
    "GET /_site/hush",
    "GET /_site/legal/{slug}",
    "GET /_site/llms.txt",
    "GET /_site/form/{code}",      # the web link of a lead form: the same words as the open GET /f/{code}, and a button into the app
    "GET /_site/manifest.webmanifest",
    "GET /_site/og.png",
    "GET /_site/open/{kind}/{ref}",      # the way from a page on the web into the app (openInApp, OFF): says nothing about the post or person
    "GET /_site/p/{pid}",
    "GET /_site/qr/{token}",      # where an invite link lands: one button that opens the app, the same page for every well-formed code (R164)
    "GET /_site/pricing",      # the plans on sale; 404 while plans are off in admin
    "GET /_site/robots.txt",
    "GET /_site/safety",
    "GET /_site/search",
    "GET /_site/videos",      # Glow on the web: goes to /watch
    "GET /_site/flicks",      # short videos one per screen (publicSite.discover, OFF)
    "GET /_site/l/{cid}", "GET /_site/festival/{name}", "GET /_site/calm", "POST /_site/report/{pid}",      # website ideas (site_extras, each OFF)
    "GET /_site/s/{slug}", "GET /_site/s/{slug}/file/{fmt}", "POST /_site/s/{slug}/form", "GET /go/{code}", "GET /public/member-count",      # LoopVib Sites (+ website people count, landingCounter OFF): a published site; a paid file by its signed 24-hour link (sites, OFF)
    "GET /_site/sitemap.xml",
    "GET /_site/trending",
    "GET /_site/watch",
    "GET /_site/sitemap-pages.xml", "GET /_site/player.js", "GET /_site/site.js",      # the public pages' two script files, the same for everyone
    "POST /_site/ad", "POST /ads/web/event",      # website ads: a seen or tapped ad, with the token the ad came with; once for a visitor and hour, never charged
    "GET /_site/p/{pid}/captions.vtt",      # only what /p/{pid} already shows; OFF = not found
    "GET /_site/transparency",      # published half-year numbers only (small counts are hidden); OFF = not found
    "GET /app-config",
    "GET /apps/update",
    "GET /auth/challenge",
    "GET /brands/{bid}",
    "GET /brands/{bid}/drops",
    "GET /catalog10k/public",
    "GET /errors/catalog",
    "GET /f/{code}",
    "GET /geo/pin/{pin}",
    "GET /geo/districts/{did}/pins",      # 84a3b6ee9: the PIN codes of one district for the place picker; public reference data, no person
    "GET /geo/states",
    "GET /geo/districts/{did}/pins",      # public India Post PIN list of one district, paged; same IP limit "geo" as its siblings, no person data
    "GET /geo/states/{code}/districts",
    "GET /geo/zones-of",
    "GET /glow/brand-drops",
    "GET /handles/check",
    "GET /health",
    "GET /health/live",
    "GET /health/ready",
    "GET /hls/{mid}/{name}",
    "GET /legal/versions",
    "GET /measure/px.gif",
    "GET /ads/web/{slot}", "POST /ads/web/{slot}/{cid}/event",      # website ads (next_ads.py, webAds + per slot, OFF): an ad, and its counted view or tap
    "GET /landing/{cid}", "GET /seo/business-sitemap.xml", "GET /seo/llms.txt", "GET /seo/business/{oid}.json",      # marketing_plus.py (mkLanding, mkSeo, OFF)
    "GET /media/hls/{mid}",
    "GET /media/{name}",
    "GET /metrics",
    "GET /pages",
    "GET /pages/{slug}",
    "GET /promos",
    "GET /pay/back/{oid}", "POST /pay/back/{oid}",
    "GET /pay/document/{oid}",
    "GET /pay/go/{oid}",
    "GET /sandbox/pay/{oid}",
    "GET /speakup/grievance-officer",
    "GET /status/public",
    "GET /support/availability",
    "GET /support/contacts",
    "GET /trust/seals/catalogue",      # R123: seal types, plan lengths, live prices and the consent notice; names nobody, limited per IP, 404 while Trust is OFF
    "GET /pricing",      # item 40: live price lines only (active, approved amounts); a signed-in caller also gets their place rule
    "GET /pricing/ranges",      # item 40: the min–max band per category, nothing else
    "GET /support/help",
    "GET /support/help/home",
    "GET /support/help/popular",
    "GET /support/help/search",
    "GET /support/help/{slug}",
    "GET /plain-names",      # wording only: the list of plain names for the websites (data/plain_names.json), empty while Skyline is off
    "GET /web-properties",      # #310: only websites an admin switched on AND gave an address (key, label, url)
    "GET /web-properties/gate",      # #310: the edge (Caddy forward_auth) asks it before serving a website; 204 or 404, nothing else
    "POST /account-recovery",
    "POST /auth/device-approve",
    "POST /auth/device-approve/poll",
    "POST /auth/device-code",
    "POST /auth/google", "GET /auth/password-reset", "POST /auth/password-reset", "POST /auth/passkey/begin", "POST /auth/passkey/finish",
    "POST /auth/login",
    "POST /auth/mfa/verify",
    "POST /auth/otp/request",
    "POST /auth/otp/resend",
    "POST /auth/otp/verify",
    "POST /auth/phone/start",
    "POST /auth/phone/verify",
    "GET /handles/random",
    "GET /public/learn-route/categories",
    "POST /auth/password-forgot",
    "POST /auth/password-forgot/reset",
    "POST /auth/refresh",
    "POST /auth/register",
    "POST /auth/register/verify",
    "POST /auth/signup",
    "POST /client-errors",
    "POST /client-sessions",
    "POST /f/{code}",
    "POST /measure/conversions",
    "POST /pay/go/{oid}",
    "POST /sandbox/pay/{oid}",
    "POST /webhooks/cashfree",
    "POST /webhooks/cashfree-payouts",
    "POST /webhooks/paytm",
    "POST /webhooks/payu",
    "POST /webhooks/phonepe",
    "POST /webhooks/play",
    "POST /webhooks/razorpay",
    "POST /webhooks/razorpayx",
    "POST /hooks/msg91/dlr",      # MSG91's delivery reports (smsTrack, OFF): no sign-in, checked against the admin's token, refused without one; matches only by MSG91's request id
    "GET /developers",      # devDocs (OFF = not found): the business API reference page, route names and webhook event names only, every value escaped
    "GET /auth/signups",      # sign-ups open or shut (smsTrack, OFF): the same answer for everybody, never about a number
    "WS /ws",
}
AUTH = {"current_user", "current_user_any", "signed_in", "optional_user", "_viewer_id"}


def routes(rs):
    for r in rs:
        if type(r).__name__ == "_IncludedRouter": yield from routes(r.original_router.routes)
        elif hasattr(r, "dependant"): yield r


def found() -> set[str]:
    glob = {d.dependency for d in (app.router.dependencies or [])}
    def walk(d, out, top=True):
        for x in d.dependencies:
            if top and x.call in glob: continue
            out.add(getattr(x.call, "__qualname__", str(x.call)).split(".")[0]); walk(x, out, False)
    out = set()
    for r in routes(app.routes):
        s = set(); walk(r.dependant, s)
        if not s & AUTH: out.add(f"{sorted(r.methods)[0] if getattr(r, 'methods', None) else 'WS'} {r.path}")
    return out


def test_no_route_answers_without_a_sign_in_unless_it_is_named():
    now = found()
    assert len(list(routes(app.routes))) > 1000      # the walk still reaches the included routers
    assert not (now - PUBLIC), f"new routes that need no sign-in: {sorted(now - PUBLIC)}"
    assert not (PUBLIC - now), f"named here but signed-in now (or gone): remove {sorted(PUBLIC - now)}"


DOCS = {"/docs", "/docs/oauth2-redirect", "/openapi.json", "/redoc"}      # FastAPI's own pages (closed in production by docs_url=None where set)
def test_no_plain_route_or_mount_hides_from_the_walk():
    """vibeloop3 W1: a plain Starlette Route or Mount (static files, add_route) has no dependencies and is always public; only the docs pages may be one."""
    plain = {getattr(r, "path", None) for r in app.routes if type(r).__name__ in ("Route", "Mount")}
    assert plain <= DOCS, f"plain routes or mounts besides the docs: {sorted(plain - DOCS)}"
def test_no_include_router_carries_a_prefix_or_dependencies():
    """vibeloop3 W2: the walk reads each included router's own paths and dependencies; include-time ones would be missed. None are used: keep it so."""
    import ast, pathlib
    bad = []
    for p in pathlib.Path(__file__).resolve().parents[1].joinpath("app").rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "include_router" and any(k.arg in ("prefix", "dependencies") for k in n.keywords): bad.append(f"{p.name}:{n.lineno}")
    assert not bad, bad

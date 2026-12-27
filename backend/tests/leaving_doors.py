"""Every route of the app against the one rule of app/leaving.py (who is leaving, erased or suspended is not shown outside chats). The machine looks at each route and everything it calls:
does something on the way build an answer with another person (user_json, creator_json, who, person_json, .name / .handle / .avatar in a dict, a select of User.handle) without a question
of RULES before it? Such a route stands below with its reason, or the test is red. It is the SECOND line: it shows that a rule is CALLED
on the way, not that it decides. The first is the sweep (leaving_sweep.py), which calls every GET with such a person in every table. Beyond a static rule: one person is asked about and everybody is
listed; a name put into a variable and then into an f-string; calls through objects. Not seen: names already stored in rows (notices, transactions, Loop.members, tickets) and what is sent by sockets inside chats: they stay, they are the receiver's own record."""
import ast
import pathlib

RULES = {"gone_for", "hidden_from", "leaving", "leaving_ids", "away_ids", "removed", "can_see", "viewable_post", "Viewer", "can_view", "profile_owner", "hidden_private", "no_sale", "Leaving", "Away", "away_sql", "personal_sql", "personal_hidden", "Personal"}   # Leaving: leaving.Leaving, the list asked about the people in hand (vibeloop8, scale)
IN_ADDONS = {"blocked_between", "blocked_ids", "blocked_set"}      # leaving's own there (the imports are looked at); in core files they know nothing of leaving and don't count

SHOW = {"user_json", "creator_json", "who", "person_json"}
PERSON = {"name", "handle", "avatar", "avatar_social", "avatar_chat"}

def red_routes(root=None, routes=None) -> dict:
    """{"METHOD /path": [the functions that name somebody unasked]}. root, routes: for the planted slips."""
    import app as package
    root = pathlib.Path(package.__file__).parent if root is None else root
    funcs, imports, info, red, unknown, n = {}, {}, {}, {}, [], 0
    for p in sorted(root.rglob("*.py")):
        rel = str(p.relative_to(root)); tree = ast.parse(p.read_text())
        imports[rel] = {a.asname or a.name: ((x.module or "").split(".")[-1], a.name) for x in ast.walk(tree) if isinstance(x, ast.ImportFrom) for a in x.names}
        for f in [x for x in ast.walk(tree) if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            funcs.setdefault((rel, f.name), []).append(f)      # same name twice in a file (nested ones): looked at together
    stem = {pathlib.Path(rel).stem: rel for rel in imports}

    def excused(fs, route: bool) -> set:
        """Only the route's own signed-in person, known by its Depends."""
        out = set()
        for f in fs if route else ():
            args = f.args.args + f.args.kwonlyargs; ds = [None] * (len(f.args.args) - len(f.args.defaults)) + list(f.args.defaults) + list(f.args.kw_defaults)
            out |= {a.arg for a, d in zip(args, ds) if isinstance(d, ast.Call) and "current_user" in ast.dump(d) or isinstance(d, ast.Call) and "write_limit" in ast.dump(d)}
        return out

    def look(k, route=False):
        if (k, route) in info: return info[k, route]
        rel, fs = k[0], funcs[k]; me = excused(fs, route); rules = RULES | (IN_ADDONS if rel.startswith("addons/") else set()); asks = emits = False; calls = set()
        person = lambda v: any(isinstance(x, ast.Attribute) and x.attr in PERSON and isinstance(x.value, ast.Name) and x.value.id not in me for x in ast.walk(v))
        for f in fs:
            for x in ast.walk(f):
                if isinstance(x, ast.Call):
                    c = x.func; name = c.id if isinstance(c, ast.Name) else c.attr if isinstance(c, ast.Attribute) else ""
                    if name in rules: asks = True      # called, not merely standing there
                    if any(kw.arg in PERSON and person(kw.value) for kw in x.keywords): emits = True
                    if name == "select" and any(isinstance(y, ast.Attribute) and y.attr in ("handle", "name") and isinstance(y.value, ast.Attribute) and y.value.attr == "User" for y in ast.walk(x)): emits = True
                    if isinstance(c, ast.Name):
                        m, a = imports[rel].get(name, (None, None))
                        calls |= {t for t in ((rel, name), (stem.get(m), a)) if t in funcs}
                    elif isinstance(c, ast.Attribute) and isinstance(c.value, ast.Name) and c.value.id in imports[rel]:
                        t = (stem.get(imports[rel][c.value.id][1]), c.attr); calls |= {t} if t in funcs else set()
                if isinstance(x, (ast.Name, ast.Attribute)) and (x.id if isinstance(x, ast.Name) else x.attr) in SHOW: emits = True      # called, handed to map(), through an alias
                if isinstance(x, (ast.List, ast.Tuple)) and isinstance(x.ctx, ast.Load) and any(isinstance(e, ast.Attribute) and person(e) for e in x.elts): emits = True
                if isinstance(x, ast.Assign) and any(isinstance(t, ast.Subscript) for t in x.targets) and person(x.value): emits = True
                if any(v is not None and person(v) for v in (x.values if isinstance(x, ast.Dict) else [x.value] if isinstance(x, ast.DictComp) else [])): emits = True
        info[k, route] = (asks, emits, calls); return info[k, route]

    def walk(rs):
        nonlocal n
        for r in rs:
            if hasattr(r, "endpoint") and hasattr(r, "methods"):
                n += 1
                if "/admin" in r.path: continue
                k = (r.endpoint.__module__.replace("app.", "", 1).replace(".", "/") + ".py", r.endpoint.__name__)
                if k not in funcs: unknown.append(r.path); continue
                todo, seen = [(k, True)], set()
                while todo:
                    x, route = todo.pop()
                    if x in seen: continue
                    seen.add(x); asks, emits, calls = look(x, route)
                    if asks: continue      # its question counts for itself and what it calls, never for its caller
                    if emits: red.setdefault(sorted(r.methods)[0] + " " + r.path, set()).add(x[0].split("/")[-1] + ":" + x[1])
                    todo += [(c, False) for c in calls]
            elif hasattr(r, "original_router"): walk(r.original_router.routes)
            elif hasattr(r, "routes"): walk(r.routes)
    if routes is None:
        from app import main
        walk(main.app.routes); assert n > 1500, n      # the machine really saw the app
    else: walk(routes)
    assert not [p for p in unknown if not p.startswith(("/docs", "/openapi", "/redoc"))], unknown
    return red

KEPT = {
    "Live bids (shop_bids.py, vl14, 27 Dec, shopBids OFF): products and stores through shop_view.many (visible, away_sql); a bidder is never named, only 'mine' or not": ["GET /shop/bids"],
    "What waits for a home helper (home_more.requests): the store's own people only (store_of); what, when, postcode and price, never the customer's name; the discounts it reads are rules, no person": ["GET /home/requests"],
    "Agreements with stores and delivery people (shop_agreements.py, vl10, 27 Dec, shopAgreements OFF): shop_admin._names gives the name of a state or a district, never of a person; the answers hold only the caller's own agreement": [
        "GET /shop/agreements", "GET /shop/agreements/{rid}", "POST /shop/agreements/{rid}/no", "POST /shop/agreements/{rid}/yes"],
    "Tables, waiting list and booking rules (shop_tables.py, shop_wait.py, shop_book_more.py, vl15, 27 Dec, all OFF). For the store's people only after shop_base.store_of: a guest is named by shop_wait.shape and shop_book.view, both ask gone_for first; a name typed at the door is the store's own. _row and drawing name days and tables. look, again, quote and pay answer a customer about the store and their own place or booking (shop_book._mine)": [
        "GET /shop/booking/again", "GET /shop/stores/{sid}/booking/again", "GET /shop/stores/{sid}/booking/days", "GET /shop/stores/{sid}/booking/times", "GET /shop/stores/{sid}/tables", "GET /shop/stores/{sid}/today", "GET /shop/stores/{sid}/wait/list", "GET /shop/stores/{sid}/wait/look", "POST /shop/booking/{bid}/pay", "POST /shop/bookings/{bid}/{step}",
        "POST /shop/stores/{sid}/booking/quote", "POST /shop/stores/{sid}/bookings", "POST /shop/stores/{sid}/tables/{tid}/state", "POST /shop/stores/{sid}/wait/add", "POST /shop/stores/{sid}/wait/{wid}/{step}", "PUT /shop/stores/{sid}/tables"],
    "What will you cook for so many people (shop_cooking.py, vl13, 27 Dec, shopCookFor OFF): checked recipes and, for each store that sells the parts, its name, distance and products, never a person": ["GET /shop/cook/{slug}"],
    "Ingredients and suppliers of a store (shop_pantry.py, shop_supply.py, vl15, 27 Dec, shopPantry / shopSuppliers OFF): each opens only for the store's own people (shop_base.store_of) or the business's owner and admins (biz_extra). The names are those of ingredients, dishes and the store's own typed supplier book (a firm and whom to ask for, written by the store); nobody of LoopVib is looked up": [
        "DELETE /org/places/{iid}", "DELETE /org/suppliers/{iid}", "GET /org/health", "GET /org/places", "GET /org/reorder", "GET /org/suppliers", "PUT /org/places", "PUT /org/suppliers", "GET /shop/stores/{sid}/pantry", "GET /shop/stores/{sid}/pantry/dishes", "GET /shop/stores/{sid}/pantry/{iid}", "GET /shop/stores/{sid}/suppliers/{i}", "GET /shop/stores/{sid}/supply", "GET /shop/stores/{sid}/supply/suggest",
        "PATCH /shop/stores/{sid}/pantry/{iid}", "POST /shop/stores/{sid}/pantry", "POST /shop/stores/{sid}/pantry/{iid}/moves", "POST /shop/stores/{sid}/supply-orders", "PUT /shop/stores/{sid}/pantry/dishes/{pid}", "PUT /shop/stores/{sid}/suppliers/one"],
    "Money sent to a store or a delivery person (money_sending.py, vl15, 27 Dec, shopSettle OFF): a store's money opens only for its own people with the accounts role (_store asks shop_base.store_of), a delivery person's only for themselves (u.id). The answers hold amounts, days, reasons and references; the handle of the staff member stays in the kept row and is not in _all, ask_json or statement": [
        "GET /shop/driver/money/sent", "GET /shop/driver/money/statement", "POST /shop/driver/money/ask", "GET /shop/stores/{sid}/money", "GET /shop/stores/{sid}/money/sent", "GET /shop/stores/{sid}/money/statement", "POST /shop/stores/{sid}/money/ask"],
    "Walk me home (walk_home.py, vl15, 26 Dec, walkHome OFF; tests/test_live27_city.py). Every name passes walk_home._with, which asks gone_for and the block. One exception, as in Help in danger: while a walk runs, the walker is still shown to the friends they chose for it, also when they are leaving LoopVib (never erased or stopped): an alarm must not open an empty page. After its end gone_for holds again": [
        "GET /me/walk-home", "POST /me/walk-home", "PUT /me/walk-home", "POST /me/walk-home/fine", "POST /me/walk-home/more", "POST /me/walk-home/take", "POST /me/walk-home/off", "POST /me/walk-home/stop", "GET /walk-home/{wid}", "POST /walk-home/{wid}/answer"],
    "festival words (festival_looks.words, festival_more.make, vl15, festivalLooks / festivalMaker OFF): approved greetings from the festival book; {name} is filled only with the caller's own name; no other person is read or shown, nothing is sent": ["GET /me/festivals/words", "GET /business/festivals", "POST /me/festivals/make"],
    "Page 99 (26 Dec, OFF): the cells of the person's own bill or form, read from their own photo (raji_paper.row); and names of public accounts in another app that the person typed (cross_more.py). Nobody of LoopVib is named or written to": ["POST /raji/papers/row", "PUT /me/cross/rivals"],
    "Secret chat (secret_chat.py, vibeloop10, secretChat OFF): the phone says it has a text, inside a chat the person is in (get_conv); the answer is a count, nobody is named or written to": ["POST /conv/{cid}/secret/got"],
    "Search: categories and best results first (search_categories.py, search_ux.log_one, vibeloop10, searchCategories OFF): the log keeps words under a name that is new every day (_who); the answer holds counts of different people a day per word, never who. People in v3 pass the same doors as GET /search/all": ["GET /search/categories", "GET /search/v3"],
    "Look after an elder (family_care.py, elderCare OFF): the only name in the answer is that of the person's own medicine": ["PUT /me/elder/care"],
    "Swap skills (pairs_more.py, skillPairs OFF): a listing is shown only after near_base.meets(), which asks gone_for, the block and the age": ["GET /skills/pairs"],
    "refund-request rule (rji_auto.on_ticket, vibeloop10, rajiTicketRules OFF): the shop owner's own notice names the buyer's handle on that owner's own order; nothing is sent to the buyer": ["POST /me/refund-requests"],
    "claim a place by SMS code (places_next.py, vibeloop4, placeClaimSms OFF): the person claims for their own checked business; the answer is only {claimed: true}, nobody else is named": ["POST /business-list/{pid}/sms-check"],
    "LoopVib Sites (sites.py, vibeloop9, sites OFF): the maker's own site only (mine()); the phone and e-mail are what the maker types for their own resume, site or card, published only when they choose": ["POST /me/sites", "PUT /me/sites/{sid}", "POST /me/sites/{sid}/backup"],
    "Trusted contacts (trusted_contacts.py, vibeloop3, trustedContacts OFF): a person who lost their account named you as a trusted contact; you see only their name and handle to say yes or no, for 7 days": ["GET /me/vouch-asks"],
    "LoopVib Sites contact form (sites_manager.py, vibeloop9, sitesForms OFF): the visitor types their own name and contact to write to the site's maker; it goes to that maker only and is kept 180 days": ["POST /_site/s/{slug}/form"],
    "Pets part 3 (vibeloop10, pet_fun.py): every route opens only for the pet's own owner (pet_care._own), except the playdate/adoption board, which lists only pets their owners opened, leaves out blocked people both ways and drops a listing with the pet, and all it keeps is in KV petbook/petstories, removed with the pet and the account (pet_care.forget_pet).":
        ["GET /pets/fun/board/{kind}", "GET /pets/fun/{pid}/birthday", "PUT /pets/fun/{pid}/birthday", "GET /pets/fun/{pid}/memory", "PUT /pets/fun/{pid}/memory", "GET /pets/fun/{pid}/passport"],
    "RAJI packing list (vibeloop10, raji_life.py): a list made from what is sent in the request; nothing is read from another person and nothing is kept.":
        ["POST /rji/life/pack"],
    "vl8 parts (more_parts.py, 21 Dec, all OFF): looks and makers read products and stores through shop_view.many / visible (away_sql) and seller_gone; a helper's card and grocery list go through _helper, which asks seller_gone (leaving, erased, suspended or blocked: the same 404); the list holds item words, no person": ["POST /shop/me/looks", "GET /shop/makers", "GET /home/helpers/{sid}/needs", "GET /home/helpers/{sid}/card"],
    "RAJI shared skills and chains (raji_crew2.py, vibeloop2, rajiSharedSkills / rajiSkillChains OFF): shared_list drops owners gone_for the asker through raji_crew._shown; a chain runs the asker's own skills over loop_research/shop_find, which hide gone store owners the same way; nothing is sent to anybody": ["GET /raji/skills/shared", "POST /raji/chains/run"],
    "video chapters (studio_chapters.py, vibeloop2, studioChapters OFF): the author names chapters on their own video post; no other person is read or shown": ["PUT /posts/{pid}/chapters"],
    "split bills (chat_upi.py, vibeloop4, splitBill + chatUpi OFF): a message in a group chat the caller is in (get_conv), through the ordinary send_into checks; the card lists members of that chat only": ["POST /conv/{cid}/upi-split", "GET /upi-splits/{sid}"],
    "festival savings goal (savings_goal.py, vibeloop4, festivalSavings OFF): the caller's own numbers only; it returns no other person": ["POST /me/savings-goals"],
    "website ads (next_ads.py, vibeloop4, webAds + per-slot OFF): public, no sign-in; returns one campaign's ad text and link only, never a person or their data": ["GET /ads/web/{slot}"],
    "RAJI ad suggestions (marketing_plus.py, vibeloop4, mkRaji OFF): the caller's own campaigns by name; no person": ["GET /business/ads/advice"],
    "place prices and offers (places_next.py, vibeloop4, placeMenu / placeOffers OFF): only the business that claimed the place writes; the answer is its own prices or offer": ["PUT /places/{pid}/menu", "PUT /places/{pid}/offer"],
    "lead team league (leads_next.py, vibeloop4, leadLeague OFF): the owner's own team members by @name with leads won; only people the owner put in their own team": ["GET /business/leads/league"],
    "lead team (lead_plus.py, vibeloop4, leadPlus OFF): the form owner names their own team by @name; the answer gives back only the ids they named": ["PUT /lead-forms/{fid}/plus"],
    "business bills (money_bills.py, vibeloop9 footer, madeWithFooter OFF): the caller's own bill only (_mine); the footer reads the book owner's switch and returns no person": ["GET /me/money-bills/{did}/pdf", "POST /me/money-bills/{did}/mail"],
    "State League (glow_lists.py, vibeloop7, stateLeague OFF): names only creators that regional_trends.compute already counts (public, not private, not leaving), minus people the viewer blocked": ["GET /glow/league"],
    "pay ways (pay_direct.py, vibeloop5, paySellerUpi / payDirectUpi OFF): the buyer's own order only (404 for anybody else); it names the store the buyer chose and its UPI ID, as a shop page does, never a person": ["GET /shop/orders/{oid}/seller-upi"],
    "profile + posting (profile_post_more.py, vibeloop5, guestbook / placeCard OFF): a guestbook note goes to that profile's owner only, waiting for their yes; a place card names a map place on the author's own post, never a person": ["POST /people/{handle}/guestbook", "PUT /posts/{pid}/place"],
    "store desk (biz_money.py, vibeloop5, bizMorning / bizGstMonth OFF): the store's own staff only (store_of role); it names the store, totals only, never a buyer": ["GET /shop/stores/{sid}/gst-month", "GET /shop/stores/{sid}/morning"],
    "money next (money_next.py, vibeloop5, all OFF): family spends only for people who shared theirs with the asker (consent, can be taken back), totals only; a counter QR names the asker's own store and its UPI ID": ["GET /me/wallet/family", "GET /shop/stores/{sid}/counter-qr"],
    "lead purchases (lead_price.py, vibeloop5, lead billing OFF): the business's own ad wallet only; it names its own forms, never a person who answered": ["GET /me/leads/purchases"],
    "RAJI leads spend (rji_leads.mine reads lead_price.spend_summary, vibeloop10/vibeloop5): the asker's own lead wallet as totals only (leads, paise spent, paise given back); no buyer is named": ["GET /rji/leads"],
    "RAJI research, skills and crew runs (raji_crew.py, vibeloop10): the asker's own request only, read from public help and their own RAJI data; nothing is sent to another person": ["GET /raji/research", "PUT /raji/skills", "POST /raji/skills/run", "POST /raji/crew/run"],
    "RAJI asks the same cancel for the person after they confirm (rji_pay_help.cancel calls pay_direct.cancel_mine, vibeloop10): the caller's own order only, same checks as the door below": ["POST /rji/pay/order/{oid}/cancel"],
    "RAJI tells finance about a payment problem for the person after they confirm (rji_pay_help.problem calls pay_direct.tell_problem, vibeloop5): the caller's own order only (404 for anybody else); it tells the store owner of that order, as the buyer's own report does, and returns no person": ["POST /rji/pay/problem"],
    "cancel an unpaid payment (pay_direct.void, vibeloop5): the caller's own order only; PO.check may run the paid path, which tells the people of that payment as any payment does, and returns no person": ["POST /me/orders/{oid}/cancel"],
    "quotations (biz_quotes.py, vibeloop4, bizQuotes OFF): a message in a 1:1 chat both are already in (get_conv), through the ordinary send_into checks": ["POST /conv/{cid}/quotes", "POST /quotes/{qid}/answer"],
    "customer lists (ads_reach.py, vibeloop4, adsCustomerList OFF): users are read only to match hashes; the business gets a count (none under the minimum), never a person": ["POST /business/audience-lists"],
    "an urgent report (routes_speakup.py _urgent_staff, vibeloop8): target_info is read only to leave the reported person out of the staff who are told; the answer and the notice name nobody": ["POST /speakup"],
    "Clear chat (chat_story_extras.py, vibeloop4, clearChat OFF): only marks the caller's own copy as cleared after get_conv checks membership; it returns no person and sends no message": ["POST /conv/{cid}/clear"],
    "split orders (shop_order_split.py, vibeloop5): the only names are of products in the caller's own order part (buyer or that store's people); nobody's person name. Weighed answers with grams and paise only; the words by and who it reads in the money are a role (store, loopvib), never a person": ["POST /shop/stores/{sid}/parts/{pid}/lines/{lid}/weighed", "GET /shop/orders/{oid}/parts/{pid}/ships", "POST /shop/orders/{oid}/parts/{pid}/lines/{lid}/cancel", "POST /shop/stores/{sid}/parts/{pid}/lines/{lid}/cancel", "POST /shop/stores/{sid}/parts/{pid}/split", "POST /shop/stores/{sid}/parts/{pid}/later"],
    "test stores and the contact of a store (shop_trial.py, shop_checks.py, vibeloop14, storeTrial / shopContact OFF): the contact is the owner's own words back to the owner; a test order names its buyer only to that store's people, and only stores the person may test (seller_gone) are listed": [
        "PUT /shop/stores/{sid}/contact", "GET /shop/trials", "GET /shop/trials/{sid}", "POST /shop/trials/{sid}/orders", "POST /shop/trials/{sid}/orders/{oid}/{step}"],
    "special days and free times (shop_days.py, LoopVib15, shopDays / shopSlotPlan OFF): the names are of days (a festival, a holiday), typed by the store or by staff; nobody's person name": ["GET /shop/stores/{sid}/days", "GET /shop/stores/{sid}/slots", "PUT /shop/stores/{sid}/days"],
    "suppliers (shop_supply.py, vibeloop8): names and phones of a store's own suppliers, typed by that store's managers, shown only to its stock people": ["PUT /shop/stores/{sid}/suppliers"],
    "loyalty points (shop_loyalty.py, vibeloop10): the only name is the store's own, on the caller's own points line; a store that left or is closed gets 404": ["GET /shop/points/stores"],
    "chat engines (engine_chat.py, vibeloop10, all OFF): get_conv/get_msg let only the members in; the only name is the caller's own, in the chat's own system line; the flame names the other member as the chat's own streak page does": ["PUT /conv/{cid}/vanish", "POST /conv/{cid}/flame/freeze"],
    "crowd choir (engine_chat.py, LoopVib15, crowdChoir OFF): get_conv lets only the members in and the answer leaves out who is blocked or away (Away); hiding and taking back name nobody, and one's own voice can be taken back after leaving": ["PUT /conv/{cid}/choir", "PUT /conv/{cid}/choir/{uid}/hide", "DELETE /conv/{cid}/choir/{uid}"],
    "secret chat (secret_chat.py, vibeloop10): get_conv lets only the two members in; the only name is the caller's own, in the chat's own system line": ["PUT /conv/{cid}/secret"],
    "ride share link (track_links.py, vibeloop10, trackLinks OFF): lift_more.share_view answers only the rider, with the driver's first name and car, never a phone, plate or address": ["POST /lift/rides/{rid}/links", "GET /lift/rides/{rid}/links", "DELETE /lift/rides/{rid}/links/{token}"],
    "tracking link (track_links.py, vibeloop10, trackLinks OFF): only the driver's first name while bringing it, on a link the buyer made; ends with the buyer's account or the switch": ["POST /t/{token}"],
    "RAJI's picked chats (rji_auto._picked, vibeloop6, 26 Dec): only chats the caller picked themselves and is still in, by the name their own chat list shows; a hidden or locked chat has no name": [
        "GET /rji/autochat",
    ],
    "RAJI in Hush (raji_hush.py, vibeloop10): cards come only from search_all finders, each with away_sql and its own visibility rule": ["POST /rji/hush/find"],
    "a post card for a story (reposts.py, vibeloop2): the author is named only through card_post, which refuses a removed, private, blocked, 18+ or early post and one whose author turned reposts off": ["GET /sparks/cards/{pid}"],
    "a business's own website page (biz_webpage.py, vibeloop9): the name is a campaign's, its own ad, not a person's; only the business signed in reads it": [
        "DELETE /org/web-page/send", "GET /org/web-page", "POST /org/web-page/again/{n}", "POST /org/web-page/send", "PUT /org/web-page"],
    "my own payments and their bills (transactions.py, vibeloop9): the one name is the caller's own, on their own bill; somebody else's id gets 404": ["GET /me/transactions/{tid}", "GET /me/transactions/{tid}/file"],
    "home services, vibeloop8: a helper is a store named by its own name, and helper() refuses one whose owner is gone, suspended or has blocked the person (seller_gone); the customer is named only by shop_book.view, after gone_for, and never in a request": [
        "GET /home/bookings/{bid}", "GET /home/bookings/{bid}/pass", "GET /home/bookings/{bid}/receipt", "GET /home/helpers", "GET /home/helpers/{sid}", "GET /home/now", "GET /home/start", "GET /home/stores/{sid}", "POST /home/any", "POST /home/any/price", "POST /home/bookings/{bid}/{step}", "POST /home/helpers/{sid}/book", "POST /home/requests/{bid}/{word}", "PUT /home/stores/{sid}"],
    "a quotation between a creator and a brand person (creator_deals.py, vibeloop3): every route first goes through _pair, which asks gone_for both ways and the blocks; only the two sides of that enquiry": [
        "POST /me/enquiries/{eid}/quote", "POST /me/quotes/{eid}/answer", "POST /me/quotes/{eid}/send", "POST /me/quotes/{eid}/withdraw"],
    "creator campaigns (brand_campaigns.py, vibeloop9): _two asks marketplace._away before anything of the other side is shown; the rest names the caller's own brand": [
        "GET /applications/{aid}", "POST /applications/{aid}/agree", "POST /applications/{aid}/answer", "POST /applications/{aid}/dispute", "POST /applications/{aid}/offers", "POST /applications/{aid}/rate",
        "POST /briefs", "POST /briefs/{bid}/invite", "POST /briefs/{bid}/{action}"],
    "the caller's own account, joining fee and plan (join_fee.py, routes_money.py, vibeloop5): no other person is read or named": ["GET /me/join/access", "POST /me/join/pay"],
    "my own work and the institution I ask for (employees.py, institutions.py, vibeloop9): the one name is the caller's own, or the name of the place": ["GET /me/work", "POST /me/work/{eid}/yes", "POST /institutions"],
    "a collection played in order (glow_library.py, vibeloop7): _visible leaves out posts of people who left, are suspended or blocked before posts_json gets them": ["GET /collections/{cid}/playlist"],
    "Google's own server tells us about a purchase (play_billing.hook, vibeloop6): no person reads the answer; the buyer and the creator get their own notices": ["POST /webhooks/play"],
    "one's own earnings of a month as a file (routes_books._to_read, vibeloop5): it names only the person who asks": ["GET /me/earnings/statement"],
    "listen together (more_chat.py, vibeloop5): only for people of that chat; _listen asks gone_for before it names who is listening, and who added a song is an id. The scan reaches publish_msg through get_conv's own calls": [
        "GET /conv/{cid}/listen", "POST /conv/{cid}/listen"],
    "all my chat files (more_chat.py, vibeloop5): only files of chats the caller is in now; the one name is the chat's title, as the chat list shows it (chats stay for the other side); who sent a file is an id": [
        "GET /me/files/all"],
    "the shared board (shared_board.py, vibeloop7): its one name is asked with gone_for; the live events carry a name only when that person just opened it, to people who haven't blocked them": ["GET /conv/{cid}/board", "POST /conv/{cid}/board", "POST /conv/{cid}/board/want", "POST /conv/{cid}/board/keys",
        "POST /conv/{cid}/board/marks", "DELETE /conv/{cid}/board/marks/{ref}", "POST /conv/{cid}/board/clean", "DELETE /conv/{cid}/board"],
    "keep this chat private (more_chat.py, vibeloop5): the note in the chat names only the caller, who just pressed it, through publish_msg, whose rules hold": ["PUT /conv/{cid}/private"],
    "a plan that renews by itself (pay_saved.py, vibeloop5): the caller's own plan and saved way to pay; the name renewal() gives is the plan's": [
        "GET /me/subscription/auto-renew", "PUT /me/subscription/auto-renew"],
    "the Business API (biz_api.py, vibeloop4): key_view and tpl_view name the business's own keys and templates, not people; a send goes to one customer who said yes or wrote first, through send_into (blocks and leaving checked there)": [
        "GET /business/api", "POST /business/api/keys", "PUT /business/api/keys/{kid}", "DELETE /business/api/keys/{kid}", "POST /business/api/keys/{kid}/rotate",
        "POST /business/api/templates", "GET /business-api/templates", "POST /business-api/messages"],
    "release 23, read one by one (vibeloop4, 16 Dec): the name written here is a plan's, an ad's, a code's, a file's, a map stop's or the caller's own; counts name nobody": [
        "GET /me/subscription/change-now", "POST /me/subscription/change-now", "GET /me/subscription/pause", "POST /me/subscription/pause", "POST /me/subscription/unpause",
        "GET /me/moods/archive/{sid}", "GET /raji/marketing", "POST /raji/map/points", "POST /me/shop-visits/codes", "POST /business/campaigns/reach", "POST /media/moving", "GET /media/moving/{name}",
        "POST /rji/chat", "POST /rji/duet/{conv_id}/ask", "PUT /status/{sid}/audience", "POST /pay/go/{oid}", "PUT /me/billing-details"],
    "release 23, behind a question the machine doesn't follow (vibeloop4, 16 Dec): _shop, _near, _friend and _seen ask gone_for before the shop, the family member or the one who shares a place is named": [
        "GET /shop-visits/{code}", "POST /shop-visits/{code}", "GET /me/duo", "GET /me/duo/{uid}/feed", "GET /family-shield", "PUT /family-shield", "PUT /family-shield/trusted", "POST /family-shield/tell", "GET /live-location/{sid}"],
    "Elder Mode's photos (elder_mode.py): pictures from the person's own chats with the name of who sent them, as the chat itself shows": ["GET /me/elder/photos"],
    "rental shops' vehicles (shop_vehicles.py, vibeloop1): the name is the vehicle's model, the shop is a checked business; no person is named": [
        "GET /org/vehicles", "POST /org/vehicles", "PATCH /org/vehicles/{vid}", "GET /travel/rentals"],
    "stays, tours and parking (mobility.py, vibeloop7): the name is the room, tour or parking place, the shop is a checked business; no person is named": [
        "GET /org/listings", "POST /org/listings", "PATCH /org/listings/{lid}", "GET /travel/listings"],
    "a pet's care plan (pet_care.py, vibeloop10): the pet's name, for the pet's own owner only": ["GET /pets/plan/{pid}"],
    "a One Tap answer (onetap_requests.py, vibeloop3): only the two sides of that request; the buyer's name comes from _names, the notice goes to the buyer alone, only if they said yes, and says nothing of the request": [
        "POST /onetap/requests/{rid}/answer"],
    "a shop order's delivery (shop_shipping.py, vibeloop4): only the buyer or the seller of that order; the address is the buyer's own, and the chat note goes into their existing order chat through publish_msg, whose rules hold": [
        "PUT /biz-orders/{oid}/address", "POST /biz-orders/{oid}/shipped", "POST /biz-orders/{oid}/received"],
    "a plan handed over (plan_give.py, vibeloop5): both names come from _to and _got, which ask gone_for first; whoever left is not named and the offer counts no more": [
        "GET /me/subscription/give", "DELETE /me/subscription/give"],
    "pay in parts (pay_parts.py, vibeloop5): the next part of the caller's own order; create_order answers with that order only and names nobody": [
        "POST /me/orders/{oid}/parts/pay"],
    "creator early access (L1415, early_access.py, vibeloop4): the buyer pays for one Drop; create_order answers with the caller's own order only, and a leaving or blocked author's Drop is never offered": [
        "POST /posts/{pid}/early-access/buy"],
    "share groups (chosen_posts.py): the only name written here is the group's own, as its owner typed it; the people are picked() and listed by _people(), which leave out who is leaving": [
        "PUT /me/share-groups"],
    "the person's own choices for the mark on saved media (watermark.py, vibeloop2): the one name in the answer is the caller's own handle, as the mark will show it; no other person is read. The ad-picture routes draw that same mark for the caller": [
        "GET /me/watermark/choices", "PUT /me/watermark/choices", "GET /ads/pictures/mark", "POST /ads/pictures/unmark", "POST /ads/pictures/video"],
    "send to my own devices (owner 12 Dec (e), vibeloop9): only the caller's own items between the caller's own devices; 'from' is a device id of the caller, never another person": ["POST /me/handoff"],
    "Creator Room (L754): the creator opens a private Hush group with their own team; every POST /conv rule holds (blocks, leaving people left out), so the answer is the caller's own group": ["POST /me/team/room"],
    "one's own sign-up ID check (R193, signup_id.py): /me/signup-id reads only the caller's own documents and profile and answers with the state and the pre-check of their own latest document, never another person": [
        "GET /me/signup-id"],
    "the caller's own creator profile and their own polls (tab vibeloop5): /me/identity reads and writes only the caller's identity row; a new Tribe Poll answers with its maker, who is the caller; close answers with no maker (by None); poll settings answer only {who}. Nobody else is named; the poll list hides people who are leaving": [
        "GET /me/identity", "PUT /me/identity/active", "PUT /me/identity/creator", "POST /towns/{tid}/polls", "POST /towns/{tid}/polls/{pid}/close", "PUT /towns/{tid}/polls/settings"],
    "download of one chat photo or video (R184 item 1, Save): the requester must already be a member (get_conv); the answer is only the signed file address and the file's own name, never a person (routes_chat2.save_one; the scan reaches publish_msg by a name clash)": [
        "GET /conv/{cid}/messages/{mid}/download"],
    "a group's own sticker labels: words and one of our drawings; who added one is a keyed hash, never a person (L736 Inside Joke, tab vibeloop6)": [
        "GET /conv/{cid}/stickers", "POST /conv/{cid}/stickers", "DELETE /conv/{cid}/stickers/{sid}"],
    "Ads Manager running-campaign budget (R177, bg vibeloop3, 8 Dec): PUT /business/campaigns/{cid}/budget is a business-role-gated route on the advertiser's own campaign "
    "(lower: campaigns.write; raise: the owner only). The answer is the campaign's own record; a raise above the admin threshold answers 202 with the approval request, which names the "
    "business's campaign and the amount, not a person who is leaving. Behind adsBudgetChange (OFF)": [
        "PUT /business/campaigns/{cid}/budget"],
    "Ads Manager ad groups (tab vibeloop3): PUT /business/campaigns/{cid}/groups answers the campaign's owner with their own groups, placements, targeting words and their own creatives; nobody else is named": [
        "PUT /business/campaigns/{cid}/groups"],
    "the website's price page: LoopVib's own plans on sale (plan_json names no person)": [
        "GET /_site/pricing"],
    "Glow Business (R169, tab vibeloop3): the plan tiers are LoopVib's own plans set by staff (plan_json names no person); PUT /business/community answers the business owner with a Town they run themselves (community_of checks owner_id), so nobody else is named": [
        "GET /business/plan-tiers", "GET /business/ads-plan", "PUT /business/community"],
    "the person's own capsules: every capsule on these routes is the caller's own (owner_id == the caller), so capsule_json/who names only them; names nobody else (R167-08, tab vibeloop7)": [
        "GET /vibe-capsules", "POST /vibe-capsules", "POST /vibe-capsules/place", "POST /vibe-capsules/{cid}/arrived"],
    "the person's own: their avatar picture made for themselves, and their own Zap-count choice; neither names anybody else (tab vibeloop6)": [
        "POST /me/avatar-maker", "PUT /me/snap-score"],
    "avatars in use (tab vibeloop15): `who` is one of our own DRAWN people (a name from our picture set, no account) or the caller's own avatar; the answers are that list, a picture, a sticker, a film job or a template of the caller's own; no account of anybody else is read or named": [
        "GET /me/avatar/people", "GET /avatar-film/{mark}/{name}", "PUT /me/avatar/pictures", "POST /me/avatar-maker/person", "POST /me/avatar-stickers", "POST /me/avatar-stickers/preview", "POST /rji/studio/avatar",
        "GET /studio/templates", "POST /studio/templates/{tid}/film", "POST /studio/projects/{did}/render"],
    "one search (R165, vibeloop9): people, authors and owners pass here()/away_sql and gone_for (_people, _authors_ok); the only name the checker sees is a travel place's name (_travel), which is a place, not a person": [
        "GET /search/all"],
    "seller edits own product; names nobody else (R72 product colours, vibeloop7)": [
        "PUT /store/products/{pid}/variants"],
    "the person's own Saathi conversation: feedback names nobody, and the learning rows hold help-article words and a keyed hash only (R71, vibeloop2)": [
        "POST /assistant/conversations/{cid}/feedback"],
    "no person's name: price-item names (price book), a staff handle into the audit, the live's own fields without its host (FINAL B, vibeloop2)": [
        "GET /badges/types", "GET /me/service-orders", "GET /me/service-orders/{oid}/receipt", "GET /media/{name}", "GET /pricing", "POST /auth/session/end",
        "POST /live/scheduled", "POST /live/scheduled/{lid}/remind", "POST /live/scheduled/{lid}/start", "POST /me/badges/{t}/apply", "POST /pricing/quote", "POST /pricing/quotes/{qid}/confirm"],
    "company budgets, approvals and campaigns (Enterprise, vibeloop4): the names are the company's own brands, branches and campaigns; the one person named is a team member who asked or decided, for the same company's staff, like GET /ent/people": [
        "GET /ent/approvals", "GET /ent/budgets", "GET /ent/campaigns", "GET /ent/campaigns/{i}", "GET /ent/campaigns/{i}/report", "POST /ent/campaigns", "POST /ent/campaigns/check", "POST /ent/campaigns/{i}/send",
        "POST /ent/campaigns/{i}/{what}", "POST /ent/deals", "PUT /ent/campaigns/{i}",
        "POST /ent/payments/{pid}/pay",      # create_order: the caller's own order
    ],
    "an ad is charged and the company's budget may reach its limit (enterprise_budgets._alert): the notice to the company names its own brand or branch; the answer to the caller says nothing of it": [
        "GET /ads/slot", "GET /feed/v2", "GET /pay/back/{oid}", "POST /pay/back/{oid}", "POST /ads/creatives/{crid}/event-join", "POST /ads/campaigns/{cid}/event", "POST /ads/creatives/{crid}/lead", "POST /boosts/seen", "POST /business/campaigns/{cid}/billing-events/{eid}/dispute",
        "POST /business/promo", "POST /me/orders/{oid}/check", "POST /sandbox/pay/{oid}",
    ],
    "inside a chat: the members' own record (leaving.py: chats stay); publish_msg sends a chat message to the chat's members only": [
        "GET /conv/{cid}/day", "GET /conv/{cid}/everyone", "PUT /conv/{cid}/everyone", "GET /conv/{cid}/history", "PUT /conv/{cid}/history", "POST /conv/{cid}/live-location", "POST /messages/{mid}/keep", "POST /messages/{mid}/unkeep",
        "DELETE /call-plans/{mid}", "GET /conv/{cid}/call-plans", "POST /conv/{cid}/call-plans",      # a planned call: a card in the chat, to its members
        "PUT /conv/{cid}/theme",
        "DELETE /addons/b15/convs/{cid}/cards/{card_id}", "DELETE /addons/b15/countdowns/{cd_id}", "DELETE /addons/b15/place-notes/{note_id}", "DELETE /addons/b16/lost/{lid}", "DELETE /addons/b16/packing/{pid}", "DELETE /addons/b16/recipes/{rid}", "DELETE /addons/b16/workouts/{wid}", "DELETE /addons/b17/plan-polls/{pid}", "DELETE /addons/b6/convs/{cid}/birthdays", "DELETE /addons/b6/plans/{pid}", "DELETE /addons/b7/chores/{xid}", "DELETE /addons/b7/lends/{lid}", "DELETE /addons/b7/santa/{sid}", "DELETE /addons/b7/trips/{tid}", "DELETE /addons/b7/watch/{wid}", "DELETE /addons/b8/jar/{jid}", "DELETE /addons/b8/notes/{nid_}", "DELETE /addons/b9/budgets/{bid}", "DELETE /addons/b9/confessions/{fid}", "DELETE /addons/b9/shelf/{sid}", "DELETE /addons/pacts/{pid}", "DELETE /addons/tabs/{tid}", "DELETE /conv/{cid}/bans/{uid}", "DELETE /conv/{cid}/boost", "DELETE /loop-chat/requests/{rid}", "DELETE /loop-chat/tasks/{rid}", "GET /conv/{cid}/boost", "GET /conv/{cid}/games", "GET /conv/{cid}/group/extras", "GET /conv/{cid}/group/held", "GET /conv/{cid}/group/modlog", "GET /conv/{cid}/group/reports", "GET /conv/{cid}/group/roles", "GET /conv/{cid}/media", "GET /conv/{cid}/messages", "GET /conv/{cid}/nicknames", "GET /conv/{cid}/planned", "GET /conv/{cid}/threads/{mid}", "GET /conv/{cid}/topics", "GET /conv/{cid}/topics/{tid}/messages", "GET /conv/{cid}/translate", "GET /conv/{cid}/voice-room", "GET /games/{gid}", "POST /addons/b9/confession-boxes/{bid}/notes", "POST /addons/b9/confessions/{fid}/react", "POST /businesses/{biz}/cart/order", "POST /conv/{cid}/archive", "POST /conv/{cid}/batch", "POST /conv/{cid}/boost", "POST /conv/{cid}/catalogue-card", "POST /conv/{cid}/file-request", "POST /conv/{cid}/games", "POST /conv/{cid}/group/held/{hid}", "POST /conv/{cid}/pay-request", "POST /conv/{cid}/upi-request", "GET /upi-requests/{rid}/link", "POST /conv/{cid}/read", "POST /conv/{cid}/screenshot", "POST /games/{gid}/leave", "POST /games/{gid}/move", "POST /games/{gid}/tick", "POST /loop-chat/requests/{rid}", "POST /loop-chat/tasks/{rid}", "POST /me/hush-business/offers", "PUT /addons/b17/convs/{cid}/anniversary/mute", "PUT /conv/{cid}/biz-labels", "PUT /conv/{cid}/bots/{bid}", "PUT /conv/{cid}/group/automod", "PUT /conv/{cid}/group/keywords", "PUT /conv/{cid}/group/members/{uid}", "PUT /conv/{cid}/group/roles", "PUT /conv/{cid}/nickname", "PUT /conv/{cid}/topics", "PUT /conv/{cid}/translate", "PUT /conv/{cid}/voice-room", "PUT /games/{gid}/snapshot","GET /conv/{cid}/export.pdf",
        "DELETE /me/lifereel/shares/{sid}", "DELETE /messages/{mid}", "PATCH /messages/{mid}", "POST /conv/{cid}/group/reports/{rid}/resolve", "POST /conv/{cid}/leave",
        "POST /conv/{cid}/rooms/template", "POST /me/lifereel/shares/{sid}/send", "POST /messages/{mid}/forward", "POST /messages/{mid}/open", "POST /messages/{mid}/pin",
        "POST /messages/{mid}/react", "POST /messages/{mid}/vote", "PUT /conv/{cid}/bans/{uid}"],
    "the person themselves: a sign-in or step-up code to their own address, the accounts on their own phone number, their own profile card, their own held comments (only they see them) (joined-c1, vibeloop8 tab)": [
        "POST /auth/otp/request", "POST /auth/otp/resend", "POST /me/phone/start", "POST /me/step-up/code", "POST /auth/phone/ask", "POST /auth/phone/start", "POST /auth/phone/verify", "POST /auth/phone/known", "POST /auth/phone/open",
        "POST /auth/phone/prove", "GET /me/phone/accounts", "POST /me/phone/accounts/{uid}", "DELETE /me/phone/accounts/{uid}", "GET /me/profile-card", "GET /me/profile-card.pdf"],
    "no person's name: counts only (boost reach), the groups and towns the person runs, search words that PEOPLE or more searched with names taken out (search_pause.no_names), erasure of the person's own AI rows (joined-c1, vibeloop8 tab)": [
        "GET /boosts", "GET /boosts/{bid}", "POST /boosts", "POST /boosts/many", "POST /catering/join/{kind}/pay", "GET /catering/tickets", "POST /catering/tickets", "POST /catering/bookings/{bid}/chat", "GET /boosts/many/{gid}", "POST /boosts/{bid}/stop", "GET /lead-forms/join-targets", "GET /search/trending", "PUT /me/ai", "PUT /settings"],
    "staff or a company: a store item taken back after a second person approves (the buyer is not shown to others); a company's own page with its jobs; a report goes to staff only (joined-c1, vibeloop8 tab)": [
        "POST /store/products/{pid}/revoke", "GET /companies/{oid}", "POST /addons/b12/deals/{did}/report"],
    "SafeCircle: a call for help still reaches the helpers the person chose while one of them is leaving; erased people get nothing (safe_arrival.later). Owner decided 4 Dec, relayed by vibeloop1: keep it (joined-c1, vibeloop8 tab)": [
        "POST /safe-circle"],
    "asked by the helper that loads the thing (get_..., leaving's blocked_between), or the author's own change": [
        "DELETE /addons/b10/polls/{qid}/vote", "DELETE /addons/b5/moodboards/{bid}/pins/{pid}", "GET /addons/b12/fits/{fid}", "GET /addons/b12/pets/{pid}",
        "GET /addons/b13/guides/{gid}", "GET /addons/b13/needs/{vid}", "GET /addons/b5/moodboards/{bid}", "PATCH /addons/b5/moodboards/{bid}",
        "POST /addons/b10/countdowns/{cid}/subscribe", "POST /addons/b10/polls/{qid}/vote", "POST /addons/b11/pins/{pid}/save", "POST /addons/b12/deals/{did}/upvote",
        "POST /addons/b12/pets/{pid}/follow", "POST /addons/b12/pets/{pid}/like", "POST /addons/b13/answers/{aid}/upvote", "POST /addons/b13/guides/{gid}/follow",
        "POST /addons/b13/needs/{vid}/signup", "POST /addons/b13/needs/{vid}/status", "POST /addons/b13/signups/{sid}/decide", "POST /addons/b2/duels/takes/{tid}/back",
        "POST /addons/b5/moodboards/{bid}/pins", "POST /addons/spark/{aid}/cheer",
        "PUT /addons/b12/fits/{fid}/rating", "PUT /addons/b12/pets/{pid}", "PUT /addons/b13/guides/{gid}",
    ],
    'Hush: members of one chat, or friends; the name stays there': [
        "DELETE /addons/b14/convs/{cid}/roles/{uid}", "DELETE /addons/b14/messages/{mid}/voice-note", "DELETE /addons/b14/shop/{sid}", "DELETE /addons/b16/convs/{cid}/weather",
        "DELETE /addons/b9/budget-spends/{sid}", "DELETE /addons/b9/convs/{cid}/timezones", "DELETE /addons/b9/pins/{pid}", "GET /addons/b14/convs/{cid}/polls",
        "GET /addons/b14/convs/{cid}/roles", "GET /addons/b14/convs/{cid}/shop", "GET /addons/b14/convs/{cid}/streak", "GET /addons/b14/convs/{cid}/voice-notes",
        "GET /addons/b14/night-owl", "GET /addons/b14/night-owl/digest", "GET /addons/b14/streaks", "GET /addons/b15/convs/{cid}/countdowns",
        "GET /addons/b15/convs/{cid}/gratitude", "GET /addons/b15/convs/{cid}/place-notes", "GET /addons/b15/convs/{cid}/rules", "GET /addons/b16/convs/{cid}/lost",
        "GET /addons/b16/convs/{cid}/night", "GET /addons/b16/convs/{cid}/packing", "GET /addons/b16/convs/{cid}/recipes", "GET /addons/b16/convs/{cid}/weather",
        "GET /addons/b16/convs/{cid}/workouts", "GET /addons/b16/packing/templates", "GET /addons/b16/recipes/saved", "GET /addons/b17/convs/{cid}/anniversary",
        "GET /addons/b17/convs/{cid}/pad", "GET /addons/b17/convs/{cid}/plan-polls", "GET /addons/b6/convs/{cid}/birthdays", "GET /addons/b6/convs/{cid}/checkins",
        "GET /addons/b6/convs/{cid}/dice", "GET /addons/b6/convs/{cid}/gifts", "GET /addons/b6/convs/{cid}/plans", "GET /addons/b6/convs/{cid}/rides",
        "GET /addons/b7/convs/{cid}/chores", "GET /addons/b7/convs/{cid}/lends", "GET /addons/b7/convs/{cid}/santa", "GET /addons/b7/convs/{cid}/trips",
        "GET /addons/b7/convs/{cid}/watch", "GET /addons/b8/away/{uid}", "GET /addons/b8/convs/{cid}/jar", "GET /addons/b8/convs/{cid}/jar/candidates",
        "GET /addons/b8/convs/{cid}/notes", "GET /addons/b8/emergency", "GET /addons/b8/emergency/{uid}", "GET /addons/b8/kindness", "GET /addons/b8/kindness/{uid}",
        "GET /addons/b9/confession-boxes/{bid}", "GET /addons/b9/convs/{cid}/budgets", "GET /addons/b9/convs/{cid}/confession-boxes", "GET /addons/b9/convs/{cid}/pins",
        "GET /addons/b9/convs/{cid}/shelf", "GET /addons/b9/convs/{cid}/sprints", "GET /addons/b9/convs/{cid}/timezones", "GET /addons/capsules", "GET /addons/capsules/{cid}",
        "GET /addons/convs/{cid}/pacts", "GET /addons/convs/{cid}/tabs", "GET /addons/safe-arrival", "PATCH /addons/b14/shop/{sid}",
        "PATCH /addons/b16/packing/{pid}", "PATCH /addons/b7/trips/{tid}", "POST /travel/trips/{tid}/plan", "PATCH /addons/b8/notes/{nid_}", "PATCH /addons/pacts/{pid}", "POST /addons/b14/convs/{cid}/polls",
        "POST /addons/b14/convs/{cid}/shop", "POST /addons/b14/convs/{cid}/shop/clear", "POST /addons/b14/polls/{pid}/close", "POST /addons/b14/polls/{pid}/vote",
        "POST /addons/b15/cards", "POST /addons/b15/convs/{cid}/cards", "POST /addons/b15/convs/{cid}/countdowns", "POST /addons/b15/convs/{cid}/gratitude",
        "POST /addons/b15/convs/{cid}/place-notes", "POST /addons/b15/convs/{cid}/rules/ack", "POST /addons/b15/convs/{cid}/rules/keepers", "POST /addons/b15/countdowns/{cd_id}/react",
        "POST /addons/b15/wake/{wid}/awake", "POST /addons/b15/wake/{wid}/cancel", "POST /addons/b16/convs/{cid}/lost", "POST /addons/b16/convs/{cid}/night",
        "POST /addons/b16/convs/{cid}/workouts", "POST /addons/b16/convs/{cid}/workouts/nudge", "POST /addons/b16/lost/{lid}/resolve", "POST /addons/b16/lost/{lid}/seen",
        "POST /addons/b16/packing/templates", "POST /addons/b16/packing/templates/{tid}/use", "POST /addons/b16/recipes/{rid}/save", "POST /addons/b17/convs/{cid}/plan-polls",
        "POST /addons/b17/plan-polls/{pid}/close", "POST /addons/b6/convs/{cid}/checkins", "POST /addons/b6/convs/{cid}/dice", "POST /addons/b6/convs/{cid}/gifts",
        "POST /addons/b6/convs/{cid}/plans", "POST /addons/b6/convs/{cid}/rides", "POST /addons/b6/dice/{did}/settle", "POST /addons/b6/dice/{did}/vote",
        "POST /addons/b6/gifts/{gid}/pledge", "POST /addons/b6/gifts/{gid}/purchased", "POST /addons/b6/plans/{pid}/rsvp", "POST /addons/b6/rides/{rid}",
        "POST /addons/b7/chores/{xid}/done", "POST /addons/b7/convs/{cid}/chores", "POST /addons/b7/convs/{cid}/lends", "POST /addons/b7/convs/{cid}/santa",
        "POST /addons/b7/convs/{cid}/trips", "POST /addons/b7/convs/{cid}/watch", "POST /addons/b7/habits", "POST /addons/b7/lends/{lid}/remind",
        "POST /addons/b7/lends/{lid}/returned", "POST /addons/b7/santa/{sid}", "POST /addons/b7/watch/{wid}/rate", "POST /addons/b7/watch/{wid}/vote",
        "POST /addons/b8/convs/{cid}/jar", "POST /addons/b8/convs/{cid}/notes", "POST /addons/b8/kindness", "POST /addons/b8/reminders", "POST /addons/b8/reminders/{rid}",
        "POST /addons/b9/budgets/{bid}/spends", "POST /addons/b9/confession-boxes/{bid}/close", "POST /addons/b9/convs/{cid}/budgets", "POST /addons/b9/convs/{cid}/confession-boxes",
        "POST /addons/b9/convs/{cid}/pins", "POST /addons/b9/convs/{cid}/shelf", "POST /addons/b9/convs/{cid}/sprints", "POST /addons/b9/pins/{pid}/vote",
        "POST /addons/b9/shelf/{sid}/read", "POST /addons/b9/sprints/{sid}", "POST /addons/capsules", "POST /addons/convs/{cid}/pacts", "POST /addons/convs/{cid}/tabs",
        "POST /addons/safe-arrival", "POST /addons/safe-arrival/{sid}", "POST /addons/tabs/{tid}/settle", "PUT /addons/b14/convs/{cid}/roles/{uid}",
        "PUT /addons/b14/messages/{mid}/voice-note", "PUT /addons/b14/night-owl", "PUT /addons/b15/convs/{cid}/rules", "PUT /addons/b16/convs/{cid}/weather",
        "PUT /addons/b16/packing/templates/{tid}", "PUT /addons/b17/convs/{cid}/pad", "PUT /addons/b17/plan-polls/{pid}/ticks", "PUT /addons/b17/silent/helpers",
        "PUT /addons/b6/convs/{cid}/birthdays", "PUT /addons/b8/emergency", "PUT /addons/b9/convs/{cid}/timezones",
    ],
    'Hush: chats, groups, rooms, calls and Orbit among people who are in them together; the name stays there': [
        "DELETE /conv/{cid}/members/{uid}", "GET /calls", "GET /calls/group/active", "GET /calls/group/open", "GET /conv", "GET /conv/{cid}/group", "GET /conv/{cid}/requests", "GET /conv/{cid}/rooms",
        "POST /conv/{cid}/photo-chain", "POST /conv/{cid}/group-story", "GET /conv/{cid}/photo-chain/{mid}", "PATCH /conv/{cid}", "PATCH /conv/{cid}/group", "POST /conv/{cid}/group/reports", "POST /groups/{cid}/join", "PUT /conv/{cid}/visibility", "GET /conv/{cid}/bans", "POST /conv", "POST /conv/{cid}/close", "POST /conv/{cid}/members", "POST /conv/{cid}/messages", "POST /conv/{cid}/messages/batch", "POST /conv/{cid}/owner", "POST /conv/{cid}/owner/answer", "POST /vibe-circle/chat", "POST /rooms/one-tap", "POST /me/hush-business/circles", "POST /conv/{cid}/guests",
        "POST /conv/{cid}/reopen", "POST /conv/{cid}/rooms", "POST /conv/{cid}/rooms/{rid}/join", "POST /status", "PUT /conv/{cid}/community", "PUT /conv/{cid}/wrapup",
    ],
    'Calls among people already in the chat: ringing a group, adding someone to a live call, telling the other side a call is free, the RAJI call summary for those in the call; names stay inside the chat': [
        "POST /calls/group/{cid}/ring", "POST /calls/{cid}/add", "POST /calls/{cid}/tell-free", "POST /rji/call/{cid}/summary",
    ],
    "shown() asks gone_for about each post's author, also for kept lists (test_public_discover: leaving, erased, suspended)": [
        "GET /_site/c/{name}", "GET /_site/trending", "GET /_site/watch", "GET /_site/flicks", "GET /_site/calm", "GET /_site/festival/{name}", "GET /_site/l/{cid}",
    ],
    '_visible_user asks leaving before the page': [
        "GET /_site/@{handle}", "GET /_site/p/{pid}",
    ],
    'oneself': [
        "GET /addons/b11/bucket", "GET /addons/b3/wishes", "GET /addons/b4/books",
    ],
    'asked two calls away (can_see_note, get_game)': [
        "GET /addons/b11/truths/{gid}", "GET /addons/b12/notes/{nid_}", "POST /addons/b11/truths/{gid}/guess", "POST /addons/b12/notes/{nid_}/save",
        "POST /addons/b12/notes/{nid_}/upvote",
    ],
    "one's own letters and bookings with one other person": [
        "GET /addons/b3/ask", "GET /addons/b3/swaps", "GET /addons/b5/thanks", "POST /addons/b5/office/{sid}/release", "POST /addons/b5/thanks", "POST /addons/b5/thanks/{tid}/decide",
    ],
    'the pair of a mentorship': [
        "GET /addons/b4/mentorships/{mid}/notes", "POST /addons/b4/mentorships/{mid}/notes",
    ],
    "not a person: a brand's, form's, file's or event's name; a lead form of somebody gone is closed by no_sale": [
        "GET /brands/{bid}", "GET /brands/{bid}/drops", "GET /f/{code}", "GET /_site/form/{code}", "GET /glow/brand-drops", "GET /measure/px.gif", "POST /ads/app-events", "POST /f/{code}",
        "POST /measure/conversions", "POST /transfers",
    ],
    "not a person: a place, plan, gift, tier, campaign, form, file, brand or Hood has that name; or one's own business": [
        "PUT /me/hush-business",
        "GET /sphere",   # R167.2: Hood and place names and counts; no person
        "GET /business/brands", "GET /business/campaigns", "GET /business/campaigns/archived", "GET /business/campaigns/{cid}/report", "GET /business/campaigns/{cid}/report.csv", "GET /business/campaigns/{cid}/report.pdf", "GET /business/campaigns/{cid}/outside-draft",      # the business's own campaign: totals, and its own words (page 99, 26 Dec)
        "GET /business/experiments",
        "GET /earn/gifts", "GET /geo/pin/{pin}", "GET /geo/states", "GET /geo/states/{code}/districts", "GET /health/ready", "GET /lead-forms", "GET /me/earn/tiers", "GET /me/gifts",
        "GET /me/memberships", "GET /me/storage/duplicates", "GET /me/storage/large", "GET /me/subscription", "GET /metrics", "GET /money/plans", "GET /promos/slot",
        "GET /qr/scan/{tok}", "POST /business/billing/recharge", "POST /business/brands", "POST /business/brands/{bid}/archive", "POST /business/campaigns",
        "POST /business/campaigns/from-package", "POST /business/campaigns/{cid}/archive", "POST /business/campaigns/{cid}/unarchive",   # R90: one's own campaigns (from-package = create_campaign, the same door as POST /business/campaigns)
        "POST /compare/products/{pid}/out",   # R143: a partner shop's link
        "GET /trust/seals/catalogue", "POST /me/trust/checks",   # R123: seal types and prices; one's own check on one's own documents (nobody else named)
        "POST /business/audiences",   # R114 campaign_wizard: one's own saved audience (targeting only, nobody named)
        "POST /business/campaigns/{cid}/{action}", "POST /business/experiments", "POST /business/experiments/{xid}/end", "POST /business/wallet/topup", "POST /lead-forms",
        "POST /lead-forms/{fid}/close", "POST /me/earn/tiers", "POST /me/subscription/cancel", "POST /me/subscription/change", "POST /me/subscription/renew",
        "POST /me/subscription/resume", "POST /me/subscription/trial", "POST /qr/scan/{tok}", "POST /uploads/{sid}/complete", "PUT /business/brands/{bid}",
        "PUT /business/campaigns/{cid}", "PUT /lead-forms/{fid}", "PUT /me/earn/tiers/{tid}",
    ],
    "free ads (ads_free, ads_links, ads_help, ads_dates; vibeloop4, 26 Dec): one's own business, its own campaign, its own published pages and one's own help ticket; nobody else is named": [
        "GET /business/ads/my-pages", "POST /business/campaigns/{cid}/ask", "POST /business/campaigns/{cid}/renew"],
    "find_by_handle only compares the post's collaborator with the writer (no own review of one's own product); the answer is the writer's own review": [
        "POST /posts/{pid}/worthit/reviews",   # R114 WorthIt port; the post itself passes visible() first
    ],
    'applications() leaves out whoever is away (Away)': [
        "GET /jobs/{jid}/applications",
    ],
    "_emerging asks gone_for about everyone who could be picked": ["GET /fame"],
    "the chat with oneself (selfChat): conv_json of a chat whose only member is the person asking": ["POST /conv/self"],
    "held comments under one's own Drops: _waiting leaves out writers who are blocked, leaving or deactivated (away_sql)": ["GET /me/comments/held"],
    "why_not_join asks gone_for about the Loop's owner": ["GET /me/loop-offers"],
    "status_visible asks gone_for about a stranger; friends keep the Mood, as the chat does": ["GET /status/{sid}/mood", "POST /status/{sid}/view"],
    '_check asks gone_for': [
        "GET /calls/links/{token}/preview",
    ],
    '_may_watch asks gone_for': [
        "GET /live", "GET /live/scheduled/{lid}", "POST /live", "POST /live/{lid}/join",
    ],
    "the host's own live, and who helps or was removed in it": [
        "GET /live/{lid}/shield", "POST /live/{lid}/end", "POST /live/{lid}/mods", "POST /live/{lid}/remove", "POST /live/{lid}/unremove", "PUT /live/{lid}/calm", "PUT /live/{lid}/filter",
    ],
    "the person themselves: signing in, one's own profile, standing and settings": [
        "GET /me", "GET /me/pro-profile", "GET /me/profile", "GET /me/shield", "GET /me/standing", "PATCH /me/profile", "POST /appeals", "POST /auth/google", "POST /auth/passkey/finish", "POST /me/passkeys", "POST /auth/login",
        "POST /auth/mfa/verify", "POST /auth/otp/verify", "POST /auth/register", "POST /auth/register/verify", "POST /auth/signup", "POST /collections",
        "POST /me/delete", "POST /me/guardian-consent", "POST /me/handle", "POST /me/pro-profile/verify", "POST /me/shield/dismiss", "PUT /me/personas", "PUT /me/pro-profile",
        "PUT /me/r78/details",   # R78: one's own winner details (encrypted; erased with the account: r78prof)
    ],
    'the person themselves, signing in': [
        "GET /me/accounts-for-email",
    ],
    "one's own lists and one's own copy of one's data": [
        "GET /me/blocked", "GET /me/export", "GET /me/wallet", "GET /me/hush-archive", "GET /me/hush-export",
    ],
    "one's own record: who asked, whom one muted, who paid": [
        "GET /me/content-prefs", "GET /me/earn/members", "GET /me/removal-requests",
    ],
    "friends and one's own lists: friends keep each other, as the chat does": [
        "GET /me/lifereel", "GET /me/lifereel.pdf", "GET /me/mood-mutes", "GET /status/{sid}/viewers", "PATCH /friends/{uid}", "POST /me/lifereel/share", "POST /status/{sid}/react",
        "POST /status/{sid}/reply",
    ],
    "one's own workspace": [
        "GET /ent/people", "GET /ent/activity", "POST /ent/rji/ask",      # the company panel: the same member list as GET /org, the company's own log; RAJI answers with counts
        "GET /org", "POST /org/verify", "POST /org/verify/withdraw", "PUT /org/departments", "PUT /org/legal", "PUT /org/members/{uid}",
    ],
    "loop_sessions.hidden_from (gone_for per host) before a session is shown (VibeSync)": [
        "DELETE /loop-sessions/{sid}/items/{iid}", "GET /loop-sessions/{sid}", "POST /loop-sessions", "POST /loop-sessions/{sid}/answer", "POST /loop-sessions/{sid}/ask",
        "POST /loop-sessions/{sid}/cancel", "POST /loop-sessions/{sid}/feedback", "POST /loop-sessions/{sid}/finish", "POST /loop-sessions/{sid}/items/{iid}",
        "POST /loop-sessions/{sid}/people/{uid}/attended", "POST /loop-sessions/{sid}/swap",
    ],
    "the creators come from _creators (away_sql and blocked_sql chose them); the other names are oneself and groups (bootstrap split, bg vibeloop4)": [
        "GET /bootstrap",
    ],
    'people() and the other parts ask away_ids': [
        "GET /search/suggest", "GET /search/v2",
    ],
    "one's own ticket: the record of what was reported": [
        "GET /speakup/mine", "GET /support/tickets/{tid}", "POST /speakup/{tid}/rate", "POST /support/tickets", "POST /support/tickets/{tid}/escalate",
        "POST /support/tickets/{tid}/reopen", "POST /support/tickets/{tid}/reply",
    ],
    'the two sides of an agreed split': [
        "GET /store/products/{pid}/split",
    ],
    "not a person: a Hood's name, or its members in a chat": [
        "GET /towns", "GET /towns/find", "GET /towns/regional", "GET /towns/{tid}/welcome", "GET /me/saved-hoods", "GET /towns/{tid}", "GET /towns/{tid}/channels/{cid}/messages", "PATCH /towns/{tid}/settings", "POST /towns", "POST /towns/{tid}/board",
        "POST /towns/{tid}/channels", "POST /towns/{tid}/channels/{cid}/messages", "POST /towns/{tid}/invited", "POST /towns/{tid}/join",
    ],
    'moderators of a Hood': [
        "GET /towns/{tid}/bans", "GET /towns/{tid}/requests",
    ],
    "one's own thing, just made or changed": [
        "PATCH /addons/b4/books/{bid}", "POST /addons/b10/polls", "POST /addons/b11/pins", "POST /addons/b11/throwback/{prid}/entry",
        "POST /addons/b11/truths", "POST /addons/b11/truths/{gid}/reveal", "POST /addons/b12/deals", "POST /addons/b12/doodles", "POST /addons/b12/fits", "POST /addons/b12/notes",
        "POST /addons/b12/pets", "POST /addons/b13/guides", "POST /addons/b13/needs", "POST /addons/b2/challenges/{cid}/entry", "POST /addons/b3/goals",
        "POST /addons/b3/goals/{gid}/tick", "POST /addons/b3/pulse", "POST /addons/b3/skills", "POST /addons/b4/books", "POST /addons/b4/gems",
        "POST /addons/b4/photo-prompt/entries", "POST /addons/b4/recipes", "POST /addons/b5/missions", "POST /addons/b5/missions/{mid}/close", "POST /addons/b5/moodboards",
        "POST /addons/b5/office", "POST /addons/b5/office/{sid}/cancel", "POST /addons/b5/polls", "POST /addons/spark", "POST /comments/{cid}/pin", "PUT /addons/b13/lang/profile",
    ],
    "not a person: a company's brands and branches, and the brand of a web campaign": [
        "GET /ent/brands", "GET /ent/branches", "GET /ent/branches.csv", "GET /ent/dashboard", "POST /ent/branches", "POST /ent/branches/check", "POST /ent/branches/import", "PUT /ent/branches/{bid}",
        "GET /public/promos/web",
    ],
    'a public place has a name too': [
        "GET /travel/gems", "POST /travel/plan-from-post", "GET /places/search", "POST /travel/spot", "GET /travel/guide/area", "GET /travel/go", "GET /travel/trips/places", "GET /travel/map/places", "GET /travel/map/offline",
    ],
    "one's own order: may_begin refuses whoever is leaving": [
        "POST /meetings/{mid}/pay", "POST /creators/{cid}/coaching/{sid}/book", "POST /loops/{lid}/support", "POST /money/subscribe", "POST /myday/subscribe", "POST /store/orders",
        "POST /f/{code}/fee",      # vl4 lead-form applicant fee: create_order, so may_begin
        "POST /live/{lid}/ticket/buy",      # L1659 a live ticket: create_order, so may_begin
    ],
    'asked by why_not_join, two calls away (behaviour case)': [
        "POST /loop-invites/join", "POST /loop-invites/look",
    ],
    'why_not_join asks gone_for; what is written is the joiner': [
        "GET /loops/{lid}/supporter-invite", "POST /loops/{lid}/accept-supporter-invite", "POST /loops/{lid}/gift/{answer}", "POST /loops/{lid}/join-requests/{uid}",
    ],
    '_original asks gone_for': [
        "POST /posts/{pid}/duet",
    ],
    "the reporter's own record": [
        "POST /reports", "POST /compare/reviews/{rid}/report",   # R143
    ],
    'live_spark asks the Blink rule': [
        "POST /sparks/{sid}/reply",
    ],
    "paid Hood: only the Hood owner's own tier name and price, never a person; the Hood itself is already shown": [
        "GET /towns/{tid}/paid",
        "PUT /towns/{tid}/paid",
    ],
    "reviews: summary() leaves out whoever is away; POST answers one's own": [
        "POST /store/products/{pid}/reviews", "POST /vouches", "POST /compare/products/{pid}/reviews",   # R143: one's own review
    ],
    "the person's own name, just written": [
        "PUT /creators/{cid}/credits/me",
    ],
    "OPEN (owner review): routes of develop's features merged with the Mac line on 2 Dec 2026 (hiring, marketplace briefs, company enquiries, campaign archive/packages, services, competitions, R78). Not yet checked against the leaving rule; listed so it is visible, not approved": [
        "GET /briefs/mine",
        "GET /briefs/{bid}",
        "GET /hiring/employer/dashboard",
        "GET /hiring/employer/jobs",
        "GET /hiring/jobs", "GET /bridge",
        "GET /hiring/jobs/local",
        "GET /hiring/jobs/{jid}",
        "GET /hiring/me/applications",
        "GET /me/applications",
        "GET /users/{handle}/services",
        "POST /applications/{aid}/deliver",
        "POST /applications/{aid}/pay",
        "POST /applications/{aid}/withdraw",
        "POST /applications/{aid}/{action}",
        "POST /briefs/{bid}/apply",
        "POST /hiring/applications/{aid}/status",
        "POST /hiring/applications/{aid}/withdraw",
        "POST /hiring/jobs",
        "POST /hiring/jobs/{jid}/close",
        "POST /hiring/jobs/{jid}/pause",
        "POST /hiring/jobs/{jid}/resume",
        "POST /org/enquiries/{eid}",
        "POST /pricing/quotes/{qid}/pay-credits",
        "PUT /hiring/jobs/{jid}",
    ],
    "R192 RAJI (vibeloop10), each the caller's own or admin/platform-scoped, names no person who is leaving: the admin desk ad overview is banded counts; an ad draft and a budget change are on the admin's own campaign through review; an inbox reply sends to the caller's own chat members (publish_msg); subscribe makes the caller's own order (create_order); a support ticket is raised for the caller themselves. All behind OFF switches": [
        "GET /rji/ads/overview", "POST /rji/ads/draft", "POST /rji/ads/{cid}/budget", "POST /rji/inbox/{iid}/send", "POST /rji/subscribe", "POST /rji/support/ticket",
        "POST /rji/agent", "POST /rji/agent/voice",
        "POST /rji/ask",      # the one Ask RAJI door: the same desk as /rji/agent, and for a company member the counts of /ent/rji/ask
        "POST /raji/ask",      # names map places and the person's own saved trip budget, never a person
        "POST /rji/outreach/approve"],      # RAJI Outreach: an approved offer is an ordinary first message through open_dm + send_into, which refuse a person who is leaving (can_message)
       #      # the super agent: the caller's own account answer and the caller's own support ticket (same code as /rji/support/account and /rji/support/ticket)
    "next13 (14 Dec), read by vibeloop8. The shared business inbox shows a customer to the team only while leaving.blocked_between says no (a person who is leaving, suspended or erased is gone for it at once); the two people in the chat still see each other, as in any chat. Magic Edit names the @ID of a public post's owner only after the same question. My Day and a place review are the person's own": [
        "GET /conv/{cid}/team-inbox", "POST /conv/{cid}/team-inbox", "POST /conv/{cid}/team-inbox/answer", "DELETE /conv/{cid}/team-inbox",
        "GET /biz-inbox", "GET /biz-inbox/{cid}", "GET /biz-inbox/{cid}/log", "POST /biz-inbox/{cid}/reply", "POST /biz-inbox/{cid}/assign",
        "POST /media/magic-edit/clean", "POST /travel/places/{pid}/reviews",
        "POST /travel/map/suggest"],      # a note about a public place to the staff desk: names a place, never a person
    "next16 (14 Dec), read by vibeloop8. Map picks and one's own notes name places. Staff sign-in with Google answers the staff member with their own account. The easy ad, hold and run again answer the business with its own campaign; the estimate answers with a rough count only. A booking and a question to a shop answer with the chat only, and refuse a shop that is leaving (gone_for in _chat); the business bar in a chat shows nothing for one": [
        "GET /stamp-cards/{shop}", "POST /me/stamp-card/stamp", "POST /me/stamp-card/used",      # Tue 12:00 cut: _open_shop asks gone_for and blocked_between; a shop finds a customer only through _customer (joined, and blocked_between says no)
        "GET /travel/local", "GET /travel/trips/{tid}/sheet.pdf",      # states and districts; the trip's own stops and costs: the sheet prints no person
        "POST /auth/company/finish",      # company sign-in: the person's own account comes back to them
        "POST /companies/{oid}/reviews",      # next17: one's own review of a business comes back to its writer
        "GET /org/cases", "POST /org/cases/{cid}/answer",      # business_cases.py: the writer gets their own back; the business reads a name only when the writer chose so, and _names leaves out who is suspended or leaving
        "GET /travel/map/picks", "POST /towns/{tid}/invite", "POST /towns/{tid}/invite-friends", "GET /travel/browse", "GET /travel/emergency", "GET /travel/map/suggest", "POST /auth/staff/google", "POST /business/ads/easy", "POST /business/campaigns/{cid}/hold", "POST /business/campaigns/{cid}/run-again",
        "POST /business/campaigns/estimate", "POST /businesses/{biz}/booking", "POST /businesses/{biz}/enquiry"],
    "Tue 20:00 cut (15 Dec), read by vibeloop8. Place search, street names and places for you answer with public places from the map file only, never a person or where one is. The ad look options and an ad's own words and pictures answer the business with its own campaign": [
        "GET /travel/ask", "GET /travel/at", "GET /travel/foryou", "POST /travel/foryou/looked", "GET /travel/search", "GET /travel/words", "GET /travel/written",
        "GET /business/ads/options", "POST /business/campaigns/{cid}/creatives", "POST /business/creatives/{crid}/copy", "PUT /business/creatives/{crid}"],
    "Wed 12:00 cut (15 Dec), read by vibeloop8. Pet care answers the pet's owner with their own pet and the feelings they kept (_own: owner only)": [
        "GET /pets/care/{pid}"],
    "the shop's reviews (shop_reviews.py, vibeloop8): every list is filtered by _open(), which asks away_sql, suspended and deletedAt of the writer before a name is read; a store's own list too": [
        "GET /shop/products/{pid}/reviews", "GET /shop/stores/{sid}/reviews", "GET /shop/stores/{sid}/ratings", "GET /shop/ratings/{about}/{ref}", "POST /shop/ratings"],
    "Shop (16 Dec), read by vibeloop3. What a buyer sees of stores and products: every list and page asks shop_view.visible or shop_base.seller_gone first, which leave out a store whose owner is blocked either way, suspended or leaving; a line in the cart keeps only the product's name and says it isn't sold any more": [
        "GET /shop/cart", "DELETE /shop/cart/group", "GET /shop/quick", "GET /shop/home", "GET /shop/kinds", "GET /shop/my-shops", "GET /shop/near", "GET /shop/offers", "GET /shop/points", "GET /shop/stores/{sid}", "POST /shop/checkout", "POST /shop/orders", "PUT /shop/cart", "POST /rji/reel-list/add", "PUT /shop/cart/lines", "POST /shop/addresses"],
    "Shop, read by vibeloop3. A store and its own people (shop_base.store_of, the same 404 for everybody else): their own store, products and sizes; a buyer's name in an order goes through gone_for (routes_shop_store.part_json). A buyer may still cancel an order that was begun": [
        "GET /shop/mine", "GET /shop/stores/{sid}/products", "PATCH /shop/stores/{sid}", "PATCH /shop/stores/{sid}/products/{pid}", "POST /shop/stores", "POST /shop/stores/{sid}/close", "POST /shop/stores/{sid}/open", "POST /shop/stores/{sid}/orders/{pid}/{step}", "POST /shop/stores/{sid}/pause", "POST /shop/stores/{sid}/products", "POST /shop/stores/{sid}/products/many", "POST /shop/stores/{sid}/send", "PUT /shop/stores/{sid}/products/{pid}/variants", "POST /shop/orders/{oid}/parts/{pid}/cancel"],
    "Shop for a business's own program, read by vibeloop3: a key reaches only the stores of its business, never one whose owner is leaving (shop_keys._store), and an order shows no name, address or phone": [
        "GET /business-api/shop/stores", "GET /business-api/shop/stores/{sid}/orders", "GET /business-api/shop/stores/{sid}/products", "POST /business-api/shop/stores/{sid}/orders/{pid}/{step}", "POST /business-api/shop/stores/{sid}/products"],
    "Photos of a chat order, read by vibeloop3: only its buyer and its shop, and a write asks gone_for and blocks first (shop_proof._open)": [
        "POST /biz-orders/{oid}/proof", "POST /biz-orders/{oid}/proof/answer"],
    "Around our own apps (own_people.py, vibeloop8): _near asks gone_for and blocks before a family member is named, and a list in a chat names a person only after the same question, else it says Somebody": [
        "GET /family", "PUT /family/asks", "POST /family/{uid}/answer", "PUT /family/share", "PUT /family/{uid}/rel", "GET /own-family", "PUT /own-family/asks", "GET /own-together/{cid}", "POST /own-together/{cid}/cart", "POST /own-together/{cid}", "PATCH /own-together/{cid}", "PUT /own-together/{cid}/mine", "DELETE /own-together/{cid}/mine"],
    "Banners, other brands and our own apps, read by vibeloop3 (16 Dec): the answers name stores, brands and apps, never a person; a store's banner is left out when its owner is leaving (shop_base.seller_gone), and a store's own list, places and report open only for its own people (shop_base.store_of)": [
        "GET /apps/family", "GET /inapp/messages", "GET /shop/brands", "GET /shop/brands/{bid}", "GET /shop/stores/{sid}/banners/report"],
    "Shop, read by vibeloop9 (16 Dec). A customer reaches a store only through store_for or near, which ask seller_gone and the owner's suspension first; what comes back is the store, its services and times, never a person": [
        "GET /shop/booking/stores", "GET /shop/print/stores", "GET /shop/live", "GET /shop/stores/{sid}/booking", "GET /shop/stores/{sid}/print"],
    "Shop, read by vibeloop9. One's own booking, print job, parcel, bill or place in the help: the store is named by its own name as it stands in the person's own record; the store's side names the customer only after gone_for (shop_book.view, shop_print.view), and a bill keeps the names that the law wants on it": [
        "POST /shop/stores/{sid}/prints", "GET /shop/sends/{pid}", "POST /shop/sends/{pid}/choice", "POST /shop/sends/{pid}/got", "POST /shop/sends/{pid}/sent",
        "GET /shop/orders/{oid}/bill", "GET /shop/stores/{sid}/orders/{pid}/bill", "GET /shop/help", "POST /shop/help/ask", "POST /shop/help/voice"],
    "Shop, read by vibeloop9. A store and its own people (shop_base.store_of, the same 404 for everybody else): names of places, plans, packages, offers, dishes and report columns, words the store typed in its own cash book, and its own staff in the list of who is rung": [
        "GET /shop/plans", "POST /shop/plans/{pid}/take", "POST /shop/wallet/add", "GET /shop/stores/{sid}/alerts", "PUT /shop/stores/{sid}/alerts", "GET /shop/stores/{sid}/banners", "POST /shop/stores/{sid}/banners", "GET /shop/stores/{sid}/banners/places", "POST /shop/stores/{sid}/banners/{bid}/cancel", "POST /shop/stores/{sid}/banners/{bid}/stop", "PUT /shop/stores/{sid}/banners/{bid}/creative", "PUT /shop/stores/{sid}/booking",
        "GET /shop/stores/{sid}/cash", "POST /shop/stores/{sid}/cash", "GET /shop/stores/{sid}/kitchen", "POST /shop/stores/{sid}/kitchen", "PUT /shop/stores/{sid}/kitchen/busy", "PUT /shop/stores/{sid}/kitchen/finished", "POST /shop/stores/{sid}/kitchen/first", "PUT /shop/stores/{sid}/kitchen/limits", "GET /shop/stores/{sid}/level", "GET /shop/stores/{sid}/offers", "POST /shop/stores/{sid}/offers", "POST /shop/stores/{sid}/offers/{oid}/stop", "GET /shop/stores/{sid}/reports/{name}", "POST /shop/stores/{sid}/papers/read", "PUT /shop/stores/{sid}/print"],
    "Shop, read by vibeloop9. Who brings the order now: the first name and the vehicle, only for the buyer and the store of that job and only while it is on the way (shop_drivers._of, moving)": ["GET /shop-jobs/of/{ref}"],
    "Shop banners, read by vibeloop9: a brand's name and logo; a store's banner is left out when its owner is gone (shop_banners._open_stores asks seller_gone)": ["GET /shop/banners"],
    "Read by vibeloop9. One's own name and settings (reads.known); numbers of one's own links, the product's title and no buyer (creator_affiliate._counts)": ["GET /me/known", "GET /affiliate/links"],
    "Our own apps and the lunch week, read by vibeloop1: routes_app_family._for asks only if the person's own account is a buyer, store or driver (make_send.people_ids with one id, their own); the answer names apps": [
        "GET /me/lunch-week", "PUT /me/lunch-week", "POST /me/lunch-week/today", "GET /own-apps", "PUT /own-apps/{aid}", "POST /own-apps/ask", "POST /own-apps/ask/voice"],
    "Paying for a banner of one's own store, read by vibeloop1 (shop_banners._mine): the pay page of the payer's own order": ["POST /shop/stores/{sid}/banners/{bid}/pay"],
    "A guest's answer to a 3D invitation, read by vibeloop1 (story3d.reply): the guest gets back their own typed name's thank-you; story3d._card gives nothing when the sender is gone": ["POST /_site/invitation/{token}/reply"],
    "A paper of one's own store, read by vibeloop1 (shop_needs.read, behind shop_base.store_of): the paper's kind, its state and what RAJI could read; no person": ["PUT /shop/stores/{sid}/papers/{paper}/read"],
    "Lift, read by vibeloop9 (16 Dec; tests/test_lift_leaving.py). Search, the answers of drivers and the requests a driver sees ask lift._hidden first (leaving, stopped or blocked is left out). An order shows its two sides to each other while it runs, because both must know who comes; when it is over lift._left takes name, picture, plate and account away from somebody who is gone. The tips page asks _hidden": [
        "GET /lift", "PUT /lift/me", "POST /lift/search", "GET /lift/work", "POST /lift/orders", "GET /lift/orders", "GET /lift/orders/{oid}", "POST /lift/orders/{oid}/cancel", "POST /lift/orders/{oid}/not-there", "POST /lift/orders/{oid}/time", "POST /lift/orders/{oid}/time/answer", "POST /lift/orders/{oid}/pick", "POST /lift/orders/{oid}/step", "POST /lift/trips/{tid}/{what}", "POST /lift/orders/{oid}/package", "POST /lift/orders/{oid}/stops", "POST /lift/orders/{oid}/for", "GET /lift-tips/{about}/{bid}", "POST /lift-tips/{about}/{bid}"],
    "Lift, read by vibeloop9. A driver's own vehicles with the vehicle's name, and the pay page of one's own fee: no other person": [
        "GET /lift/vehicles", "POST /lift/vehicles", "PUT /lift/vehicles/{vid}", "POST /lift/vehicles/{vid}/send", "POST /lift/fees/{fid}/pay", "POST /lift/vehicles/{vid}/fee"],
    "Help in danger, read by vibeloop9 (tests/test_lift_leaving.py). Trusted people, who asks me, who is coming and drivers nearby go through help_now._seen (gone_for). Only the one who asks for help is always shown to the people who were told, while it runs: in danger is in danger. After it, gone_for": [
        "GET /me/help-now", "PUT /me/help-now", "POST /me/help-now/start", "DELETE /me/help-now/trusted/{uid}", "POST /help-now/asks/{uid}", "GET /help-now/{hid}", "POST /help-now/{hid}/come"],
    "Read by vibeloop9. The person's own messages in their own chat: \"I have arrived\" (live_location._there, through send_into) and a bill put on a Hush Tab of that chat; a parcel's names are the ones its sender typed": [
        "DELETE /own-together/{cid}",      # its starter ends it: the answer is only "no order"
        "PUT /live-location/{sid}", "POST /me/all-bills/{source}/{bid}/share", "POST /shop/parcels"],
    "Long posts, read by vibeloop9: every post passes the feed's own _base and _visible before its writer is named": ["GET /reads"],
    "RAJI in Lift and an order read aloud, read by vibeloop10 (16 Dec). Both take their people only from lift.search and lift.work, which ask lift._hidden first (leaving, stopped or blocked is left out). /ask and /voice name a driver's first name from that search, places of our map, and the caller's own orders without the other side's name; /sorted gives order ids; /words gives places, distance and money and never a name": [
        "POST /raji/screen/ask", "POST /rji/voice/turn",      # 17 Dec: the return rule of a thing the asking person bought themselves: the product and the store's name, never a person (raji_trust._bought)
        "POST /lift/raji/ask", "POST /lift/raji/voice", "GET /lift/raji/sorted", "GET /me/rings/{rid}/words"],
    "Event plans and many pictures at once, read by vibeloop7 (16 Dec). Only members of the plan's chat; own_plans._name asks gone_for before anybody is named. Many pictures (shop_base.store_of, the store's own people) answers with its own products and no person": [
        "GET /own-plans/{pid}", "PUT /own-plans/{pid}", "PUT /own-plans/{pid}/me", "POST /own-plans/{pid}/food", "DELETE /own-plans/{pid}/food/{fid}", "POST /shop/stores/{sid}/many-pictures"],
    "The list of businesses, read by vibeloop4: names of shops and places, not people; a store (_stores) and the checked business behind a place (claimed) are left out when the owner is leaving, stopped or blocked either way; the others are one's own questions and lists": [
        "GET /business-list", "POST /business-list/{pid}/mine", "POST /business-list/{pid}/remove", "PUT /business-lists/{lid}"],
    "More on an answer to one's own lead form, read by vibeloop4: form names, tags, tasks and steps, only for the form's owner (_own, _resp); who answered is not in it": [
        "GET /lead-forms/{fid}/more", "POST /lead-forms/{fid}/responses/{rid}/undo"],
    "Message plans of one's own business (biz_plan.py, vibeloop3): the names are the plan's, its list's and one's own business; who gets it is only a number, worked out after gone_for": ["GET /me/message-plans", "PUT /me/message-plans/{pid}", "POST /me/message-plans/{pid}/{what}"],
    "What one earns oneself (income.py, vibeloop5): the caller's own rows, amounts and the rates and rules of the service; nobody else is named": ["GET /me/income", "GET /me/income/calculator", "GET /me/income/rules"],
    "The money book and its bills (money_book.py, money_bills.py, vibeloop5): people are named by _handles only, which asks gone_for; the other names are of books, categories, limits and what the writer typed on a bill; a new bill to an @ID asks gone_for": [
        "GET /me/money", "GET /me/money/{bid}", "GET /me/money/{bid}/bills/month", "POST /me/money",
        "POST /me/money/{bid}/close", "POST /me/money/{bid}/rows", "PUT /me/money/{bid}"],
    "Joining a membership (routes_earn.py): open_tier asks gone_for about the creator before the order is made": ["POST /earn/memberships/join"],
    "LoopVib Passport and LoopVib's own invoice to a store, read by vibeloop4 (17 Dec): the passport here is the caller's own (somebody else's is /users/{id}/loop-passport, which asks gone_for and the blocks); the invoice names the store and LoopVib, for the store's own people": [
        "GET /me/loop-passport", "GET /me/loop-passport/file", "GET /shop/stores/{sid}/fee-papers/{month}"],
    "One's own special accounts (special_accounts.py, vibeloop2, 17 Dec; nobody else read it yet): the levels are names staff wrote; the one person named is the contact at LoopVib, left out when no longer staff, stopped or leaving (gone_for). The month is numbers only": [
        "GET /me/special"],
    "One's own folders with RAJI (raji_folders.py, vibeloop2, 17 Dec; nobody else read it yet): titles of one's own chats with RAJI, drafts, films, notes, files and pages; nobody else's words or name": [
        "GET /raji/folders/pick", "GET /raji/folders/{fid}", "PATCH /raji/folders/{fid}", "POST /raji/folders", "POST /raji/folders/{fid}/items", "DELETE /raji/folders/{fid}/items/{kind}/{rid}"],
    "Ways to pay and what opening a vehicle costs, read by vibeloop4 (17 Dec): shop_pay.sold and cash_ok only fetch the caller's own account to ask their switches; nobody is named": ["GET /shop/pay-ways", "GET /lift/vehicles/{vid}/fee", "GET /home/helpers/{sid}/times", "POST /home/helpers/{sid}/price"],
    "Shop UX lane 3 (vibeloop8, 26 Dec): a store's own people only (shop_base.store_of, the same 404 for everybody else): in or out of stock and the set-up list answer with the store's own products and data; its yes or no to a cancel request goes through move() like any step. The address check answers the buyer with their own addresses and the stores already in their cart (shop_cart.build, as GET /shop/cart)": [
        "GET /shop/addresses/reach", "PUT /shop/stores/{sid}/products/{pid}/in-stock", "POST /shop/stores/{sid}/cancel-ask/{pid}", "GET /shop/stores/{sid}/setup"],
    "A discount of LoopVib that a store shares (code_desk.py, vibeloop5, 27 Dec; nobody else read it yet): the owner of the store only (shop_base.store_of, the same 404 for everybody else); the answer has offers and the store's own yes or no, nobody is named": [
        "POST /shop/stores/{sid}/offers/{oid}/share"],
    "A store's Hush chat (shop_hush.py, vibeloop2 and vibeloop5, 27 Dec, shopInHush OFF): room() asks shop_base.seller_gone (leaving, stopped, blocked) at every door and at every reading of a card; the answers name the store, its products and the order, never a person. Starred, found and recent messages show the same card": [
        "GET /conv/{cid}/shop", "GET /conv/{cid}/shop/products", "POST /conv/{cid}/shop/row", "POST /shop/stores/{sid}/chat", "GET /me/files/recent", "GET /me/starred", "GET /search/messages", "POST /messages/{mid}/star", "PUT /messages/{mid}/star-label"],
    "The store's menu on hello (shop_chat_order.py, vibeloop5, 27 Dec, shopChatMenu OFF): the store's owner only (_own_store); the answer is their own greeting with the store's name": ["GET /shop/stores/{sid}/chat-menu", "PUT /shop/stores/{sid}/chat-menu"],
    "Where buyers come from (shop_doors.py, LoopVib15, read by vibeloop5, 27 Dec, both OFF): the stores of one's own order; and for the store's people counted groups of 20 or more, nobody is named; the door of a chat (PUT by the buyer, GET by the owner) answers one word or a count and asks routes_chat.get_conv, which keeps the chat to its two members": ["GET /shop/orders/{oid}/door", "GET /shop/stores/{sid}/growth", "PUT /conv/{cid}/door", "GET /conv/{cid}/door"],
    "Food, Catering & Events (catering_routes.py, vibeloop5, 28 Dec, catering OFF): a provider page names the store and its team as the owner typed them, never a phone; a booking names its customer to the store's people only while it runs, and the sealed address only from the provider's yes; the store's own offers; notices through catering_talk or the plain notice path": ["GET /catering/compare", "GET /catering/providers", "GET /catering/providers/{sid}", "POST /catering/bookings/{bid}/{step}", "POST /catering/providers/{sid}/book", "POST /catering/providers/{sid}/price"],
    "A finished section of the creator guides (learn_done.py, vibeloop5, 27 Dec, guideDone OFF): the caller's own certificate with their own name on it, nobody else's; the public check of the number (internships.verify) never gives the name": ["GET /learn/sections/{key}/certificate"],
}

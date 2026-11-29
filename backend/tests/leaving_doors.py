"""Every route of the app against the one rule of app/leaving.py (who is leaving, erased or suspended is not shown outside chats). The machine looks at each route and everything it calls:
does something on the way build an answer with another person (user_json, creator_json, who, person_json, .name / .handle / .avatar in a dict, a select of User.handle) without a question
of RULES before it? Such a route stands below with its reason, or the test is red. It shows that a rule's NAME stands on the way, not that it decides: the cases of test_erasure_waits
carry the proof. Not seen: names already stored in rows (notices, transactions, Loop.members, tickets) and what is sent by sockets inside chats: they stay, they are the receiver's own record."""
import ast
import pathlib

RULES = {"gone_for", "hidden_from", "leaving", "leaving_ids", "away_ids", "removed", "can_see", "viewable_post", "Viewer", "can_view", "profile_owner", "hidden_private", "no_sale"}
IN_ADDONS = {"blocked_between", "blocked_ids", "blocked_set"}      # leaving's own there (the imports are looked at); in core files they know nothing of leaving and don't count

def red_routes() -> dict:
    """{"METHOD /path": [the functions that name somebody unasked]}"""
    import app as package
    from app import main
    root = pathlib.Path(package.__file__).parent
    SHOW={"user_json","creator_json","who","person_json"}; PERS={"name","handle","avatar","avatar_social","avatar_chat"}
    F={};IMP={}
    for p in root.rglob('*.py'):
      rel=str(p.relative_to(root)); t=ast.parse(p.read_text()); IMP[rel]={}
      for n in ast.walk(t):
        if isinstance(n,ast.ImportFrom):
          for a in n.names: IMP[rel][a.asname or a.name]=((n.module or '').split('.')[-1],a.name)
      for n in ast.walk(t):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)): F.setdefault((rel,n.name),n)
    MOD={pathlib.Path(k).stem:k for k,_ in F}
    info={}
    def look(k):
      if k in info: return info[k]
      rel,_=k; f=F[k]
      nm={n.id for n in ast.walk(f) if isinstance(n,ast.Name)}|{a.name for n in ast.walk(f) if isinstance(n,ast.ImportFrom) for a in n.names}|{n.attr for n in ast.walk(f) if isinstance(n,ast.Attribute)}
      asks=bool(nm & (RULES | (IN_ADDONS if rel.startswith('addons/') else set())))
      emit=False; calls=set()
      for n in ast.walk(f):
        if isinstance(n,ast.Call):
          c=n.func
          if isinstance(c,ast.Name):
            if c.id in SHOW: emit=True
            if (rel,c.id) in F: calls.add((rel,c.id))
            elif c.id in IMP[rel]:
              m,a=IMP[rel][c.id]
              if m in MOD and (MOD[m],a) in F: calls.add((MOD[m],a))
          elif isinstance(c,ast.Attribute) and isinstance(c.value,ast.Name):
            al=IMP[rel].get(c.value.id); m=al[1] if al else None
            if m in MOD and (MOD[m],c.attr) in F: calls.add((MOD[m],c.attr))
        vals=n.values if isinstance(n,ast.Dict) else [n.value] if isinstance(n,ast.DictComp) else []
        for v in vals:
          for x in ast.walk(v) if v else ():
            if isinstance(x,ast.Attribute) and x.attr in PERS and isinstance(x.value,ast.Name) and x.value.id not in('u','me','a','req','b','self'): emit=True
      if any(isinstance(x,ast.Attribute) and x.attr in("handle","name") and isinstance(x.value,ast.Attribute) and x.value.attr=="User" for n in ast.walk(f) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="select" for x in ast.walk(n)): emit=True
      info[k]=(asks,emit,calls); return info[k]
    red = {}; n = 0; unknown = []
    def walk(rs):
      nonlocal n
      for r in rs:
        if hasattr(r,'endpoint') and hasattr(r,'methods'):
          n+=1
          if '/admin' in r.path: continue
          k=(r.endpoint.__module__.replace('app.','',1).replace('.','/')+'.py',r.endpoint.__name__)
          if k not in F: unknown.append(r.path); continue
          st=[k];seen=set()
          while st:
            x=st.pop()
            if x in seen: continue
            seen.add(x)
            a,e,c=look(x)
            if a or any(y!=x and look(y)[0] and not look(y)[1] for y in c): continue
            if e: red.setdefault(sorted(r.methods)[0]+" "+r.path,set()).add(x[0].split("/")[-1]+":"+x[1])
            st+=c
        elif hasattr(r,'original_router'): walk(r.original_router.routes)
        elif hasattr(r,'routes'): walk(r.routes)
    walk(main.app.routes)
    assert n > 1500, n      # the machine really saw the app
    assert not [p for p in unknown if not p.startswith(("/docs", "/openapi", "/redoc"))], unknown      # a route whose function wasn't found was not looked at
    return red

KEPT = {
    'Hush: members of one chat, or friends; the name stays there': [
        "DELETE /addons/b14/convs/{cid}/roles/{uid}", "DELETE /addons/b14/messages/{mid}/voice-note", "DELETE /addons/b14/shop/{sid}", "DELETE /addons/b16/convs/{cid}/weather",
        "DELETE /addons/b9/budget-spends/{sid}", "DELETE /addons/b9/convs/{cid}/timezones", "DELETE /addons/b9/pins/{pid}", "GET /addons/b14/convs/{cid}/polls",
        "GET /addons/b14/convs/{cid}/roles", "GET /addons/b14/convs/{cid}/shop", "GET /addons/b14/convs/{cid}/streak", "GET /addons/b14/convs/{cid}/voice-notes",
        "GET /addons/b14/night-owl", "GET /addons/b14/night-owl/digest", "GET /addons/b14/streaks", "GET /addons/b15/cards", "GET /addons/b15/convs/{cid}/countdowns",
        "GET /addons/b15/convs/{cid}/gratitude", "GET /addons/b15/convs/{cid}/place-notes", "GET /addons/b15/convs/{cid}/rules", "GET /addons/b16/convs/{cid}/lost",
        "GET /addons/b16/convs/{cid}/packing", "GET /addons/b16/convs/{cid}/recipes", "GET /addons/b16/convs/{cid}/weather", "GET /addons/b16/convs/{cid}/workouts",
        "GET /addons/b16/packing/templates", "GET /addons/b16/recipes/saved", "GET /addons/b17/convs/{cid}/anniversary", "GET /addons/b17/convs/{cid}/pad",
        "GET /addons/b17/convs/{cid}/plan-polls", "GET /addons/b6/convs/{cid}/checkins", "GET /addons/b6/convs/{cid}/dice", "GET /addons/b6/convs/{cid}/gifts",
        "GET /addons/b6/convs/{cid}/plans", "GET /addons/b6/convs/{cid}/rides", "GET /addons/b7/convs/{cid}/chores", "GET /addons/b7/convs/{cid}/lends",
        "GET /addons/b7/convs/{cid}/santa", "GET /addons/b7/convs/{cid}/trips", "GET /addons/b7/convs/{cid}/watch", "GET /addons/b8/away/{uid}", "GET /addons/b8/convs/{cid}/jar",
        "GET /addons/b8/convs/{cid}/jar/candidates", "GET /addons/b8/convs/{cid}/notes", "GET /addons/b8/emergency", "GET /addons/b8/emergency/{uid}", "GET /addons/b8/kindness",
        "GET /addons/b8/kindness/{uid}", "GET /addons/b9/confession-boxes/{bid}", "GET /addons/b9/convs/{cid}/budgets", "GET /addons/b9/convs/{cid}/confession-boxes",
        "GET /addons/b9/convs/{cid}/pins", "GET /addons/b9/convs/{cid}/shelf", "GET /addons/b9/convs/{cid}/sprints", "GET /addons/b9/convs/{cid}/timezones", "GET /addons/capsules",
        "GET /addons/capsules/{cid}", "GET /addons/convs/{cid}/pacts", "GET /addons/convs/{cid}/tabs", "GET /addons/safe-arrival", "PATCH /addons/b14/shop/{sid}",
        "PATCH /addons/b15/cards/{card_id}", "PATCH /addons/b16/packing/{pid}", "PATCH /addons/b7/trips/{tid}", "PATCH /addons/b8/notes/{nid_}", "PATCH /addons/pacts/{pid}",
        "POST /addons/b14/convs/{cid}/polls", "POST /addons/b14/convs/{cid}/shop", "POST /addons/b14/convs/{cid}/shop/clear", "POST /addons/b15/cards",
        "POST /addons/b15/convs/{cid}/cards", "POST /addons/b15/convs/{cid}/countdowns", "POST /addons/b15/convs/{cid}/gratitude", "POST /addons/b15/convs/{cid}/place-notes",
        "POST /addons/b15/convs/{cid}/rules/ack", "POST /addons/b15/convs/{cid}/rules/keepers", "POST /addons/b15/countdowns/{cd_id}/react", "POST /addons/b15/wake/{wid}/awake",
        "POST /addons/b15/wake/{wid}/cancel", "POST /addons/b16/convs/{cid}/lost", "POST /addons/b16/convs/{cid}/workouts", "POST /addons/b16/convs/{cid}/workouts/nudge",
        "POST /addons/b16/lost/{lid}/resolve", "POST /addons/b16/lost/{lid}/seen", "POST /addons/b16/packing/templates", "POST /addons/b16/packing/templates/{tid}/use",
        "POST /addons/b16/recipes/{rid}/save", "POST /addons/b17/convs/{cid}/plan-polls", "POST /addons/b17/plan-polls/{pid}/close", "POST /addons/b6/convs/{cid}/checkins",
        "POST /addons/b6/convs/{cid}/dice", "POST /addons/b6/convs/{cid}/gifts", "POST /addons/b6/convs/{cid}/plans", "POST /addons/b6/convs/{cid}/rides",
        "POST /addons/b6/dice/{did}/settle", "POST /addons/b6/dice/{did}/vote", "POST /addons/b6/gifts/{gid}/pledge", "POST /addons/b6/gifts/{gid}/purchased",
        "POST /addons/b6/plans/{pid}/rsvp", "POST /addons/b6/rides/{rid}", "POST /addons/b7/chores/{xid}/done", "POST /addons/b7/convs/{cid}/chores",
        "POST /addons/b7/convs/{cid}/lends", "POST /addons/b7/convs/{cid}/santa", "POST /addons/b7/convs/{cid}/trips", "POST /addons/b7/convs/{cid}/watch", "POST /addons/b7/habits",
        "POST /addons/b7/lends/{lid}/remind", "POST /addons/b7/lends/{lid}/returned", "POST /addons/b7/santa/{sid}", "POST /addons/b7/watch/{wid}/rate",
        "POST /addons/b7/watch/{wid}/vote", "POST /addons/b8/convs/{cid}/jar", "POST /addons/b8/convs/{cid}/notes", "POST /addons/b8/kindness", "POST /addons/b8/reminders",
        "POST /addons/b8/reminders/{rid}", "POST /addons/b9/budgets/{bid}/spends", "POST /addons/b9/confession-boxes/{bid}/close", "POST /addons/b9/convs/{cid}/budgets",
        "POST /addons/b9/convs/{cid}/confession-boxes", "POST /addons/b9/convs/{cid}/pins", "POST /addons/b9/convs/{cid}/shelf", "POST /addons/b9/convs/{cid}/sprints",
        "POST /addons/b9/pins/{pid}/vote", "POST /addons/b9/shelf/{sid}/read", "POST /addons/b9/sprints/{sid}", "POST /addons/capsules", "POST /addons/convs/{cid}/pacts",
        "POST /addons/convs/{cid}/tabs", "POST /addons/safe-arrival", "POST /addons/safe-arrival/{sid}", "POST /addons/tabs/{tid}/settle", "PUT /addons/b14/convs/{cid}/roles/{uid}",
        "PUT /addons/b14/messages/{mid}/voice-note", "PUT /addons/b14/night-owl", "PUT /addons/b15/convs/{cid}/rules", "PUT /addons/b16/convs/{cid}/weather",
        "PUT /addons/b16/packing/templates/{tid}", "PUT /addons/b17/convs/{cid}/pad", "PUT /addons/b17/plan-polls/{pid}/ticks", "PUT /addons/b8/emergency",
        "PUT /addons/b9/convs/{cid}/timezones",
    ],
    'Hush: chats, groups, rooms, Hoods, calls, Moods and Orbit among people who are in them together; the name stays there': [
        "DELETE /conv/{cid}/members/{uid}", "GET /calls", "GET /calls/group/active", "GET /conv", "GET /conv/{cid}/group", "GET /conv/{cid}/requests", "GET /conv/{cid}/rooms",
        "GET /moods/rings", "GET /orbit/status", "GET /status", "GET /towns", "PATCH /conv/{cid}", "PATCH /conv/{cid}/group", "POST /conv", "POST /conv/{cid}/close",
        "POST /conv/{cid}/members", "POST /conv/{cid}/messages", "POST /conv/{cid}/owner", "POST /conv/{cid}/reopen", "POST /conv/{cid}/requests/{uid}", "POST /conv/{cid}/rooms",
        "POST /conv/{cid}/rooms/{rid}/join", "POST /orbit/shares", "POST /status", "POST /towns", "PUT /conv/{cid}/community", "PUT /conv/{cid}/wrapup",
    ],
    'oneself': [
        "GET /addons/b11/bucket", "GET /addons/b3/wishes", "GET /addons/b4/books",
    ],
    'asked two calls away (can_see_note, get_game)': [
        "GET /addons/b11/truths/{gid}", "GET /addons/b12/notes/{nid_}", "POST /addons/b11/truths/{gid}/guess", "POST /addons/b12/notes/{nid_}/save",
        "POST /addons/b12/notes/{nid_}/upvote",
    ],
    "one's own letters and bookings with one other person": [
        "GET /addons/b3/ask", "GET /addons/b3/swaps", "GET /addons/b5/thanks", "POST /addons/b5/office/{sid}/release", "POST /addons/b5/thanks/{tid}/decide",
    ],
    "not a person: a place, plan, gift, tier, campaign, form, file, brand or Hood has that name; or one's own business": [
        "GET /business/campaigns", "GET /business/campaigns/{cid}/report", "GET /business/campaigns/{cid}/report.csv", "GET /business/experiments", "GET /earn/gifts",
        "GET /geo/pin/{pin}", "GET /geo/states", "GET /geo/states/{code}/districts", "GET /health/ready", "GET /lead-forms", "GET /me/earn/tiers", "GET /me/gifts",
        "GET /me/memberships", "GET /me/storage/duplicates", "GET /me/storage/large", "GET /me/subscription", "GET /metrics", "GET /money/plans", "GET /promos/slot",
        "GET /qr/scan/{tok}", "POST /business/campaigns", "POST /business/campaigns/{cid}/{action}", "POST /business/experiments", "POST /business/experiments/{xid}/end",
        "POST /lead-forms", "POST /lead-forms/{fid}/close", "POST /me/earn/tiers", "POST /me/subscription/cancel", "POST /me/subscription/change", "POST /me/subscription/resume",
        "POST /me/subscription/trial", "POST /qr/scan/{tok}", "POST /uploads/{sid}/complete", "PUT /business/campaigns/{cid}", "PUT /lead-forms/{fid}", "PUT /me/earn/tiers/{tid}",
    ],
    "friends and one's own lists: friends keep each other, as the chat does": [
        "GET /friends", "GET /me/lifereel", "GET /me/lifereel.pdf", "GET /me/mood-mutes", "GET /status/{sid}/viewers", "PATCH /friends/{uid}", "POST /me/lifereel/share",
        "POST /status/{sid}/react", "POST /status/{sid}/reply",
    ],
    "the host's own live, and who helps or was removed in it": [
        "GET /live/{lid}/shield", "POST /live", "POST /live/{lid}/end", "POST /live/{lid}/mods", "POST /live/{lid}/remove", "POST /live/{lid}/unremove", "PUT /live/{lid}/filter",
    ],
    'the person themselves, signing in': [
        "GET /me/accounts-for-email", "POST /auth/mfa/verify", "POST /auth/otp/verify", "POST /auth/register/verify",
    ],
    "one's own lists and one's own copy of one's data": [
        "GET /me/blocked", "GET /me/export", "GET /me/hush-archive", "GET /me/hush-export",
    ],
    "one's own record: who asked, whom one muted, who paid": [
        "GET /me/content-prefs", "GET /me/earn/members", "GET /me/removal-requests",
    ],
    "one's own workspace": [
        "GET /org", "POST /org/verify", "PUT /org/departments", "PUT /org/legal", "PUT /org/members/{uid}",
    ],
    "one's own ticket: the record of what was reported": [
        "GET /speakup/mine", "GET /support/tickets/{tid}", "POST /speakup/{tid}/rate", "POST /support/tickets", "POST /support/tickets/{tid}/escalate",
        "POST /support/tickets/{tid}/reopen", "POST /support/tickets/{tid}/reply",
    ],
    'the two sides of an agreed split': [
        "GET /store/products/{pid}/split",
    ],
    'moderators of a Hood': [
        "GET /towns/regional", "GET /towns/{tid}", "GET /towns/{tid}/bans", "GET /towns/{tid}/channels/{cid}/messages", "GET /towns/{tid}/requests", "PATCH /towns/{tid}/settings",
        "POST /towns/{tid}/board", "POST /towns/{tid}/channels", "POST /towns/{tid}/channels/{cid}/messages", "POST /towns/{tid}/join",
    ],
    "one's own thing, just made or changed": [
        "PATCH /addons/b4/books/{bid}", "PATCH /comments/{cid}", "POST /addons/b10/polls", "POST /addons/b11/bucket", "POST /addons/b11/bucket/{iid}/done",
        "POST /addons/b11/bucket/{iid}/reopen", "POST /addons/b11/pins", "POST /addons/b11/throwback/{prid}/entry", "POST /addons/b11/truths", "POST /addons/b11/truths/{gid}/reveal",
        "POST /addons/b12/deals", "POST /addons/b12/doodles", "POST /addons/b12/fits", "POST /addons/b12/notes", "POST /addons/b12/pets", "POST /addons/b13/guides",
        "POST /addons/b13/needs", "POST /addons/b13/signups/{sid}/decide", "POST /addons/b2/challenges/{cid}/entry", "POST /addons/b3/goals", "POST /addons/b3/goals/{gid}/tick",
        "POST /addons/b3/pulse", "POST /addons/b3/skills", "POST /addons/b4/books", "POST /addons/b4/gems", "POST /addons/b4/meetups", "POST /addons/b4/meetups/{mid}/cancel",
        "POST /addons/b4/photo-prompt/entries", "POST /addons/b4/recipes", "POST /addons/b5/missions", "POST /addons/b5/missions/{mid}/close", "POST /addons/b5/moodboards",
        "POST /addons/b5/office", "POST /addons/b5/office/{sid}/cancel", "POST /addons/b5/polls", "POST /addons/spark", "POST /addons/spark/{aid}/cheer", "POST /comments/{cid}/pin",
        "PUT /addons/b13/lang/profile",
    ],
    'asked by why_not_join, two calls away (behaviour case)': [
        "POST /loop-invites/join", "POST /loop-invites/look",
    ],
}

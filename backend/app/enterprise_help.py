"""LoopVib for Enterprise, the help pages: ordinary Help Centre articles in one category ("enterprise"), so staff edit them and turn each
one on or off where they edit every other help page (admin Help). The category follows features.entHelp (OFF), which needs features.enterprise.
  POST /admin/ent/help/starter  (content)   adds the category and the starter pages; a page that exists is never overwritten
  GET  /ent/help                (signed in) the published pages of the category: the company panel and RAJI answer from these. 404 while off.
The starter pages describe only what is built (requests, the panel, branches, people, limits); pages for later parts come with those parts."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .enterprise import on
from .perms import perm
from .security import audit, current_user

router = APIRouter()
CAT = {"id": "enterprise", "name": "LoopVib for Enterprise", "feature": "entHelp"}
STARTER = [  # (slug, title, summary, body): plain text, no prices, nothing the panel does not do
    ("ent-what-it-is", "What LoopVib for Enterprise is", "One panel for a company with many brands and branches.",
     "LoopVib for Enterprise is for a business that runs several brands or many branches, such as a food chain, a retail group or a travel company.\nThe company gets one panel in the Ads Manager. It holds the company's brands, branches and people, so each outlet does not need an account of its own.\nLoopVib staff open the panel after reviewing a request. Each part of the panel works only when LoopVib has turned it on for your company."),
    ("ent-request", "Ask for a company panel", "What to send and what happens next.",
     "1. Sign in to the Ads Manager website with your own account. Company accounts are for adults.\n2. Open the Enterprise request form.\n3. Enter the company name, the kind of business (food, retail, travel or other), and how many brands and branches you have. A GSTIN is optional. Add a contact email and a short note on what you need.\n4. Send it. You can send up to three requests a day.\nLoopVib staff then approve the request, ask for more details, or decline it with a note. You see the status and the note where you sent the request."),
    ("ent-branches", "Add and change branches", "One branch at a time.",
     "Each branch has a code, a name and the brand it belongs to. The code must be different for every branch in your company.\nYou can also give a zone, the address, city, state and PIN code, the place on the map and the radius the branch serves.\nA branch is open or closed. Close a branch that has stopped trading.\nOnly people whose role may change brands can add or change branches."),
    ("ent-bulk-branches", "Add many branches from a file", "Check the file first, save all rows or none, undo within 24 hours.",
     "1. Prepare a CSV file. It needs the columns code, name and brand. A file can hold up to 2,000 rows and be up to 1 MB.\n2. Choose Check. Every row is checked and nothing is saved. Each row shows OK or what is wrong with it.\n3. Fix the rows with errors and check again.\n4. Choose Import. All rows are saved together, or none are.\nAn import can be undone for 24 hours. It cannot be undone once one of its branches has spend.\nYou can download all your branches as a CSV file at any time."),
    ("ent-people", "People and what they can see", "Roles, and limiting a person to some brands, branches or zones.",
     "The owner and admins see the whole company. Other people have a role: finance, brand manager, ads manager or viewer.\nThe owner or an admin can limit a person to chosen brands, branches or zones. That person then sees and changes only those.\nInvite people the same way as in any business account. A person who is limited to part of the company uses the company panel only."),
    ("ent-limits", "Limits and spending", "Why a new company cannot spend yet.",
     "Every company has limits on the number of brands, branches and people.\nA new company starts with a monthly spending limit of ₹0, so nothing can be spent. LoopVib finance staff set the spending limit with you.\nPayments run in test mode until LoopVib turns live payments on."),
    ("ent-frozen", "If your company is frozen or closed", "What it means and who to ask.",
     "LoopVib staff can freeze a company, for example while a question about the account is checked. While a company is frozen its panel does not open: the pages say the company is frozen, and nothing is spent.\nA closed company no longer has a panel.\nIf your company is frozen, contact LoopVib support from Help. Staff record a reason for every freeze, resume and close."),    ("ent-campaigns", "One campaign for many brands or branches", "Plan it once; LoopVib makes one campaign for each brand or branch.",
     "1. Open Campaigns in the company panel.\n2. Choose where it runs: the whole company, or chosen brands, zones or branches.\n3. Choose whether it is split by brand or by branch. Split by branch aims each campaign at the branch's own surroundings: its radius, or its city when no radius is set.\n4. Set the budget and send it.\nSending makes one ordinary campaign for each brand or branch. All of them are made and sent together, or none are. LoopVib reviews, shows and charges each one like any other campaign.\nIf the budget is above the amount you may send alone, the campaign waits for somebody else in the company to approve it. Changing a waiting campaign takes the request back.\nA person who is limited to part of the company plans and sees campaigns only inside that part."),
    ("ent-budgets", "Budgets and approvals", "Limits for the company, a brand, a zone or a branch, and when a second person is needed.",
     "A budget belongs to the whole company, a brand, a zone or a branch. It can have a total limit, a daily limit and a monthly limit.\nWhen several budgets cover one campaign, the tightest one decides. The company's monthly spending limit, set by LoopVib finance staff, holds above all of them.\nMaking a budget tighter takes effect at once.\nLoosening a budget above the amount you may change alone waits for somebody else in the company. Your changes of the last 24 hours are counted together.\nWhat is approved is exactly what was asked. If the budget was changed in the meantime, the request no longer counts: ask again.\nA refund goes back into the budget it was charged to."),
    ("ent-payments", "One payment for all brands, and the bill", "Top up once, record each brand's share, read the month's bill by brand.",
     "1. Open Payments in the company panel.\n2. Enter the total and each brand's share of it. You can add your purchase order number.\n3. Save the payment. A payment above the amount you may send alone waits for somebody else in the company.\n4. When it is ready, open it in the payments list and pay on the payment page.\nThe money goes into the company's ad wallet once the payment is confirmed. The split records whose money it was; it does not move any budget.\nPayments run in test mode until LoopVib turns live payments on. In test mode no real money is taken.\nBills shows each month's spend split by brand."),
    ("ent-deals", "Deals for your customers", "A promise to customers always takes two people.",
     "1. Open Deals in the company panel.\n2. Write the deal and its rules in plain words.\n3. Choose the first and last day (up to one year), where it holds (the whole company, or chosen brands, zones or branches), and how many times it can be used in all. Leave the number empty for no limit.\n4. Send it for approval.\nSomebody else in the company approves every deal. People then see it on the brand's page.\nA deal ends on its last day, or earlier when it has been used the full number of times. You can stop a running deal at any time."),
    ("ent-map", "The branch map", "See where your branches are and which are open.",
     "Branch map shows every branch you may see at its place on the map. Each mark tells the branch's status by its shape, its colour and a word.\nA branch appears on the map once it has a map position. Set it where you add or change the branch. The line above the map counts the branches that have none.\nA person who is limited to part of the company sees only the branches of that part."),
    ("ent-rji", "Ask about your company", "Automated answers from your company's own numbers and these help pages.",
     "RAJI answers lets you ask a question in plain words, for example how many branches the company has.\nEvery answer is automated and says so. It is made from your company's own figures in the panel and from these help pages, and it covers only the part of the company you may see.\nIf an answer looks wrong, check the page of the panel it names, or contact LoopVib support from Help."),
]


@router.post("/admin/ent/help/starter")
def starter(a: M.User = Depends(perm("content")), db: Session = Depends(get_db)):
    if not on(db, a): raise HTTPException(404, "Not found")
    r = db.get(M.KV, ("help", "categories")); items = list(((r.value if r else None) or {}).get("items", []))
    new_cat = CAT["id"] not in {c["id"] for c in items}
    if new_cat: db.merge(M.KV(ns="help", key="categories", value={"items": items + [CAT]}))
    made = []
    for n, (slug, title, summary, body) in enumerate(STARTER):
        if db.get(M.Page, slug): continue                     # an edited or deleted-and-remade page is never overwritten
        db.add(M.Page(slug=slug, module="both", kind="guide", title=title, summary=summary, body=body, published=True, updated_by=a.handle, order=10 * (n + 1)))      # the reading order; staff can move a page
        db.merge(M.KV(ns="help", key=f"meta:{slug}", value={"category": CAT["id"], "related": [], "actions": [], "media": []})); made.append(slug)
    audit(db, a.handle, "ent.help.starter", f"category +{int(new_cat)}, pages +{len(made)}"); db.commit()
    return {"category": new_cat, "pages": made, "shown": on(db, None, "entHelp")}


@router.get("/ent/help")
def ent_help(u: M.User = Depends(current_user), db: Session = Depends(get_db)):
    if not on(db, u, "entHelp"): raise HTTPException(404, "Not found")
    slugs = [r.key[5:] for r in db.scalars(select(M.KV).where(M.KV.ns == "help", M.KV.key.like("meta:%"))) if (r.value or {}).get("category") == CAT["id"]]
    pages = db.scalars(select(M.Page).where(M.Page.slug.in_(slugs), M.Page.published.is_(True)).order_by(M.Page.order, M.Page.slug)) if slugs else []
    return {"items": [{"slug": p.slug, "title": p.title, "summary": p.summary, "body": p.body} for p in pages]}

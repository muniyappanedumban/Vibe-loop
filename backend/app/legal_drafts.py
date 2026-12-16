"""vibeloop1, 4 Dec: Privacy policy and Terms of service as CMS DRAFTS for the lawyer, so staff only need to publish them (Admin > Pages).

The text is the website's policy (landing/src/pages/Legal.tsx) with the corrections suggested in .coord/PRIVACY_FACTS_vibeloop5tab.md, where the
old sentence wasn't true of the code. Places the lawyer must fill or confirm are in [square brackets]. Nothing here is published:
POST /admin/legal/drafts makes the pages that don't exist yet, unpublished, and never touches one that exists (staff's words stay theirs).
The public site's footer links a legal page only once it is published (public_site.legal_live)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from . import models as M
from .db import get_db
from .perms import perm
from .security import audit

router = APIRouter(tags=["legal-drafts"])
STAFF = perm("content")
MARK = "DRAFT FOR THE LAWYER: check every sentence and fill the [brackets] before publishing."

PRIVACY = f"""**{MARK}**

This policy explains what information the LoopVib app and website collect, why, and the choices you have. LoopVib is provided by [registered business name] ("we", "us").

# 1. Who is responsible for your data

[Registered business name] is the Data Fiduciary for personal data processed through LoopVib. This policy is published under the Information Technology Act, 2000, the Information Technology (Reasonable Security Practices and Procedures and Sensitive Personal Data or Information) Rules, 2011, and the Digital Personal Data Protection Act, 2023. Our Grievance Officer's details are at the end of this policy.

# 2. What we collect

## Information you give us

**Account details:** your email address, mobile number, date of birth, @ID and display name, and a password if your account has one (stored only in hashed form).
**Profile:** profile and cover photos, bio and any Facet details you choose to add.
**Your content:** the Drops, Blinks, Loops, Moods, Echoes, comments, messages, files and Vault items you create.
**Places:** your location, only when you allow it: for example to tag a place, find things nearby, send a place in a chat, or share your live location for a time you choose in Orbit.
**Messages to us:** what you send when you contact support or report something.
**Payouts, if you earn on LoopVib:** bank or UPI details and PAN, to pay you and as the tax law requires.

## Information created when you use LoopVib

Your reactions, follows, saves, Squad and Hood memberships.
What you search for, the posts you watch and your interests, to show you relevant posts.
Settings such as privacy choices, Streamdial and wellbeing preferences, and time spent in the app (shown only to you).
Sign-in and security records (IP address and device information), used to keep accounts safe and to limit abuse. We keep them for [period, at least one year: lawyer to confirm].
A notification token for your phone, and crash reports when the app fails, to fix faults.
If you make a payment, the order ID from the payment provider. We do not store card details.

# 3. How we use it

To run LoopVib: create your account, show your content to the audience you choose, deliver messages and calls.
To keep people safe: detect spam and abuse, act on reports, and protect accounts (for example two-step sign-in).
To support you when you contact us.
To meet legal obligations, such as responding to lawful requests from authorities.

We do not sell your personal data.

# 4. Consent

We process your personal data on the basis of the consent you give when you create an account and choose your settings, and for the other lawful uses allowed by Indian law (for example, responding to a legal obligation or a medical emergency). You can withdraw consent at any time by changing your settings or deleting your account; this does not affect processing that already took place.

# 5. Who can see what

**Glow** content is visible to the audience you choose: everyone, Fans, or approved Fans if your profile is private.
**Hush** messages and calls are for the people in the conversation. Our safety staff can see a message that someone reports to us, and messages that are not end-to-end encrypted pass through our servers in a form we can read. [Lawyer: confirm wording.]
**Moods** are deleted when their time is up. **Blinks** are no longer shown to others when their time is up, and stay in your own archive until you delete them.
**Vault** items are visible only to you.
**Facets** show each person only the profile details meant for them.

# 6. Sharing with others

We share personal data only with service providers that help us run LoopVib (such as hosting, storage, notifications, maps, sign-in codes and payments), under contracts that limit their use of it; with other teams of ours where needed to provide the service; and with authorities when the law requires it.

LoopVib data is stored on servers located in India [lawyer: confirm against the running servers]. Some providers, such as those for notifications and maps, may process limited data outside India.

# 7. How long we keep it

We keep your information while your account is active. Moods are deleted when their time is up. Sign-in and security records are kept for [period]. When you delete your account, you are signed out and your account is hidden at once, and it enters a waiting time in which you can change your mind; after that, and after a review, your account and content are deleted within the period the law allows. Messages you sent stay with the people you sent them to, shown as "Deleted account". Records of payments, complaints and reports are kept as the law requires.

# 8. Your rights and choices

**See your data:** the Glassview privacy dashboard in the app shows what we hold about you.
**Download it:** use Download my data in your account settings to get a copy of your data.
**Correct it:** edit your profile and settings at any time.
**Delete it:** delete individual content, or your whole account from your account settings or from the delete-account page on our website, without the app.
**Control your audience:** private profile, who can message you, last seen, read receipts, Facets, blocking.
**Withdraw consent:** change your settings or delete your account at any time.
**Nominate:** you may nominate a person to exercise your rights if you die or become unable to do so. Add a nominee in Settings, or email us.
**Grievance redressal:** contact our Grievance Officer below. If you're not satisfied with our response, you may approach the Data Protection Board of India.

# 9. Children

LoopVib is for adults. You must be at least 18 years old to create an account or use LoopVib. We ask for your date of birth when you sign up. If we learn that someone under 18 has an account, we will act on it.

A parent or guardian who thinks their child has an account can contact our Grievance Officer to have it reviewed or deleted.

# 10. Security

We use access controls, hashed passwords, two-step sign-in and monitoring to protect your data. No online service can be completely secure, so please use a strong password and turn on two-step sign-in.

If a personal data breach occurs, we will inform affected users and the Data Protection Board of India as required by law.

# 11. Changes to this policy

If we make important changes, we'll let you know in the app or on this page before they take effect.

# 12. Grievance Officer

For privacy questions, requests or complaints, contact our Grievance Officer: [name, email, postal address]. We acknowledge a complaint within 24 hours and resolve it within [7] days."""

TERMS = f"""**{MARK}**

These terms are an agreement between you and [registered business name] for your use of LoopVib. By creating an account or using LoopVib, you agree to them.

# 1. Who can use LoopVib

You must be at least 18 years old. You must give accurate account details and keep your password safe. You're responsible for activity on your account.

# 2. Your content

You own what you post. By posting on LoopVib, you give us a non-exclusive, royalty-free licence to host, store, display and share your content only as needed to operate LoopVib and show it to the audience you choose. This licence ends when you delete the content or your account, except where others have already shared it within LoopVib or we must keep it by law.

# 3. House rules

Be kind and respect others. You must not post, share or send content that harasses, bullies, threatens or impersonates anyone; is obscene, pornographic, paedophilic, or harmful to children; is hateful or promotes enmity on the basis of religion, caste, race, gender or any other identity; invades someone's privacy, including their body or private information, or is shared without consent; infringes copyright, trademarks or other rights (rights holders can report it through the app); is knowingly false or misleading, or promotes gambling, scams or illegal activity; threatens the unity, integrity, security or sovereignty of India, or public order; or contains viruses or code meant to disrupt any system.

You must also not spam, buy or fake engagement, access accounts or data that aren't yours, or interfere with LoopVib.

# 4. Hoods and communities

Hood owners and moderators set house rules for their Hood and can approve members. These terms still apply in every Hood, and we can act on any Hood that breaks them.

# 5. Safety and enforcement

We act as an intermediary under the Information Technology Act, 2000 and follow the Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021. You can report content and accounts in the app or to our Grievance Officer. We may remove content, limit features, or suspend or close accounts that break these terms or the law. You can see your account standing in the app and contact us if you think we made a mistake.

If content shows you in a state of nudity or a sexual act, or impersonates you, report it to us and we will act on it within [2] hours. Other complaints are resolved within [7] days. [Lawyer: confirm both times.]

# 6. Paid features

If LoopVib offers paid features, prices and terms will be shown before you pay. Payments are processed by our payment providers; we do not store card details. Cancellations and refunds are covered by the refund and cancellation policy; paid features are digital and nothing is shipped.

# 7. Advertising

[Lawyer: choose one before publishing. While ads are off:] The first version of the LoopVib app doesn't show ads. If that changes, we'll update these terms first. [Once ads are on:] Ads are clearly labelled as ads. Ads are never placed inside Hush conversations or calls or in Vault, and are never aimed at people under 18 or based on sensitive traits.

# 8. Ending your account

You can delete your account at any time from your account settings. Deletion has a waiting time in which you can change your mind.

# 9. Disclaimers and liability

LoopVib is provided "as is". We work hard to keep it available and safe, but we can't promise it will always be uninterrupted or error-free. To the extent allowed by law, we are not liable for indirect or consequential losses, or for content posted by other users.

# 10. Indemnity

If you break these terms or the law and someone makes a claim against us because of it, you agree to cover the reasonable losses that result, to the extent allowed by law.

# 11. Disputes and governing law

If you have a problem, please contact our Grievance Officer first; most issues can be resolved quickly. These terms are governed by the laws of India, and the courts at Dharmapuri, Tamil Nadu have exclusive jurisdiction, subject to any rights you have under the Consumer Protection Act, 2019.

# 12. Changes

We may update these terms. If changes are important, we'll tell you in the app or on this page before they take effect.

# 13. Grievance Officer

[Name, email, postal address.]"""

REFUND_EMPTY = "[DRAFT: the refund and cancellation policy has not been written yet. Admin > Company & legal details > Refund policy.]"
# Not written yet. The place, the version, the second person and the record of who accepted are there; the words are the lawyer's. Each line is something the lawyer has to decide, not a promise.
def _empty(what: str, *points: str) -> str: return f"[DRAFT: the {what} has not been written yet. The lawyer writes it here.]\n\n" + "\n".join(f"[{p}]" for p in points)
SUBSCRIPTION = _empty("subscription policy", "What a joining fee, a verification fee and a plan are, and that each is paid for separately", "Length of a plan, renewal, the days after it ends", "Changing, pausing and ending a plan", "Price changes and how people are told before", "What stays when a plan ends", "Tax and the bill")
CREATOR = _empty("creator agreement", "Who can be a creator, and the age", "What belongs to the creator and what LoopVib may do with it", "Earnings, LoopVib's part, the smallest amount and the day of a payout", "Tax taken off and the papers needed", "Paid posts have to say so", "Money held back, a plan ended, an account closed", "Complaints")
BRAND = _empty("brand collaborator agreement", "Who may sign for a brand", "Campaigns, what was agreed with a creator, and changes to it", "Payment, LoopVib's part and tax", "Labels on paid posts and other advertising rules", "People's data a brand gets, and what it may do with it", "Stopping a campaign, refunds and complaints")
DRAFTS = {
    "privacy": ("Privacy policy", "What LoopVib collects, why, and your choices. " + MARK, PRIVACY),
    "terms": ("Terms of service", "The agreement for using LoopVib. " + MARK, TERMS),
    "refund-policy": ("Refund and cancellation policy", "When and how payments are refunded or cancelled. " + MARK, "{refund}"),
    "subscription-policy": ("Plans and fees", "Joining fee, verification and plans: what each is for, renewal and ending. " + MARK, SUBSCRIPTION),
    "creator-agreement": ("Creator agreement", "For people who earn with LoopVib. " + MARK, CREATOR),
    "brand-agreement": ("Brand collaborator agreement", "For brands that work with creators. " + MARK, BRAND),
}


def render(body: str, c: dict, name_set: bool) -> str:
    """vl5tab: fill the [brackets] from the company record (legal_settings.company). An empty field keeps its visible
    placeholder, so nobody publishes a blank without seeing it."""
    g = c["grievanceOfficer"]; name = c["registeredBusinessName"] if name_set else ""
    if name: body = body.replace("[registered business name]", name).replace("[Registered business name]", name)
    if g["name"] and g["email"] and g["postalAddress"]:
        who = f"{g['name']}, {g['email']}, {g['postalAddress']}"
        body = body.replace("[name, email, postal address]", who).replace("[Name, email, postal address.]", who + ".")
    body = body.replace("within 24 hours and resolve it within [7] days", f"within {c['complaintAckHours']} hours and resolve it within {c['complaintResolveDays']} days")
    body = body.replace("Other complaints are resolved within [7] days", f"Other complaints are resolved within {c['complaintResolveDays']} days")
    if c["courtCity"]: body = body.replace("the courts at Dharmapuri, Tamil Nadu", f"the courts at {c['courtCity']}")
    return body.replace("{refund}", c["refundPolicyText"] or REFUND_EMPTY)


def rendered(db: Session) -> dict[str, tuple[str, str, str]]:
    from .legal_settings import company
    raw = db.get(M.KV, ("legal", "settings")); name_set = bool(raw and (raw.value or {}).get("businessName"))
    c = company(db)
    return {k: (t, s, render(b, c, name_set)) for k, (t, s, b) in DRAFTS.items()}


def make(db: Session, by: str) -> list[str]:
    """The drafts that don't exist yet, unpublished. Returns the slugs made."""
    from .routes_pages import save_version
    made = []
    for slug, (title, summary, body) in rendered(db).items():
        if db.get(M.Page, slug): continue
        p = M.Page(slug=slug, module="both", kind="page", title=title, summary=summary[:400], body=body, published=False, version=1, updated_by=by)
        db.add(p); db.flush(); save_version(db, p, by, "draft for the lawyer"); made.append(slug)
    return made


@router.post("/admin/legal/drafts")
def post_drafts(a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    made = make(db, a.handle)
    audit(db, a.handle, "legal.drafts", f"made {', '.join(made) or 'nothing (all exist)'}"); db.commit()
    return {"made": made, "published": False}


@router.get("/admin/legal/drafts/{slug}")
def get_draft(slug: str, a: M.User = Depends(STAFF), db: Session = Depends(get_db)):
    """The draft as it would be made now, with the company details filled in (empty ones keep their [brackets])."""
    d = rendered(db).get(slug)
    if not d: from fastapi import HTTPException; raise HTTPException(404, "No such draft")
    return {"slug": slug, "title": d[0], "summary": d[1], "body": d[2]}

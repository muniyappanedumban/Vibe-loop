#!/usr/bin/env python3
"""Personal-data inventory + minimisation review (EM-20-021), generated from the SQLAlchemy models — re-run after schema
changes:  backend/.venv/bin/python scripts/gen_data_inventory.py  → docs/registers/DATA_INVENTORY.csv + DATA_INVENTORY.md

For every column: table, column, type, category (identity / contact / location / financial / government_id / credential /
content / device / behaviour / safety / system), sensitivity (high / medium / low), whether the table is erased with the
account (user FK and not in PURGE_KEEP) or kept with the reason from PURGE_KEEP, whether it's in the self-service export,
and a review flag for minimisation (free-text columns, raw IPs, precise location, long-lived identifiers).
Classification is by column name and type (deterministic rules below) — a starting point for the DPO review, not a verdict.
"""
import csv, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend")); os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://localhost/none")

RULES = [  # (regex on column name, category, sensitivity)
    (r"(password|_hash$|totp|secret|_enc$|token|otp|recovery|public_key|sig$)", "credential", "high"),
    (r"(aadhaar|pan(_|$)|gstin|cin$|udyam|passport|kyc|ifsc|account_number|upi|vpa)", "government_id", "high"),
    (r"(lat$|lng$|lon$|latitude|longitude|geo|location|precise)", "location", "high"),
    (r"(birth|dob|(^|_)age($|_)|teen|guardian|gender|religion|caste|health)", "identity_sensitive", "high"),
    (r"(amount|gross|fee|price|paise|balance|payout|refund|invoice|gst|tax|wallet|spend)", "financial", "medium"),
    (r"(email|phone|mobile|contact|address|pincode|pin_code)", "contact", "medium"),
    (r"(^ip$|_ip$|^ip_|user_agent|device|push|platform)", "device", "medium"),
    (r"(name$|handle|bio|avatar|cover|pronouns|city|state|country|lang)", "identity", "low"),
    (r"(text|body|caption|note|details|message|comment|answers|minutes|feedback|resume|evidence|cover_note|description)", "content", "medium"),
    (r"(seen|view|click|impression|watch|search|query|history|last_)", "behaviour", "low"),
    (r"(report|flag|scan|blocked|incident|appeal|strike)", "safety", "medium"),
]
REVIEW = [
    (r"(^ip$|_ip$)", "raw IP: keep masked (security events already mask) and time-limited"),
    (r"(lat$|lng$|precise)", "precise location: keep only while sharing is live; coarse by default"),
    (r"(text|body|note|details|message|answers|minutes|feedback|cover_note|description)", "free text can hold personal data: covered by erasure/retention?"),
    (r"(user_agent)", "device fingerprint detail: truncate"),
]


# Tables keyed by a user/advertiser id WITHOUT a foreign key, so the generic erasure doesn't reach them. Each is a deliberate
# keep with its reason — the reasons marked LEGAL-CONFIRM need the owner's counsel to confirm the retention period.
NO_LINK_KEEP = {
    "creator_kyc": "LEGAL-CONFIRM: payout KYC (PAN, bank, UPI — encrypted) kept for the KYC/PMLA retention period after the last payout",
    "consent_records": "proof of consent (DPDP s6) — kept; holds a short IP hash and user agent only",
    "ad_billing": "business billing identity (GSTIN) — tax law",
    "ad_invoices": "tax invoices — tax law", "tax_snapshots": "GST snapshots — tax law",
    "publishes": "one-time publish token ids, not personal",
}

def classify(col: str):
    c = col.lower()
    for rx, cat, sens in RULES:
        if re.search(rx, c): return cat, sens
    if c in ("id", "at", "created_at", "updated_at", "status", "kind", "version"): return "system", "low"
    return "other", "low"


def main():
    import app.main  # noqa: F401  registers every model
    from app.db import Base
    from app.routes_trust import PURGE_KEEP, PURGE_DELETE, PURGE_EXTRA, _user_fk_columns
    fk_tables = {t for t, _ in _user_fk_columns()} | {t for t, _ in PURGE_DELETE} | {t for t, _ in PURGE_EXTRA} | {"users"}
    rows = []
    for t in sorted(Base.metadata.tables.values(), key=lambda x: x.name):
        erased = ("users row anonymised" if t.name == "users" else "kept: " + PURGE_KEEP[t.name] if t.name in PURGE_KEEP
                  else "erased with account" if t.name in fk_tables else "kept by design: " + NO_LINK_KEEP[t.name] if t.name in NO_LINK_KEEP else "no user link")
        for c in t.columns:
            cat, sens = classify(c.name)
            if cat in ("system", "other") and t.name not in fk_tables: continue   # non-personal tables: only list personal-looking columns
            flag = next((why for rx, why in REVIEW if re.search(rx, c.name.lower())), "")
            rows.append({"table": t.name, "column": c.name, "type": str(c.type)[:30], "category": cat, "sensitivity": sens,
                         "erasure": erased, "in_export": "yes" if t.name in fk_tables else "n/a", "review": flag})
    out = os.path.join(ROOT, "docs", "registers"); os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "DATA_INVENTORY.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    by = {}
    for r in rows: by.setdefault((r["category"], r["sensitivity"]), 0); by[(r["category"], r["sensitivity"])] += 1
    high = [r for r in rows if r["sensitivity"] == "high"]
    kept_high = [r for r in high if r["erasure"].startswith("kept")]
    confirm = sorted({r["table"] for r in rows if "LEGAL-CONFIRM" in r["erasure"]})
    nolink_high = [r for r in high if r["erasure"] == "no user link"]
    L = ["# Personal-data inventory (generated)", "", "`backend/.venv/bin/python scripts/gen_data_inventory.py` — EM-20-021. Rules-based "
         "classification for the DPO's minimisation review; full rows in DATA_INVENTORY.csv.", "",
         f"- Tables: {len({r['table'] for r in rows})} · personal-looking columns: {len(rows)} · high sensitivity: {len(high)}",
         f"- High-sensitivity columns KEPT after erasure (legal reason in PURGE_KEEP): {len(kept_high)}",
         f"- High-sensitivity columns in tables with NO user link (check how they're found and deleted): {len(nolink_high)}",
         f"- Columns flagged for minimisation review: {sum(1 for r in rows if r['review'])}",
         f"- Retention needing the owner's legal confirmation: {', '.join(confirm) or 'none'}", "", "## By category", "",
         "| Category | High | Medium | Low |", "|---|---|---|---|"]
    for cat in sorted({k[0] for k in by}):
        L.append(f"| {cat} | {by.get((cat, 'high'), 0)} | {by.get((cat, 'medium'), 0)} | {by.get((cat, 'low'), 0)} |")
    if kept_high:
        L += ["", "## High-sensitivity data kept after account erasure", ""] + [f"- `{r['table']}.{r['column']}` ({r['category']}) — {r['erasure']}" for r in kept_high[:60]]
    if nolink_high:
        L += ["", "## High-sensitivity data without a user link", ""] + [f"- `{r['table']}.{r['column']}` ({r['category']})" for r in nolink_high[:60]]
    open(os.path.join(out, "DATA_INVENTORY.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[4:8]))


if __name__ == "__main__":
    main()

# 16 · Ledger spine accounting

How VibeLoop books money. The double-entry journal is the book of record. The creator ledger and the ad wallet are sub-ledgers, and they must always agree with the journal.

**Code:** `backend/app/journal.py`, `ledger.py`, `routes_journal.py`, `routes_recon.py`, `makerchecker.py`.
**Pending PRs:** `gst.py` (#81), `routes_ad_billing.py` (#81), `routes_finance_dash.py` (#90).

Amounts are integer **paise**. In stored lines, **debit = positive** and **credit = negative**.

## 1. Chart of accounts

| Account | Type | Party | Meaning |
|---|---|---|---|
| `gateway_clearing` | asset | – | Collected by Razorpay/Cashfree, not yet settled to our bank |
| `bank` | asset | – | Our bank account (settlements in, creator payouts out) |
| `creator_payable` | liability | creator id | Owed to a creator |
| `advertiser_wallet` | liability | advertiser id | Prepaid ad balance. A debit balance means a credit-line receivable (#81) |
| `tax_payable` | liability | – | GST collected, owed to the government (#81, only when GST is on) |
| `revenue_commission` | revenue | – | Platform share of creator sales (tips, gifts, memberships, digital) |
| `revenue_subscription` | revenue | – | VibeLoop plans |
| `revenue_ads` | revenue | – | Ad spend, recognised when spent |
| `adjustments_expense` | expense | – | Goodwill credits and corrections paid to creators |

Party accounts (`creator_payable`, `advertiser_wallet`) **must** carry a party id. All other accounts **must not**. `journal.post` enforces this.

## 2. Invariants

These are enforced in code or in the database:

1. **Balanced.** Every entry's lines sum to 0, or `post()` raises `Unbalanced`. The nightly recon also re-checks with `integrity_issues()` → `journal_unbalanced`.
2. **Immutable.** DB triggers `journal_entries_immutable` and `journal_lines_immutable` reject UPDATE and DELETE (migration `f3a7c1d5b9e2`). Corrections are made only by `reverse(entry)`, which mirrors every line in a new `reversal` entry.
   - `reverses_id` is unique, so an entry can be reversed at most once.
   - A reversal can't itself be reversed.
3. **Idempotent.** Each event has a unique idempotency key (`idem`), for example `sale:{order}`, `refund:{refund}`, `payout:{id}`, `adspend:ev:{event}`, `adtax:{invoice}` or `settle:{provider}:{ref}`. Replaying a webhook posts nothing.
   - The insert runs inside a savepoint (`begin_nested`), so a lost race rolls back only that row.
4. **Sub-ledger agreement.** Per creator, the `creator_payable` balance must equal the creator sub-ledger, which is the sum of `ledger_entries.net` excluding requested or reversed payout rows.
   - A difference is reported as `journal_subledger_mismatch` by `GET /admin/journal/integrity` and in nightly recon.
5. **Test money is separate.** Entries from test-mode or sandbox orders have `test_mode=true`, and their memos are tagged `[sandbox]`. The trial balance, the finance position and the GST report exclude them unless `includeTest=true`. `production_problems` refuses `SANDBOX_MONEY` in production.
6. **Revenue timing.**
   - Creator sales and subscriptions are recognised when paid.
   - An ad wallet top-up is a **liability**. Revenue is recognised only when the money is **spent**.
   - Unexpired subscriptions are disclosed as deferred (an estimate) in `/admin/finance/position`. They are not posted.

## 3. Postings, with examples

Each example shows debit (Dr) and credit (Cr) lines, as posted by the `journal.on_*` functions.

**Creator sale.** A ₹1,000 tip with a 10% commission rule:
```
sale:ord_1      Dr gateway_clearing        100000
                Cr creator_payable (u2)     90000
                Cr revenue_commission       10000
```
With GST on (#81), the commission is a GST-inclusive supply to the creator. Example: IGST at 18% on ₹100 gives 1525.
```
                Cr revenue_commission        8475
                Cr tax_payable               1525
```

**Platform sale.** A ₹118 subscription. With GST on, buyer in TN, and the platform in TN, the tax splits as CGST 9 + SGST 9:
```
sale:ord_2      Dr gateway_clearing         11800
                Cr revenue_subscription     10000
                Cr tax_payable               1800
```

**Refund.** Half of `ord_1` is refunded. The creator part and the platform part are taken back pro rata, and the GST credit note uses the original rate and place of supply:
```
refund:rf_1     Cr gateway_clearing         50000
                Dr creator_payable (u2)     45000
                Dr revenue_commission        5000   (4237 + tax 763 when GST was on)
```

**Ad wallet top-up, then spend.**
```
adtopup:ord_3   Dr gateway_clearing         50000
                Cr advertiser_wallet (adv)  50000      ← liability, not revenue
adspend:ev:42   Dr advertiser_wallet (adv)     20
                Cr revenue_ads                 20      ← recognised per charged impression/click/view
```
A refund of ad spend (`ad_refund`) mirrors the spend posting.

The monthly tax invoice (`ad_tax`, #81) moves the GST part of that month's spend out of `revenue_ads`:
```
adtax:inv_9     Dr revenue_ads               1800
                Cr tax_payable               1800      (a credit note is the mirror image)
```

**Creator payout.** When a payout is marked paid or the provider confirms it, and when a payout bounces:
```
payout:po_1         Dr creator_payable (u2)  50000
                    Cr bank                  50000
payout_return:po_1  Dr bank                  50000
                    Cr creator_payable (u2)  50000
```

**Settlement from the gateway to the bank** (`POST /admin/finance/settlements`, #90). The amount is capped at what is in clearing:
```
settle:razorpay:setl_001   Dr bank              120000
                           Cr gateway_clearing  120000
```

**Manual adjustment** (goes through maker-checker when it is above the threshold):
```
adjust:key      Dr adjustments_expense       amount
                Cr creator_payable (u2)      amount
```

## 4. Controls

- **Maker-checker** (`makerchecker.py`, off by default). When it is on, these actions create an approval request that a *different* finance staff member must approve:
  - adjustments, refunds and payouts above a threshold;
  - commission-rule changes;
  - GST settings (`tax`, #81);
  - raising an advertiser's credit line (`credit_line`, #81).

  Nobody approves their own request, and loosening the settings also needs approval.
- **Payout holds.** Creator entries move from pending to available after `holdDays` (7 by default). A hold (manual or from MC7 risk) keeps them `held`.
- **Nightly recon** (`recon_loop`). It checks:
  - provider orders against our records;
  - the trial balance;
  - journal against sub-ledger agreement.

  Issues show up in the admin recon page.

## 5. Finance APIs

| Endpoint | Purpose |
|---|---|
| `GET /admin/journal` | List entries (filters: kind, account, party, ref) |
| `GET /admin/journal/trial-balance` | Debits = credits check; test money excluded by default |
| `GET /admin/journal/integrity` | Unbalanced entries and sub-ledger mismatches |
| `POST /admin/journal/{id}/reverse` | The only way to correct an entry |
| `GET /admin/finance/position?from&to` (#90) | Billings vs settled vs recognised vs deferred, monthly series, end balances |
| `GET /admin/gst/report[.csv]` (#81) | GSTR-style summary from `tax_snapshots` |

## 6. Known limits (honest)

- Settlements are recorded from the provider's settlement report. Fetching them automatically from the Razorpay/Cashfree settlement APIs is not built yet.
- The deferred figure for subscriptions is a straight-line estimate. A deferred-revenue posting with monthly release is not implemented.
- Gateway fees (MDR) are not booked as an expense yet. Today they appear as the difference between clearing and the settled amount.

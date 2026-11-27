# Payment reconciliation — how money is checked

For: finance admins and the engineers who support them. Amounts are in paise unless shown as ₹.
Status: describes what is on `develop` on 27 Nov 2026. Items marked **(pending PR)** are written but not merged yet.

## 1. Rules that never change

- **Only a verified provider webhook marks an order paid.** A "payment successful" message from the app or browser never does (`routes_money.mark_paid`). Webhook events are replay-protected (`webhook_events`).
- **Nothing in the admin moves money by itself.** A refund is recorded, then marked processed with the provider's refund id. That happens only once the money has really gone back, either from the Razorpay/Cashfree dashboard or through the refund rail sync.
- **The journal is the book of record.** Every money event posts one double-entry journal entry whose debits equal its credits. Entries are never edited; a correction is a reversal entry.
- **No real money until live keys are set.** Without provider keys, staging uses the sandbox checkout, and every order is in test mode. Test-mode and demo orders are excluded from every money total.

## 2. Where each payment goes (chart of accounts)

| Account | Type | What it holds |
|---|---|---|
| gateway_clearing | asset | Collected by Razorpay/Cashfree, not yet settled to our bank |
| bank | asset | Our bank account: settlements in, creator payouts out |
| creator_payable | liability | Owed to creators, per creator |
| advertiser_wallet | liability | Prepaid ad balances; not revenue until spent |
| deferred_revenue | liability | Subscriptions paid for but not yet earned; released daily |
| tax_payable | liability | GST collected (only when GST is on) |
| revenue_commission / revenue_subscription / revenue_ads | revenue | Platform income |
| gateway_fees | expense | Gateway charges taken out of settlements |
| gst_input_credit | asset | GST charged on those gateway fees |

Sub-ledgers (`ledger_entries` for creators and the platform, `ad_wallet_entries` for advertisers) keep per-party views. The nightly check makes sure they agree with the journal.

## 3. The daily cycle

1. **Collection.** The buyer pays on the provider's hosted page. The webhook marks the order paid, the journal debits `gateway_clearing`, and the revenue or liability account is credited.
2. **Settlement (LS-7).** Once a day, `settlements.sync` asks each configured gateway for its settlements and books each new one: gross out of clearing, fees to `gateway_fees`, GST on fees to `gst_input_credit`, the rest to `bank`. Each settlement is booked once, keyed by the provider's settlement id. A settlement larger than what is waiting in clearing is **not booked**; it is raised as an issue instead.
3. **Nightly reconciliation.** It runs at `hourUtc`, default 21:00 UTC (02:30 IST), and can be changed in Admin → Money → Reconciliation settings. It first syncs refunds stuck in "processing", then runs the ledger check below and saves the result as a run. If there are errors, the owner account gets a notice.
4. **Manual run.** Use `POST /admin/money/reconcile` at any time. The result is saved as a run and audited.
5. **Settlement file check.** Upload the provider's settlement export (`POST /admin/money/reconcile/settlement`) to compare it line by line with our orders.

## 4. What the check looks for

| Issue | Severity | Meaning / what to do |
|---|---|---|
| stale_unpaid | info | Created over 24 h ago and never paid. Check the provider; usually abandoned. |
| paid_without_time | warn | A paid order has no paid time. Find the webhook in the provider dashboard. |
| bad_fee | error | The platform fee is below 0 or above the order amount. Engineering bug: escalate. |
| subscription_missing | error | A subscription was paid but no subscription was created. Create it or refund. |
| test_mode_paid | info | Paid in test mode: no real money. Nothing to do. |
| over_refunded | error | More was refunded than paid. Stop: check the provider refunds now. |
| refund_status_mismatch | error/warn | The order status disagrees with the processed refunds. Fix the status after checking the provider. |
| journal_unbalanced | error | A journal entry's debits ≠ credits. Engineering bug: escalate. |
| journal_subledger_mismatch | error | The creator balance in the journal ≠ the sub-ledger. Escalate before any payout run. |
| duplicate_in_settlement | warn | The same order appears twice in the provider file. Ask the provider. |
| missing_in_ledger | error | The provider settled an order we don't know. Possible missed order creation: escalate. |
| unpaid_in_ledger | error | The provider settled it, but our status is not paid, so a webhook was missed. Replay it from the provider dashboard. |
| amount_mismatch | error | The settled amount ≠ the order amount, even after refunds. Check for partial refunds or fees. |
| missing_in_settlement | warn | Paid with us but not in the file. Often just a later settlement date; check the next file. |

The run summary shows live-mode orders, gross, fees, refunded, net, pending refunds, the issue and error counts, and whether the journal balances.

## 5. Refunds

1. Record the refund against a paid order (`POST /admin/money/refunds`). It is checked so you can't refund more than was paid. Above the maker-checker limit, a second finance admin must approve it.
2. Send it: `/admin/money/refunds/{id}/send` uses the provider's refund API through the refund rail. You can also refund in the provider dashboard and mark it processed with the provider's refund id.
3. The journal reverses the creator and platform parts. When the sale was taxed, a GST credit note is created at the original rate and place of supply.
4. The buyer gets a "Refund processed" notice.

## 6. Ads money

- Top-ups go to `advertiser_wallet`; they are a liability, **not revenue**.
- Revenue is booked when an ad event is charged (`revenue_ads`).
- Ad refunds put money back into the wallet with a reason.
- The advertiser invoice shows: opening balance + top-ups − spend + refunds = closing balance.

## 7. Service orders and credits (pending PR)

- **#278 price book.** Jobs, meetings, leads, installs and packs are sold as payment orders of kind `service`, with order lines. The lines turn `paid` only in the webhook path. Receipts carry the GST snapshot when GST is on.
- **#287 service credits.** A credit pack (₹10–₹1,000) tops up non-transferable credits after a verified payment. Small services (₹1–₹9) are paid from credits as orders with provider `credits`. Each credit movement can be applied only once, and each person's credit account is locked while it changes. There is no transfer or cash-out.
- **Open decision for finance:** pack revenue is currently booked when the pack is paid (the existing ledger). Deferring it until the credits are spent, as the ad wallet does, has not been built. It needs a finance-owner decision.

## 8. Daily checklist for the finance admin

1. Open Admin → Money → Reconciliation. Check the latest nightly run: **0 errors** and **journal balanced**.
2. Work every `error` row, using the table in §4.
3. Once a week, or whenever the provider sends a file, upload the settlement export and clear `missing_in_ledger` and `amount_mismatch`.
4. Check that pending refunds are moving. Anything in "processing" for more than 2 days: check the provider.
5. Before a payout run, make sure there are no `journal_subledger_mismatch` issues.

Every action above is in the audit log: who did it and when.

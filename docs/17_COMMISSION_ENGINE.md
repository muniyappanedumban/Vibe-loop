# 17 · Commission engine

This doc covers how the platform's share of a creator sale is decided, how rates change without rewriting history, and where the result is booked.

**Code:** `backend/app/ledger.py` (`CommissionRule`, `resolve_rule`, `split`, `record_paid_order`) and `routes_ledger.py` (admin API).

## 1. Products

The engine prices these products: `tip`, `membership`, `gift`, `digital`, `subscription`, `campaign`, and `any` (used in creator rules only).

Orders map onto products through `ORDER_PRODUCT`: `tip`→tip, `product`→digital, `subscription`→subscription, `membership`→membership, `gift`→gift.

Subscriptions and orders without a creator are **platform sales**: the whole amount is platform revenue and no commission is calculated.

## 2. Rules

A rule (`commission_rules`) stores the **creator share** in basis points, 0–10000. The platform share is the rest: `10000 − creator_share_bps`.

| Field | Meaning |
|---|---|
| `scope` | `global`, `product`, `creator`, or `campaign` |
| `product` | The product it prices (`any` is allowed only for creator scope) |
| `subject_id` | The creator id or campaign id (required for creator and campaign scope, forbidden otherwise) |
| `effective_from` / `effective_to` | The validity window. Open-ended when `effective_to` is null |
| `supersedes` | The rule this one replaced |

**Rules are never edited in place.** A new permanent rate closes the open rule for the same slot (scope, product, subject) at the new rule's start time and records `supersedes`. Each past ledger row keeps its `rule_id`, so you can always see exactly what priced it.

- **Temporary rate** (with `effective_to`): it sits on top of the permanent rule and doesn't close it. When it expires, the permanent rule applies again by itself.
- **Scheduled change:** `effective_from` can be in the future. A start in the past is rejected, because past sales keep the rule that priced them.

## 3. Precedence

`resolve_rule(product, creator, campaign, at)` takes the rules active at the transaction time and picks the first match in this order:

1. `campaign` rule for this campaign
2. `creator` rule for this creator **and this product**
3. `creator` rule for this creator with product `any`
4. `product` rule for this product
5. `global` rule

If several rules match at the same level, the one with the latest `effective_from` wins, so temporary and scheduled rules beat older ones.

**No rule at all:** the engine falls back to the money settings. If `platformFees` is on, the platform takes `feePercent` (8% by default). If it is off, the platform takes 0%. A fresh install therefore behaves the same as before rules existed.

## 4. Splitting a sale

```python
creator = amount * bps // 10000          # integer paise, rounded down
commission = amount - creator            # the platform keeps the rounding remainder, never the creator
```

`split()` returns `{gross, creatorShare, commission, creatorShareBps, ruleId, source}`, where `source` is `rule` or `settings.feePercent`.

Worked example: a ₹1,000 tip, where the creator has a 92% tip rule and the product rule is 90%:
- precedence level 2 matches;
- the creator gets 92000 paise and the platform 8000 paise;
- the ledger rows carry `rule_id` of the creator rule.

## 5. Booking

`record_paid_order` runs once per paid order and is idempotent by order. It writes:

- a **creator** sub-ledger row: `net = creatorShare`, status `pending`, `available_at = paid + holdDays`; or status `held` when a payout hold is active;
- a **platform** sub-ledger row: `net = commission`, status `booked`;
- a journal `sale` entry: `Dr gateway_clearing`, `Cr creator_payable`, `Cr revenue_commission`. With GST on (#81), the commission's GST goes to `tax_payable`. See doc 16.

**Refunds** reverse both sub-ledger rows in proportion, plus a matching journal `refund` entry. Demo and seed orders (note `demo…`) are never booked.

## 6. Admin API (finance permission)

| Endpoint | Purpose |
|---|---|
| `POST /admin/commission/rules` | Create a rule (`scope`, `product`, `subjectId`, `creatorSharePct`, `effectiveFrom`, `effectiveTo`, `note`) |
| `POST /admin/commission/rules/{id}/end` | End a rule now |
| `GET /admin/commission/rules` | Rules, including history |
| `GET /admin/commission/preview?amount&product&creatorId&campaignId` | Dry-run the split and see which rule wins |
| `POST /admin/commission/defaults` | Launch rates for products that have no product rule: tips 90/10, memberships 85/15, gifts 80/20, digital 90/10 |

All rule changes go through **maker-checker** when it is enabled with `commissionRules` on. A second finance staff member must approve each change. Every change is audited.

## 7. Guarantees and tests

- Integer math only. The creator is never rounded up beyond their share, and the remainder goes to the platform.
- History is stable: ending or superseding a rule never changes past rows.
- Covered by `tests/test_ledger.py`, `tests/test_makerchecker.py` and `tests/test_journal.py`: precedence, temporary and scheduled rules, fallback, refunds, and maker-checker.

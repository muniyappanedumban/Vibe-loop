// UTRs payers sent for payments to our own UPI ID (GET /admin/money/utr-checks): which number staff have found in the bank. Pure, tested in test/utrModel.test.ts.
export type Utr = { /** who sent it */ payerName?: string; payerHandle?: string; to?: string | null; orderId: string; utr: string; amount: number; kind: string; at: number; /** sent before and not found then, the oldest first */ before?: { utr: string }[]; /** the one a bank statement has shown with this amount */ inBank?: string | null };
/** Every number this payer sent, the newest first. */
export const numbers = (u: Utr): string[] => [u.utr, ...(u.before ?? []).map(b => b.utr).reverse()];
/** The number that is chosen when the list opens: the one the bank shows, else the newest. */
export const firstPick = (u: Utr): string => u.inBank && numbers(u).includes(u.inBank) ? u.inBank : u.utr;
export type Imported = { rows: number; matched: string[]; amountDifferent: number; duplicates: number; noOrder: number; alreadyPaid: number; foundLater?: number };
/** What one bank statement led to, in one line; what is nought isn't said, except the paid ones. */
export const importedSay = (r: Imported): string => [`${r.rows} credits: ${r.matched.length} paid`, r.foundLater && `${r.foundLater} turned down before and now in the bank: look again below`, r.amountDifferent && `${r.amountDifferent} with another amount`, r.duplicates && `${r.duplicates} seen twice`, r.alreadyPaid && `${r.alreadyPaid} already paid`, r.noOrder && `${r.noOrder} without a payment here`].filter(Boolean).join(', ') + '.';

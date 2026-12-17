// Payments are seen only where the admin switched them on (owner 17 Dec, REST_23 Z2): /app-config says which kinds, "pay": {"shown": [...]}. Nothing said, or a kind that
// isn't in the list, means not shown; the server refuses by itself too. Not for receipts, invoices, refunds, what is paid already, or a payment under way.
export type PayKind = 'subscription' | 'ad_topup' | 'service';
export const payShown = (cfg: unknown, kind: PayKind): boolean => {
  const s = (cfg as { pay?: { shown?: unknown } } | null | undefined)?.pay?.shown; return Array.isArray(s) && s.includes(kind);
};

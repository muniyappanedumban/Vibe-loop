// Agreements (server: backend/app/shop_agreements.py). Which state the page speaks of; no words here.
export type Agreement = { id: string; kind: string; kindName: string; title: string; name: string; party: 'store' | 'driver' | 'partner'; version: number; state: 'sent' | 'accepted' | 'refused' | 'replaced' | 'over'; from: number | null; until: number | null; acceptedAt: number | null; soon: boolean; at: number };
export type AgreementFull = Agreement & { words: string; file: 'pdf' | 'png' | 'jpg' | null; where: string; seen: string; canAnswer: boolean };
export type AgreementNow = 'ask' | 'yes' | 'later' | 'soon' | 'no' | 'newer' | 'over';

export function agreementNow(a: Agreement, now: number): AgreementNow {
  if (a.state === 'refused') return 'no';
  if (a.state === 'replaced') return 'newer';
  if (a.state === 'over' || (a.until ?? Infinity) <= now) return 'over';
  if (a.state === 'sent') return 'ask';
  return (a.from ?? 0) > now ? 'later' : a.soon ? 'soon' : 'yes';
}
export const waitsForMe = (a: Agreement): boolean => a.state === 'sent';
/** `until` is the first moment after the last day; people read the last day itself. */
export const agreementDays = (a: Agreement): { from: number | null; last: number | null } => ({ from: a.from, last: a.until ? a.until - 1 : null });

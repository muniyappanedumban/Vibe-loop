// Joining fee (owner 17 Dec, REST_23 Z; contract .coord/JOIN_API.md; server join_fee.py). The server alone says whether an account is
// open: nothing here decides that something is paid, and there is no list here of what stays free while an account waits.
export type JoinPay = { orderId: string; status: 'created' | 'unknown' | 'failed' | 'expired' | 'paid' | 'refunded'; payUrl: string; at: number; testMode?: boolean; /** what became of it so far (paySay.ts) */ phase?: string; /** when this payment page closes */ until?: number | null };
export type JoinText = { slug: string; title: string; version: number; accepted: boolean };
export type Join = { state: 'open' | 'wait' | 'stopped'; why?: string | null; kind: 'join' | 'second'; need: null | 'birthDate' | 'idProof' | 'place' | 'parentConsent' | 'placeCheck'; /** what need 'place' asks for */ placeFields?: ('state' | 'district' | 'city' | 'pin')[];
  fee: null | { amount: number; gst: number | null; gstPercent: number | null; currency: string; place: string | null; canSayPlace: boolean };
  /** the admin's refund rule, shown before paying; null = the refund policy alone says it */ refund?: null | { days: number; percent: number; reasons?: string };
  pay: null | JoinPay; texts?: JoinText[]; coupons?: boolean; paid: null | { amount: number; orderId: string; at: number } };
export type Access = { account: Join; verified: boolean; plan: { name: string; until: number | null } | null; editions: { name?: string; kind?: string; until?: number | null }[]; closed: { what: string; why: string; words: string; open: string }[] };

export type JoinStep = 'home' | 'stopped' | 'birth' | 'id' | 'parent' | 'check' | 'place' | 'pay' | 'waiting' | 'failed' | 'done';
/** mine: the order this phone opened the payment page for. again: the person chose to try again. place: the place was said or skipped just now. */
export function joinStep(j: Join, mine: string | null, again = false, place = false): JoinStep {
  if (j.state === 'stopped') return 'stopped';
  if (j.state === 'open') return j.paid && mine === j.paid.orderId ? 'done' : 'home';      // "Welcome" only on the phone that paid, once
  if (j.need === 'birthDate') return 'birth'; if (j.need === 'idProof') return 'id'; if (j.need === 'place') return 'place'; if (j.need === 'parentConsent') return 'parent'; if (j.need === 'placeCheck') return 'check';
  const p = j.pay?.status;
  if (!again && (p === 'created' || p === 'unknown')) return 'waiting';
  if (!again && (p === 'failed' || p === 'expired')) return 'failed';
  if (j.fee?.canSayPlace && !j.fee.place && !place) return 'place';
  return 'pay';
}
/** What is left of the open payment page, as 12:05. Null when the server gave no time; '0:00' when it is over. */
export function timeLeft(until: number | null | undefined, now: number): string | null {
  if (!until) return null; const s = Math.max(0, Math.round((until - now) / 1000)); if (s >= 3600) return `${Math.floor(s / 3600)} h ${Math.floor(s % 3600 / 60)} min`; return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
/** The fields of the place step: what has to be filled in, and whether it is. Without a list the state is enough. */
export const placeReady = (need: readonly string[] | undefined, v: { state: string | null; district: string; city: string; pin: string }) => (need?.length ? need : ['state']).every(f => (f === 'pin' ? /^\d{6}$/.test(v.pin) : f === 'state' ? !!v.state : ((v as any)[f] ?? '').trim().length > 1));
export const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
/** Every text has to be ticked or already accepted before the pay button works. */
export const textsDone = (texts: JoinText[] | undefined, ticked: Record<string, boolean>) => (texts ?? []).every(t => t.accepted || ticked[`${t.slug}@${t.version}`]);
/** Asked for after sign-up only where one of the two switches is on; elsewhere the server's 403 join_fee opens the step. */
export const joinOn = (f: Record<string, unknown> | undefined) => f?.joinFee === true || f?.joinSecond === true;
/** Is there anything to say about this account? An old account where nothing is closed sees its payments page as before. */
export const accessWorth = (a: Access) => a.account.state !== 'open' || !!a.account.paid || a.closed.length > 0;

/* Payments (pages/Payments.tsx): the plain rules, without the screen. */
export const VPA = /^[a-zA-Z0-9.\-_]{2,256}@[a-zA-Z]{2,64}$/;
/** What is wrong with a typed UPI ID, in plain words; '' when it can be used or nothing is typed yet. */
export const upiFault = (v: string): string => {
  const x = v.trim();
  if (!x || VPA.test(x)) return '';
  if (!x.includes('@')) return /^\d{10}$/.test(x) ? 'That is a phone number. A UPI ID also has @ and the bank, for example 9876543210@upi' : 'A UPI ID has an @, for example name@bank';
  if (/\.(com|in|net|org)$/i.test(x)) return 'That looks like an e-mail address. A UPI ID ends with a bank name, for example name@bank';
  return 'Use letters, numbers, dots or dashes, then @ and the bank name';
};
/** Only the kinds whose way changed: ticked = the company UPI ID, unticked = back to the gateway. A kind paid to the seller stays as it is until it is ticked. */
export const changedModes = (kinds: { kind: string; mode: string }[], picked: Set<string>): Record<string, string> =>
  Object.fromEntries(kinds.filter(k => picked.has(k.kind) !== (k.mode === 'direct')).map(k => [k.kind, picked.has(k.kind) ? 'direct' : 'gateway']));

/** Rupees as typed -> paise; null when it isn't an amount from ₹1 to ₹10,00,000. */
export const toPaise = (v: string): number | null => { const x = v.trim().replace(/^₹\s*/, '').replace(/,/g, ''); if (!/^\d{1,7}(\.\d{1,2})?$/.test(x)) return null; const p = Math.round(Number(x) * 100); return p >= 100 && p <= 100_000_000 ? p : null; };

export type Methods = { upi: { enabled: boolean; intent: boolean; collect: boolean; qr: boolean; maxPerTxn: number }; card: boolean; cardTypes: { debit: boolean; credit: boolean }; netbanking: boolean; wallet: boolean; minOrder: number; maxOf: Record<'card' | 'netbanking' | 'wallet', number>; unreadable?: boolean };
export type Way = 'intent' | 'qr' | 'collect' | 'debit' | 'credit' | 'netbanking' | 'wallet';
export const WAYS: { key: Way; name: string; note: string }[] = [
  { key: 'intent', name: 'UPI apps', note: 'Opens Google Pay, PhonePe, Paytm or any UPI app with the amount filled in.' }, { key: 'qr', name: 'QR code', note: 'Shows a code to scan with another phone.' }, { key: 'collect', name: 'Typed UPI ID', note: 'The person types their UPI ID and accepts in their UPI app.' },
  { key: 'debit', name: 'Debit card', note: 'Visa, Mastercard, RuPay debit cards.' }, { key: 'credit', name: 'Credit card', note: 'Visa, Mastercard, RuPay credit cards.' }, { key: 'netbanking', name: 'Net banking', note: 'The person signs in to their bank and pays there.' }, { key: 'wallet', name: 'Wallets', note: 'Money kept in a wallet app, such as Paytm Wallet.' }];
export const wayOn = (m: Methods, w: Way): boolean => w === 'intent' || w === 'qr' || w === 'collect' ? m.upi.enabled && m.upi[w] : w === 'debit' || w === 'credit' ? m.card && m.cardTypes[w] : m[w];
/** What to send to turn one way over. The last UPI way off = UPI off, the last kind of card off = cards off; the first one on opens only itself. */
export function flipWay(m: Methods, w: Way): object {
  const on = !wayOn(m, w);
  if (w === 'intent' || w === 'qr' || w === 'collect') { const f = { intent: wayOn(m, 'intent'), qr: wayOn(m, 'qr'), collect: wayOn(m, 'collect'), [w]: on }, any = f.intent || f.qr || f.collect; return { upi: any ? { ...f, enabled: true } : { enabled: false } }; }
  if (w === 'debit' || w === 'credit') { const c = { debit: wayOn(m, 'debit'), credit: wayOn(m, 'credit'), [w]: on }; return { card: c.debit || c.credit, cardTypes: c }; }
  return { [w]: on };
}

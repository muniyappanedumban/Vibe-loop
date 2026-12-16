// Sending by courier or post: the rules of the screen, no phone (test/shopSend.test.ts). The server has the same rules and the last word (shop_send.py).
export type Company = { id: string; name: string; form: string | null; days: [number, number] };
export type Send = { id: string; state: string; store: string; sendBy: number | null; sentAt: number | null; company: string | null; number: string | null; page: string | null; days: [number, number] | null; from: number | null; until: number | null; day: number | null; late: boolean;
  step: { text: string; place: string | null; at: number } | null; ticket: boolean; choice: 'wait' | 'money' | 'person' | null; canChoose: boolean; canGot: boolean; slip: string | null; companies?: Company[]; canSend?: boolean; storeId?: string };
/** RAJI's reading of a slip (shop_reading.py): follows true = with it the parcel can be found, false = only proof of paying, null = the paper doesn't say. */
export type Found = { number: string; kind: string; follows: boolean | null };
export type Counter = { name: string; pin: string; lat: number; lng: number; metres: number };

export const clean = (n: string) => n.replace(/\s/g, '').toUpperCase();
/** The same signs as the admin's list: A a letter, 9 a digit, * either one. No form: 4 to 40 letters, digits and dashes. */
export function fits(form: string | null, number: string): boolean {
  const n = clean(number); if (!/^[A-Z0-9-]{4,40}$/.test(n)) return false; if (!form) return true;
  return n.length === form.length && [...form].every((f, i) => (f === 'A' ? /[A-Z]/ : f === '9' ? /\d/ : f === '*' ? /[A-Z0-9]/ : /-/).test(n[i]));
}
export const aboutDays = (d: [number, number]) => (d[0] === d[1] ? (d[1] === 1 ? '1 day' : `${d[1]} days`) : `${d[0]} to ${d[1]} days`);
/** What stops "Sent", or null. A photo or the number is enough. */
export const stops = (c: Company | undefined, number: string, photo: boolean): 'company' | 'slip' | 'form' | null => (!c ? 'company' : !clean(number) ? (photo ? null : 'slip') : fits(c.form, number) ? null : 'form');
/** Only what can follow the parcel is offered; a receipt or a payment number is named as that. */
export const choices = (l: Found[]) => l.filter(x => x.follows !== false);
export const proofs = (l: Found[]) => l.filter(x => x.follows === false).map(x => x.number);

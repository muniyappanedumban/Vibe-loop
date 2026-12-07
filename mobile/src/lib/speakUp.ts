/** A Speak Up report carries an id made here, the same one as long as it is the same report: sent again after a lost answer it opens no second ticket (POST /speakup {id}).
 *  Kept in memory only, and per account. No phone, no network (test/speakUp.test.ts). */
type Call = (m: string, p: string, b: object) => Promise<any>;
const made = new Map<string, string>(); const running = new Map<string, Promise<any>>();
const part = () => Math.random().toString(36).slice(2, 12);
const newId = () => `su_${(part() + part() + part()).slice(0, 28).padEnd(12, '0')}`;
export function speakUp(call: Call, who: string | null, body: object): Promise<any> {
  const k = JSON.stringify([who, body]); const now = running.get(k); if (now) return now;   // a second tap
  const id = made.get(k) ?? newId(); made.set(k, id); if (made.size > 20) made.delete(made.keys().next().value as string);
  const p = call('POST', '/speakup', { ...body, id }).then(r => { made.delete(k); return r; }, e => { if (e?.status >= 400 && e.status < 500) made.delete(k); throw e; }).finally(() => running.delete(k));
  running.set(k, p); return p;
}

/* UX 45: the question of saveDoor.ts in the admin's own window. One window at most (owner, 27 Dec): one Yes for a switch about money, rights or protection, the typed word only for
   real payments and payouts for everyone, and "Why?" for money settings, keys and staff rights. The server's own checks stay. Mounted once, beside AskWindow. */
import { useEffect } from 'react';
import { setWhyHandler, type WhyNeed } from './api';
import { ask, sure, typed } from './Ask';
import { switchName } from './plainWords';

async function question(n: WhyNeed): Promise<string | null> {
  const lines = n.changes.slice(0, 8).map(c => `${c.path}: ${c.a} → ${c.b}`); if (n.changes.length > 8) lines.push(`And ${n.changes.length - 8} more.`);
  const what = lines.length ? lines.join('\n') + '\n' : '';
  if (n.high.length) {
    const master = n.high.some(k => k.includes(' ') || k === 'Payments'), line = `${what}${n.word === 'SAVE' ? 'Save' : `Turn ${n.word}`}: ${n.high.map(k => (k.includes(' ') || k === 'Payments' ? k : switchName(k))).join(', ')}. This touches money, rights or what protects people.`;
    return await (master ? typed(line, n.word) : sure(line)) ? (n.why ? `Confirmed in the admin: ${n.word === 'SAVE' ? 'save' : `turn ${n.word}`}` : '') : null;
  }
  if (!n.why) return '';
  for (let short = ''; ;) {
    const r = await ask(`${what}Why? This touches money, keys or staff rights, so the reason is kept in the history (5 characters or more).`, short);
    if (r === null) return null;
    if (r.trim().length >= 5) return r.trim();
    short = r;      // too short: the same question again, with what was typed
  }
}
export function WhyDoor() { useEffect(() => { setWhyHandler(question); return () => setWhyHandler(null); }, []); return null; }

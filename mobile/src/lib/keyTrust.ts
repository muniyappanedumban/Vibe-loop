/** Whose keys may a message be sealed to, and whose may it be read with? (posted documents, F8). The first keys seen of somebody are accepted; every later one is NOT, until
 *  the person has looked at it. Neither sending nor reading accepts a key. My own other devices follow the same rule: a server that adds a "device" of mine would read along.
 *  Pure: storage and network are passed in (test/keyTrust.test.ts). */
export type Pins = { keys: string[] } | null;   // null: nobody seen yet
export const KEY_LEN = 44;
const isKey = (k: unknown): k is string => typeof k === 'string' && /^[A-Za-z0-9+/]{43}=$/.test(k);
export const cleanKeys = (list: unknown): string[] => (Array.isArray(list) ? [...new Set(list.filter(isKey))] : []);
/** What is stored. Older versions stored a plain list. 'damaged' is not "nobody seen": it must never make a new key the first one. */
export function readPins(text: string | null): Pins | 'damaged' { if (text === null) return null; try { const v = JSON.parse(text); const l = Array.isArray(v) ? v : v?.keys; if (!Array.isArray(l) || !l.every(isKey)) return 'damaged'; return { keys: [...new Set(l as string[])] }; } catch { return 'damaged'; } }
export const writePins = (p: { keys: string[] }): string => JSON.stringify(p.keys);   // the older form, so an older version of the app can read it too
export type Check = { ok: string[]; fresh: string[]; first: boolean };
/** ok: may be used. fresh: published, not accepted. first: nothing was known, and all of them may be used (and are to be stored). mine: a key that is ours by itself. */
export function check(pins: Pins | 'damaged', published: string[], mine?: string): Check {
  const keys = cleanKeys(published);
  if (pins === null) { if (mine === undefined) return { ok: keys, fresh: [], first: keys.length > 0 }; const others = keys.filter(k => k !== mine); return { ok: [mine], fresh: others, first: false }; }
  const known = new Set(pins === 'damaged' ? [] : pins.keys); if (mine !== undefined) known.add(mine);
  return { ok: keys.filter(k => known.has(k)), fresh: keys.filter(k => !known.has(k)), first: false };
}
/** Exactly the keys that were shown are accepted: one that appeared meanwhile is asked about again. */
export const accept = (pins: Pins | 'damaged', shown: string[]): { keys: string[] } => ({ keys: [...new Set([...(pins === null || pins === 'damaged' ? [] : pins.keys), ...cleanKeys(shown)])] });
export class KeyChanged extends Error { who: 'peer' | 'me'; fresh: string[]; known: string[]; constructor(who: 'peer' | 'me', fresh: string[], known: string[]) { super(who === 'peer' ? 'Their security key has changed. Nothing was sent.' : 'A device you haven’t confirmed is signed in to your account. Nothing was sent.'); this.who = who; this.fresh = fresh; this.known = known; } }
/** The keys to seal to, or an error before anything is sealed. */
export function sealTo(peer: Check, me: Check): string[] {
  if (me.fresh.length) throw new KeyChanged('me', me.fresh, me.ok); if (peer.fresh.length) throw new KeyChanged('peer', peer.fresh, peer.ok);
  if (!peer.ok.length) throw new Error('They haven’t set up encryption yet'); return [...new Set([...me.ok, ...peer.ok])];
}
/** May a message that says it was sealed with this key be opened and shown as theirs? */
export const readable = (pins: Pins | 'damaged', published: string[], sender: string): 'yes' | 'changed' | 'no' => { if (!isKey(sender)) return 'no'; if (pins === null) return cleanKeys(published).includes(sender) ? 'yes' : 'no'; if (pins !== 'damaged' && pins.keys.includes(sender)) return 'yes'; return cleanKeys(published).includes(sender) ? 'changed' : 'no'; };
export const CHANGED_TEXT = 'This message came with a security key you haven’t confirmed yet.';
/** A box per key; more devices than the message may carry is an error, never a device left out without a word. */
export const MAX_BOXES = 10;
export const fits = (keys: string[]): string[] => { if (keys.length > MAX_BOXES) throw new Error(`Too many devices (${keys.length}). Sign out of some and try again. Nothing was sent.`); return keys; };
/** 60 digits both people can read to each other: the same on both phones, whoever compares; it covers every key of both. */
export function safetyNumber(hash: (m: Uint8Array) => Uint8Array, a: string[], b: string[]): string {
  const side = (k: string[]) => [...k].sort().join(','); const [x, y] = [side(a), side(b)].sort(); const t = `vibeloop-safety-1|${x}|${y}`; const m = new Uint8Array(t.length); for (let i = 0; i < t.length; i++) m[i] = t.charCodeAt(i);
  let h: Uint8Array = m; for (let i = 0; i < 1000; i++) h = hash(h); let out = ''; for (let i = 0; i < 12; i++) { const n = ((h[i * 5] * 2 ** 32 + h[i * 5 + 1] * 2 ** 24 + h[i * 5 + 2] * 2 ** 16 + h[i * 5 + 3] * 2 ** 8 + h[i * 5 + 4]) % 100_000); out += (i ? ' ' : '') + String(n).padStart(5, '0'); } return out;
}

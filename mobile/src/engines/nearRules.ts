// Nearby chat without internet (features.nearbyMesh): what stands in the code one phone shows another, and how a message hops from phone to phone. Pure, no phone and no network here; tested in test/near.test.ts.
export type Way = 'o' | 'a';   // the first code (offer), the answer to it
/** Only addresses inside a house or a hotspot: a code can never make a phone call out to the internet, and never tells anybody a public address. */
const HOME = /^(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01])|169\.254)(\.\d{1,3}){2}$/, MASK = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\.local$/i;
const place = (h: string) => MASK.test(h) || (HOME.test(h) && h.split('.').length === 4 && h.split('.').every(n => +n < 256)), port = (p: string) => /^\d{1,5}$/.test(p) && +p > 0 && +p < 65536;
const HEAD = 'LVN1', NAME = /^[A-Za-z0-9+/]{4,32}$/, PASS = /^[A-Za-z0-9+/]{22,64}$/, HEX = /^[0-9A-F]{64}$/, line = (sdp: string, k: string) => sdp.match(new RegExp(`^a=${k}:(.*)$`, 'm'))?.[1]?.trim() ?? '';
/** What the other phone must know, as a short text for a QR code; null when this phone has no address in a Wi-Fi or hotspot. */
export function pack(way: Way, sdp: string): string | null {
  const seen = new Set<string>(); for (const m of sdp.matchAll(/^a=candidate:\S+ 1 udp \d+ (\S+) (\d+) typ host/gim)) if (place(m[1]!) && port(m[2]!)) seen.add(`${m[1]}:${m[2]}`);
  const u = line(sdp, 'ice-ufrag'), p = line(sdp, 'ice-pwd'), f = line(sdp, 'fingerprint').replace(/^sha-256 /i, '').replace(/:/g, '').toUpperCase(); return seen.size && NAME.test(u) && PASS.test(p) && HEX.test(f) ? [HEAD, way, u, p, f, [...seen].slice(0, 4).join(',')].join('_') : null;
}
/** The full description made again from the code. Every part is checked first, so nothing else can be slipped in. */
export function unpack(code: string): { way: Way; sdp: string } | null {
  const c = code.trim().split('_'); if (c.length !== 6 || c[0] !== HEAD || (c[1] !== 'o' && c[1] !== 'a')) return null; const [, way, u, p, f, a] = c as [string, Way, string, string, string, string], list = a.split(',').map(x => x.split(':'));
  if (!NAME.test(u) || !PASS.test(p) || !HEX.test(f) || !list.length || list.length > 4 || list.some(x => x.length !== 2 || !place(x[0]!) || !port(x[1]!))) return null;
  return { way, sdp: ['v=0', 'o=- 1 2 IN IP4 127.0.0.1', 's=-', 't=0 0', 'a=group:BUNDLE 0', 'm=application 9 UDP/DTLS/SCTP webrtc-datachannel', 'c=IN IP4 0.0.0.0', ...list.map((x, i) => `a=candidate:${i + 1} 1 udp ${2122260223 - i * 256} ${x[0]} ${x[1]} typ host generation 0`),
    `a=ice-ufrag:${u}`, `a=ice-pwd:${p}`, `a=fingerprint:sha-256 ${f.match(/../g)!.join(':')}`, `a=setup:${way === 'o' ? 'actpass' : 'active'}`, 'a=mid:0', 'a=sctp-port:5000', 'a=max-message-size:65536', ''].join('\r\n') };
}

export type Said = { id: string; name: string; at: number; text?: string; pic?: string; mine: boolean; hops: number };
type Wire = { t: 'm'; i: string; h: number; s: number; n: string; x: string } | { t: 'p'; i: string; h: number; s: number; n: string; k: number; of: number; d: string } | { t: 'n'; n: string };
export const PART = 12_000, WORDS = 1000; const FAST = 400;      // letters in one part of a picture; letters in one message; parts from one phone in ten seconds
const int = (v: unknown, a: number, b: number): v is number => typeof v === 'number' && Number.isInteger(v) && v >= a && v <= b, id = (v: unknown): v is string => typeof v === 'string' && /^[a-z0-9]{8,24}$/.test(v);
// no control letters and none that turn the reading direction round (a name could pretend to be another one)
export const plain = (v: unknown, most: number): string => (typeof v === 'string' ? v.replace(/[\u0000-\u0009\u000b-\u001f\u007f\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, '').slice(0, most).trim() : '');
export function read(raw: unknown): Wire | null {
  if (typeof raw !== 'string' || raw.length > PART + 600) return null; let m: any; try { m = JSON.parse(raw); } catch { return null; } if (!m || typeof m !== 'object') return null; const n = plain(m.n, 40).replace(/\n/g, ' '); if (!n) return null; if (m.t === 'n') return { t: 'n', n };
  if (!id(m.i) || !int(m.h, 0, 6) || !int(m.s, 0, 6)) return null; if (m.t === 'm') { const x = plain(m.x, WORDS); return x ? { t: 'm', i: m.i, h: m.h, s: m.s, n, x } : null; }
  return m.t === 'p' && int(m.of, 1, 400) && int(m.k, 0, m.of - 1) && typeof m.d === 'string' && m.d.length <= PART && /^[A-Za-z0-9+/]+={0,2}$/.test(m.d) ? { t: 'p', i: m.i, h: m.h, s: m.s, n, k: m.k, of: m.of, d: m.d } : null;
}
export type Limits = { hops: number; kb: number };
/** One phone in the circle. A message goes to every phone it is joined with, and each of them passes it on once, until it has hopped as often as allowed. */
export class Circle {
  links = new Map<string, { send: (raw: string) => void; name: string }>(); said: Said[] = []; private seen = new Set<string>(); private half = new Map<string, { parts: string[]; have: number; at: number }>(); private rate = new Map<string, number[]>();
  name: string; private most: () => Limits; private changed: () => void; private now: () => number;
  constructor(name: string, most: () => Limits, changed: () => void, now: () => number = Date.now) { this.name = name; this.most = most; this.changed = changed; this.now = now; }
  private once(k: string): boolean { if (this.seen.has(k)) return false; this.seen.add(k); if (this.seen.size > 6000) this.seen.delete(this.seen.values().next().value!); return true; }
  private out(m: Wire, but?: string) { const raw = JSON.stringify(m); for (const [k, l] of this.links) if (k !== but) try { l.send(raw); } catch { /* that phone just left */ } }
  private keep(s: Said) { this.said = [...this.said, s].slice(-300); this.changed(); }
  join(key: string, send: (raw: string) => void) { this.links.set(key, { send, name: '' }); try { send(JSON.stringify({ t: 'n', n: this.name })); } catch { /* it left again */ } this.changed(); }
  leave(key: string) { if (this.links.delete(key)) { this.rate.delete(key); this.changed(); } }
  write(text: string, i = fresh()): boolean { const x = plain(text, WORDS); if (!x || !this.links.size) return false; this.once(i); this.out({ t: 'm', i, h: this.most().hops - 1, s: 0, n: this.name, x }); this.keep({ id: i, name: this.name, at: this.now(), text: x, mine: true, hops: 0 }); return true; }
  /** `pic` is a small JPEG as base64. Too big for what is allowed: false. */
  show(pic: string, i = fresh()): boolean { if (!this.links.size || pic.length > this.most().kb * 1366) return false; const of = Math.ceil(pic.length / PART); for (let k = 0; k < of; k++) { this.once(`${i} ${k}`); this.out({ t: 'p', i, h: this.most().hops - 1, s: 0, n: this.name, k, of, d: pic.slice(k * PART, (k + 1) * PART) }); } this.once(i); this.keep({ id: i, name: this.name, at: this.now(), pic, mine: true, hops: 0 }); return true; }
  hear(key: string, raw: unknown) {
    const l = this.links.get(key); if (!l) return; const t = this.now(), r = (this.rate.get(key) ?? []).filter(x => t - x < 10_000); if (r.length >= FAST) return; r.push(t); this.rate.set(key, r); const m = read(raw); if (!m) return;
    if (m.t === 'n') { l.name = m.n; return this.changed(); } if (!this.once(m.t === 'p' ? `${m.i} ${m.k}` : m.i)) return; if (m.t === 'p' && m.of * PART > this.most().kb * 1366 + PART) return;
    if (m.h > 0) this.out({ ...m, h: Math.min(m.h, this.most().hops) - 1, s: Math.min(6, m.s + 1) }, key); if (m.t === 'm') return this.keep({ id: m.i, name: m.n, at: t, text: m.x, mine: false, hops: m.s });
    for (const [k, h] of this.half) if (t - h.at > 60_000) this.half.delete(k); const h = this.half.get(m.i) ?? { parts: Array<string>(m.of).fill(''), have: 0, at: t }; if (h.parts.length !== m.of || (!this.half.has(m.i) && this.half.size >= 6)) return; h.parts[m.k] = m.d; h.have++; h.at = t; this.half.set(m.i, h);
    if (h.have === m.of) { this.half.delete(m.i); const pic = h.parts.join(''); if (pic.startsWith('/9j/')) this.keep({ id: m.i, name: m.n, at: t, pic, mine: false, hops: m.s }); }
  }
}
const fresh = () => Array.from({ length: 16 }, () => Math.floor(Math.random() * 36).toString(36)).join('');

// Pure part of certificate pinning (tested in test/pinning.test.ts): what the server signed, and whether to believe it.
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';      // CommonJS: the default import works in node tests and in the app bundler (as cacheSealCore)
const { decodeBase64, decodeUTF8 } = naclUtil;

export type PinAnswer = { on: boolean; hosts: Record<string, string[]>; at: number; until: number; sig: string | null };
/** The same bytes the server signs: JSON with sorted keys and no spaces (json.dumps(sort_keys=True, separators=(",", ":"))). */
export function canonical(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonical).join(',')}]`;
  if (v && typeof v === 'object') return `{${Object.keys(v as object).sort().map(k => `${JSON.stringify(k)}:${canonical((v as any)[k])}`).join(',')}}`;
  return JSON.stringify(v);
}
/** Pure: is this answer signed by our key, still valid, and newer than what is kept? */
export function trusted(a: PinAnswer | null, kept: PinAnswer | null, pub: string, now = Date.now()): boolean {
  if (!a || !a.sig || !pub || typeof a.at !== 'number' || typeof a.until !== 'number' || a.until <= now) return false;
  if (kept && kept.at >= a.at) return false;
  try { return nacl.sign.detached.verify(decodeUTF8(canonical({ on: a.on, hosts: a.hosts, at: a.at, until: a.until })), decodeBase64(a.sig), decodeBase64(pub)); }
  catch { return false; }
}

// Hush chat backup to the user's own phone or cloud drive (EM-12-060). Owner decision 28 Nov 2026: the backup is a file
// locked with the user's own passphrase and kept where the user chooses; VibeLoop never holds the file or the key.
//
// What is in it: the text of your 1:1 and group chats as this phone shows them (end-to-end encrypted texts are decrypted
// on this phone first), with who sent what and when. Photos, videos and voice notes are listed by name only.
// Lock: PBKDF2-HMAC-SHA512, 210,000 rounds (OWASP 2023 figure for SHA-512; Argon2id isn't available in this build),
// random 16-byte salt → 32-byte key → NaCl secretbox (XSalsa20-Poly1305). Passphrase: at least 10 characters.
// Opening refuses round counts outside MIN_ROUNDS..MAX_ROUNDS, so a crafted file can't freeze the phone.
// Lose the passphrase and the file can't be opened — by anyone, including us.
import nacl from 'tweetnacl';
import { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } from 'tweetnacl-util';
import { call } from '../lib/api';
import { decrypt } from './e2ee';
import type { Conv, Msg } from './useChat';

export const ROUNDS = 210_000;
export const MIN_ROUNDS = 120_000;   // v1 files (made before 28 Nov review) used 120k and still open
export const MAX_ROUNDS = 1_000_000;
export const MIN_PASS = 10;
const BLOCK = 128;

function hmac(key: Uint8Array, msg: Uint8Array): Uint8Array {
  let k = key.length > BLOCK ? nacl.hash(key) : key;
  const pad = new Uint8Array(BLOCK); pad.set(k);
  const ipad = pad.map(b => b ^ 0x36), opad = pad.map(b => b ^ 0x5c);
  const inner = new Uint8Array(BLOCK + msg.length); inner.set(ipad); inner.set(msg, BLOCK);
  const ih = nacl.hash(inner); const outer = new Uint8Array(BLOCK + ih.length); outer.set(opad); outer.set(ih, BLOCK);
  return nacl.hash(outer);
}
/** PBKDF2-HMAC-SHA512, first 32 bytes (one block is enough for a 32-byte key). */
/** Yields to the UI every few thousand rounds so the screen stays responsive (no worker threads in this RN build). */
export async function deriveKey(pass: string, salt: Uint8Array, rounds = ROUNDS): Promise<Uint8Array> {
  const p = decodeUTF8(pass); const s1 = new Uint8Array(salt.length + 4); s1.set(salt); s1[salt.length + 3] = 1;
  let u = hmac(p, s1); const t = u.slice();
  for (let i = 1; i < rounds; i++) {
    u = hmac(p, u); for (let j = 0; j < t.length; j++) t[j] ^= u[j];
    if (i % 4000 === 0) await new Promise(r => setTimeout(r, 0));
  }
  return t.slice(0, 32);
}

export type BackupConv = { id: string; title: string; group: boolean; messages: { from: string; at: number; kind: string; text: string }[] };
export type Backup = { app: 'vibeloop-hush'; v: 1; madeAt: number; convs: BackupConv[] };

/** Locks any small file with a passphrase; `format` names the kind of file. */
export async function lockFile(format: string, data: unknown, pass: string): Promise<string> {
  if (pass.length < MIN_PASS) throw new Error(`Use a passphrase of at least ${MIN_PASS} characters`);
  const salt = nacl.randomBytes(16), nonce = nacl.randomBytes(24), key = await deriveKey(pass, salt);
  const box = nacl.secretbox(decodeUTF8(JSON.stringify(data)), nonce, key);
  return JSON.stringify({ format, v: 1, kdf: { alg: 'pbkdf2-sha512', rounds: ROUNDS, salt: encodeBase64(salt) }, nonce: encodeBase64(nonce), box: encodeBase64(box) });
}
export async function lock(data: Backup, pass: string): Promise<string> { return lockFile('vibeloop-hush-backup', data, pass); }
export async function unlock(file: string, pass: string): Promise<Backup> { return unlockFile('vibeloop-hush-backup', 'This is not a Hush backup file', file, pass); }
export async function unlockFile(format: string, notThis: string, file: string, pass: string): Promise<any> {
  let f: any; try { f = JSON.parse(file); } catch { throw new Error(notThis); }
  if (f?.format !== format || f.v !== 1) throw new Error(notThis);
  const rounds = Number(f.kdf?.rounds);
  if (f.kdf?.alg !== 'pbkdf2-sha512' || !Number.isInteger(rounds) || rounds < MIN_ROUNDS || rounds > MAX_ROUNDS) throw new Error('This backup file uses settings this app won\'t open');
  const key = await deriveKey(pass, decodeBase64(f.kdf.salt), rounds);
  const open = nacl.secretbox.open(decodeBase64(f.box), decodeBase64(f.nonce), key);
  if (!open) throw new Error('Wrong passphrase, or the file was changed');
  return JSON.parse(encodeUTF8(open));
}

const textOf = (m: Msg & { plain?: string | null; attachment?: any; enc?: any }, plain: string | null) =>
  m.deleted ? '(deleted)' : plain ?? (m.enc ? '(could not decrypt on this phone)' : m.kind === 'file' || m.kind === 'voice' ? `[${m.kind === 'voice' ? 'voice note' : 'file'}${m.attachment?.name ? ': ' + m.attachment.name : ''}]` : m.text ?? '');

/** Collect every chat this account can read. Snaps / view-once are never included. */
export async function collect(convs: Conv[], onProgress?: (done: number, total: number) => void, get: (path: string) => Promise<any[]> = p => call<any[]>('GET', p)): Promise<Backup> {
  const out: BackupConv[] = [];
  for (let i = 0; i < convs.length; i++) {
    const c: any = convs[i]; onProgress?.(i, convs.length);
    // Every message, not just the newest page: walk back with before=<oldest at>&beforeId=<its id> (exact paging, even
    // when many messages share one millisecond). Stop on a short page or one that adds nothing new.
    const seen = new Set<string>(); let msgs: any[] = []; let cur: { at: number; id: string } | undefined; let failed = false;
    for (let guard = 0; guard < 5000; guard++) {
      let page: any[];
      try { page = await get(`/conv/${c.id}/messages?limit=100${cur ? `&before=${cur.at}&beforeId=${encodeURIComponent(cur.id)}` : ''}`); } catch { failed = true; break; }
      const fresh = page.filter(m => !seen.has(m.id)); fresh.forEach(m => seen.add(m.id));
      if (!fresh.length) break;
      msgs = [...fresh, ...msgs]; cur = { at: page[0].at, id: page[0].id };   // page is oldest-first
      if (page.length < 100) break;
    }
    if (failed && !msgs.length) continue;
    const peer = !c.group ? c.members?.[0]?.id : null;
    const rows = [];
    for (const m of msgs) {
      if (m.kind === 'snap' || m.kind === 'viewonce') continue;
      const plain = m.enc && peer ? await decrypt(m.enc, peer, m.from === 'me').catch(() => null) : null;
      rows.push({ from: m.from === 'me' ? 'me' : (c.members?.find((x: any) => x.id === m.from)?.name ?? m.from), at: m.at, kind: m.kind, text: textOf(m, plain) });
    }
    out.push({ id: c.id, title: c.title ?? c.members?.[0]?.name ?? 'Chat', group: !!c.group, messages: rows });
  }
  onProgress?.(convs.length, convs.length);
  return { app: 'vibeloop-hush', v: 1, madeAt: Date.now(), convs: out };
}

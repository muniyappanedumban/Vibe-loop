// Hush chat backup to the user's own phone or cloud drive (EM-12-060). Owner decision 28 Nov 2026: the backup is a file
// locked with the user's own passphrase and kept where the user chooses; VibeLoop never holds the file or the key.
//
// What is in it: the text of your 1:1 and group chats as this phone shows them (end-to-end encrypted texts are decrypted
// on this phone first), with who sent what and when. Photos, videos and voice notes are listed by name only.
// Lock: PBKDF2-HMAC-SHA512 (120k rounds — a few seconds on a phone, random 16-byte salt) → 32-byte key → NaCl secretbox (XSalsa20-Poly1305).
// Lose the passphrase and the file can't be opened — by anyone, including us.
import nacl from 'tweetnacl';
import { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } from 'tweetnacl-util';
import { call } from '../lib/api';
import { decrypt } from './e2ee';
import type { Conv, Msg } from './useChat';

export const ROUNDS = 120_000;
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
export function deriveKey(pass: string, salt: Uint8Array, rounds = ROUNDS): Uint8Array {
  const p = decodeUTF8(pass); const s1 = new Uint8Array(salt.length + 4); s1.set(salt); s1[salt.length + 3] = 1;
  let u = hmac(p, s1); const t = u.slice();
  for (let i = 1; i < rounds; i++) { u = hmac(p, u); for (let j = 0; j < t.length; j++) t[j] ^= u[j]; }
  return t.slice(0, 32);
}

export type BackupConv = { id: string; title: string; group: boolean; messages: { from: string; at: number; kind: string; text: string }[] };
export type Backup = { app: 'vibeloop-hush'; v: 1; madeAt: number; convs: BackupConv[] };

export function lock(data: Backup, pass: string): string {
  const salt = nacl.randomBytes(16), nonce = nacl.randomBytes(24), key = deriveKey(pass, salt);
  const box = nacl.secretbox(decodeUTF8(JSON.stringify(data)), nonce, key);
  return JSON.stringify({ format: 'vibeloop-hush-backup', v: 1, kdf: { alg: 'pbkdf2-sha512', rounds: ROUNDS, salt: encodeBase64(salt) }, nonce: encodeBase64(nonce), box: encodeBase64(box) });
}
export function unlock(file: string, pass: string): Backup {
  let f: any; try { f = JSON.parse(file); } catch { throw new Error('This is not a Hush backup file'); }
  if (f?.format !== 'vibeloop-hush-backup' || f.v !== 1) throw new Error('This is not a Hush backup file');
  const key = deriveKey(pass, decodeBase64(f.kdf.salt), Number(f.kdf.rounds) || ROUNDS);
  const open = nacl.secretbox.open(decodeBase64(f.box), decodeBase64(f.nonce), key);
  if (!open) throw new Error('Wrong passphrase, or the file was changed');
  return JSON.parse(encodeUTF8(open));
}

const textOf = (m: Msg & { plain?: string | null; attachment?: any; enc?: any }, plain: string | null) =>
  m.deleted ? '(deleted)' : plain ?? (m.enc ? '(could not decrypt on this phone)' : m.kind === 'file' || m.kind === 'voice' ? `[${m.kind === 'voice' ? 'voice note' : 'file'}${m.attachment?.name ? ': ' + m.attachment.name : ''}]` : m.text ?? '');

/** Collect every chat this account can read. Snaps / view-once are never included. */
export async function collect(convs: Conv[], onProgress?: (done: number, total: number) => void): Promise<Backup> {
  const out: BackupConv[] = [];
  for (let i = 0; i < convs.length; i++) {
    const c: any = convs[i]; onProgress?.(i, convs.length);
    let msgs: any[] = [];
    try { msgs = await call<any[]>('GET', `/conv/${c.id}/messages`); } catch { continue; }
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

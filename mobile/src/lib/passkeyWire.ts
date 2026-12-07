/** Passkeys in the browser (server: passkeys.py). Pure: the texts the server speaks (base64url without padding) to and from what the browser wants. */
const ABC = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
export function toText(buf: ArrayBuffer | Uint8Array): string {
  const b = buf instanceof Uint8Array ? buf : new Uint8Array(buf); let out = '';
  for (let i = 0; i < b.length; i += 3) {
    const n = (b[i] << 16) | ((b[i + 1] ?? 0) << 8) | (b[i + 2] ?? 0); const left = b.length - i;
    out += ABC[n >> 18] + ABC[(n >> 12) & 63] + (left > 1 ? ABC[(n >> 6) & 63] : '') + (left > 2 ? ABC[n & 63] : '');
  }
  return out;
}
export function toBytes(text: string): Uint8Array<ArrayBuffer> {
  const out = new Uint8Array(Math.floor((text.length * 3) / 4)); let n = 0, bits = 0, at = 0;
  for (const c of text) { const v = ABC.indexOf(c); if (v < 0) throw new Error('Not base64url'); n = ((n << 6) | v) & 0xffffff; bits += 6; if (bits >= 8) { bits -= 8; out[at++] = (n >> bits) & 255; } }
  return out;
}
/** For navigator.credentials.create */
export const addOptions = (o: any) => ({ publicKey: { ...o, challenge: toBytes(o.challenge), user: { ...o.user, id: toBytes(o.user.id) }, excludeCredentials: (o.excludeCredentials ?? []).map((k: any) => ({ ...k, id: toBytes(k.id) })) } });
export const added = (name: string, c: any) => ({ name: name.trim() || 'Passkey', clientDataJSON: toText(c.response.clientDataJSON), attestationObject: toText(c.response.attestationObject) });
/** For navigator.credentials.get */
export const useOptions = (o: any) => ({ publicKey: { ...o, challenge: toBytes(o.challenge), allowCredentials: (o.allowCredentials ?? []).map((k: any) => ({ ...k, id: toBytes(k.id) })) } });
export const used = (c: any) => ({ id: toText(c.rawId), userHandle: c.response.userHandle ? toText(c.response.userHandle) : '', clientDataJSON: toText(c.response.clientDataJSON), authenticatorData: toText(c.response.authenticatorData), signature: toText(c.response.signature) });
/** What to tell the person; null = they closed the browser's own window, which needs no message. */
export function passkeyError(e: any): string | null {
  if (e?.name === 'NotAllowedError' || e?.name === 'AbortError') return null;
  if (e?.name === 'InvalidStateError') return 'This device already has a passkey for your account.';
  if (e?.name === 'SecurityError') return "Passkeys don't work on this web address.";
  return e?.message || "That didn't work. Try again.";
}

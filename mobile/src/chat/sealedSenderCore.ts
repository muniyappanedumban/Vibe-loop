// L1514 sealed sender (features.sealedSender, OFF): the pure part, no React Native. See backend/app/sealed_sender.py.
// The envelope is sealed to the recipient's device key with a ONE-TIME key, so nothing outside it names the sender.
// Inside: the server's certificate for the sender and the normal sealed message (Enc), whose senderKey must be the certified key.
import nacl from 'tweetnacl';
import naclUtil from 'tweetnacl-util';   // CommonJS: the default import works in the app and in node tests
const { encodeBase64, decodeBase64, encodeUTF8, decodeUTF8 } = naclUtil;

export type Cert = { sender: string; key: string; exp: number };
export type Inner = { v: 1; cert: string; sig: string; enc: { senderKey: string; [k: string]: any } };

/** one-time public key (32) | nonce (24) | box */
export function sealEnvelope(recipientPk: Uint8Array, inner: Inner): string {
  const eph = nacl.box.keyPair(), nonce = nacl.randomBytes(nacl.box.nonceLength);
  const box = nacl.box(decodeUTF8(JSON.stringify(inner)), nonce, recipientPk, eph.secretKey);
  const out = new Uint8Array(32 + 24 + box.length); out.set(eph.publicKey); out.set(nonce, 32); out.set(box, 56);
  return encodeBase64(out);
}

/** The certificate, if the server signed it, it hasn't expired, and it certifies the key that sealed the message inside. */
export function checkCert(serverPk: string, inner: Inner, nowSec: number): Cert | null {
  try {
    const raw = decodeBase64(inner.cert);
    if (!nacl.sign.detached.verify(raw, decodeBase64(inner.sig), decodeBase64(serverPk))) return null;
    const c = JSON.parse(encodeUTF8(raw)) as Cert;
    if (typeof c.sender !== 'string' || typeof c.key !== 'string' || typeof c.exp !== 'number' || c.exp < nowSec) return null;
    return c.key === inner.enc?.senderKey ? c : null;
  } catch { return null; }
}

/** Opens an envelope with my device's secret key: the inner message and its checked sender, or null (dropped, never shown). */
export function openEnvelope(mySk: Uint8Array, envelope: string, serverPk: string, nowSec: number): { inner: Inner; cert: Cert } | null {
  try {
    const b = decodeBase64(envelope); if (b.length < 56 + nacl.box.overheadLength) return null;
    const out = nacl.box.open(b.subarray(56), b.subarray(32, 56), b.subarray(0, 32), mySk); if (!out) return null;
    const inner = JSON.parse(encodeUTF8(out)) as Inner; if (inner?.v !== 1) return null;
    const cert = checkCert(serverPk, inner, nowSec); return cert ? { inner, cert } : null;
  } catch { return null; }
}

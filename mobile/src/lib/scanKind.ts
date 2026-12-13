// Owner 12 Dec (d): what a scanned QR is. A join code (vibeloop://qr/… or …/qr/<token>) stays a join, as before. With
// features.postQr ON, any other VibeLoop link (a post, a Flick, a profile: https://<site>/p/<id>, /@<handle>, vibeloop://p/<id>)
// is handed to openIncoming, which asks the server what it is and opens it in the app, never in a browser.
import { parseIncoming } from './incoming';

export type Scan = { kind: 'join'; token: string } | { kind: 'link'; url: string } | { kind: 'pair'; id: string; n: string } | null;
const PAIR = /^(?:loopvib|vibeloop):\/\/pair\/([A-Za-z0-9_-]{3,40})\.([A-Za-z0-9_-]{8,40})$/;   // owner 12 Dec (e): a computer asking to sign in (qrPair)
const JOIN = /(?:(?:loopvib|vibeloop):\/\/qr\/|\/qr\/)([A-Za-z0-9_-]{10,64})$/;
const BARE = /^[A-Za-z0-9_-]{10,64}$/;

export function scanKind(data: string, postQr: boolean, qrPair = false): Scan {
  const s = String(data ?? '').trim(); if (!s) return null;
  const p = s.match(PAIR); if (p) return qrPair ? { kind: 'pair', id: p[1], n: p[2] } : null;
  const j = s.match(JOIN); if (j) return { kind: 'join', token: j[1] };
  if (BARE.test(s)) return { kind: 'join', token: s };
  if (postQr && parseIncoming(s)) return { kind: 'link', url: s };
  return null;
}

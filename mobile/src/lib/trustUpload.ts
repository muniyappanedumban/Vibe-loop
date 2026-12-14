// One document picture or PDF, straight to the encrypted trust vault (POST /me/trust/files), never through the media library or its URLs.
// The copy the picker made on the phone is deleted afterwards, whether or not it was accepted.
import { Platform } from 'react-native';
import { ApiError, useSession } from './api';
import { same, scope } from './accountScope';
export const TRUST_MIME = ['image/jpeg', 'image/png', 'application/pdf']; const MAX = 10 * 1024 * 1024;
export async function uploadTrustFile(f: { uri: string; name: string; mime: string; size?: number }): Promise<string> {
  const who = scope(); const { apiUrl, token } = useSession.getState();
  try {
    if (!token) throw new ApiError(401, 'Sign in first.');
    if (!TRUST_MIME.includes(f.mime)) throw new ApiError(400, 'Use a JPEG or PNG photo, or a PDF.');
    if (f.size && f.size > MAX) throw new ApiError(413, 'At most 10 MB.');
    const body = new FormData(); if (Platform.OS === 'web') body.append('file', await (await fetch(f.uri)).blob(), f.name); else body.append('file', { name: f.name, type: f.mime, bytes: () => new (require('expo-file-system').File)(f.uri).bytes() } as any);   // the app's fetch refuses a bare { uri }: nothing was ever sent
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 90_000);
    let r: Response; try { r = await fetch(apiUrl + '/me/trust/files', { method: 'POST', headers: { authorization: `Bearer ${token}` }, body, signal: ctl.signal }); } catch { throw new ApiError(0, 'The upload didn’t finish. Check your connection and try again.'); } finally { clearTimeout(t); }
    const d = await r.json().catch(() => ({})); if (!same(who)) throw new ApiError(0, 'You switched accounts. Nothing was added.');
    if (!r.ok || !/^[a-f0-9]{32}$/.test(d?.fileId ?? '')) throw new ApiError(r.status, typeof d?.detail === 'string' ? d.detail : 'The file wasn’t accepted. Please try again.');
    return d.fileId;
  } finally { if (Platform.OS !== 'web' && /cache/i.test(f.uri)) try { const { File } = require('expo-file-system'); const x = new File(f.uri); if (x.exists) x.delete(); } catch { /* the phone clears its cache itself */ } }
}

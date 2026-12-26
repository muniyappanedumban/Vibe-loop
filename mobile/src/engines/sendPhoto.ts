// Shows one photo to our own server for a moment and gets words back (the maths page reads a problem from a school book). It is not stored there. The same way as lib/describePicture.
import { Platform } from 'react-native';
import { same, scope } from '../lib/accountScope';
import { ApiError, useSession } from '../lib/api';
import { t as $t } from '../lib/config';

export async function sendPhoto<X>(path: string, uri: string): Promise<X> {
  const who = scope(), { apiUrl, token } = useSession.getState(), no = (n = 0) => new ApiError(n, $t('app.engines.sendPhoto.no', 'The photo could not be read now. Type it instead.')); const body = new FormData();
  if (Platform.OS === 'web') body.append('file', await (await fetch(uri)).blob(), 'picture'); else body.append('file', { name: 'picture', type: 'image/jpeg', bytes: () => new (require('expo-file-system').File)(uri).bytes() } as any);
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 45_000); let r: Response; try { r = await fetch(apiUrl + path, { method: 'POST', headers: { authorization: `Bearer ${token}` }, body, signal: ctl.signal }); } catch { throw no(); } finally { clearTimeout(t); }
  const d = await r.json().catch(() => null); if (!same(who)) throw no(); if (!r.ok || !d) throw typeof d?.detail === 'string' ? new ApiError(r.status, d.detail) : no(r.status); return d as X;
}

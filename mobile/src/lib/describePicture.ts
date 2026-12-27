// RAJI describes a picture (owner, 16 Dec; features.rjiVision with "Describe a picture", OFF). Only what is measured: colours and words read on our
// own server, and the number of faces counted on this phone. It never says who or what is in it. The person reads it, changes it, or types their own.
import { Platform } from 'react-native';
import { ApiError, call, useSession } from './api';
import { same, scope } from './accountScope';
import { t as $t } from './config';
import { countFaces } from './faceCount';
import { ALT_MAX } from './imageAlt';
import { describeLine, type Seen } from './describeLine';

let asked: { who: string; ready: Promise<boolean> } | null = null;
/** Asked once per account: the admin's row can be off while the group is on. */
export function canDescribe(): Promise<boolean> {
  const who = JSON.stringify(scope()); if (asked?.who === who) return asked.ready;
  const ready = call<{ items: { key: string; status: string }[] }>('GET', '/rji/vision/capabilities').then(r => r.items.some(x => x.key === 'altText' && x.status === 'ready')).catch(() => { asked = null; return false; });
  asked = { who, ready }; return ready;
}
export async function describePicture(uri: string): Promise<string> {
  const who = scope(), { apiUrl, token } = useSession.getState(); const no = (n = 0) => new ApiError(n, $t('app.lib.describePicture.no', 'RAJI can’t look at this picture now. Please type the words yourself.'));
  const body = new FormData();
  if (Platform.OS === 'web') body.append('file', await (await fetch(uri)).blob(), 'picture'); else body.append('file', { name: 'picture', type: 'image/jpeg', bytes: () => new (require('expo-file-system').File)(uri).bytes() } as any);
  const ctl = new AbortController(), t = setTimeout(() => ctl.abort(), 60_000); let r: Response;
  try { r = await fetch(apiUrl + '/rji/vision/describe', { method: 'POST', headers: { authorization: `Bearer ${token}` }, body, signal: ctl.signal }); } catch { throw no(); } finally { clearTimeout(t); }
  const d = await r.json().catch(() => null); if (!same(who)) throw no(); if (!r.ok || !d) throw typeof d?.detail === 'string' && ![403, 404, 409].includes(r.status) ? new ApiError(r.status, d.detail) : no(r.status);
  /* 403, 404, 409: switched off or not ready; those words are for the admin */
  return describeLine(d as Seen, countFaces(uri), $t, ALT_MAX);
}

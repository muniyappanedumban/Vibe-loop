// CAT10K M097.A05 time format + M097.A09 clipboard timeout (vibeloop4). Synced from /me/format-prefs.
// Time format is applied centrally: every toLocaleString/TimeString call that shows an hour and doesn't pick 12/24h itself
// follows the person's choice (auto = device/locale default) — so screens don't each need changing.
import * as Clipboard from 'expo-clipboard';
import { call } from './api';
import { catalogOn, itemId } from './catalog10k';

type P = { timeFormat: 'auto' | '12h' | '24h'; clipboardClearSec: 0 | 30 | 60 | 120 };
let prefs: P = { timeFormat: 'auto', clipboardClearSec: 60 };
export const formatPrefs = () => prefs;

const withHour = (o?: Intl.DateTimeFormatOptions) => {
  if (prefs.timeFormat === 'auto' || !catalogOn(itemId(97, 5, 2), 'glow')) return o;
  const showsTime = !o || o.hour !== undefined || o.timeStyle !== undefined;
  if (!showsTime || (o && (o.hour12 !== undefined || o.hourCycle !== undefined))) return o;
  return { ...(o ?? {}), hour12: prefs.timeFormat === '12h' };
};
const D = Date.prototype as any;
if (!D.__vlFmt) {
  D.__vlFmt = true;
  const ls = D.toLocaleString, lt = D.toLocaleTimeString;
  D.toLocaleString = function (l?: any, o?: Intl.DateTimeFormatOptions) { return ls.call(this, l, o && !o.hour && !o.timeStyle ? o : withHour(o)); };
  D.toLocaleTimeString = function (l?: any, o?: Intl.DateTimeFormatOptions) { return lt.call(this, l, withHour(o ?? {})); };
}

export function loadFormatPrefs() { call<any>('GET', '/me/format-prefs').then(r => { prefs = { timeFormat: r.timeFormat, clipboardClearSec: r.clipboardClearSec }; }).catch(() => {}); }
export function saveFormatPrefs(b: Partial<P>) { prefs = { ...prefs, ...b }; return call('PUT', '/me/format-prefs', b); }

/** Copy something sensitive (codes, UPI ids); clears it after the person's timeout if it's still on the clipboard. */
export async function copySensitive(text: string) {
  await Clipboard.setStringAsync(text);
  const sec = catalogOn(itemId(97, 9, 2), 'glow') ? prefs.clipboardClearSec : 0;
  if (sec) setTimeout(() => { Clipboard.getStringAsync().then(cur => { if (cur === text) Clipboard.setStringAsync('').catch(() => {}); }).catch(() => {}); }, sec * 1000);
  return sec;
}

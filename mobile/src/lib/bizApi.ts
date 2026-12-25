// Business Messaging API, the person's side (bizApiPeople, OFF; server biz_api.py): who may message me through the API, and the words for it.
import { date } from './locale';
export type Mine = { on: boolean; businesses: { org: string; name: string; state: 'yes' | 'stop'; source: string; at: number }[] };
export type Label = { business: { org: string; name: string; state: 'yes' | 'stop' | null } | null };

/** "Allowed on 10 Dec, on their page" style line; the date in India time. */
export function stateLine(b: Mine['businesses'][number], t: (k: string, d: string) => string): string {
  const day = date(new Date(b.at), { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
  const where = b.source === 'page' ? t('app.bizApi.src_page', 'on their page') : b.source === 'settings' ? t('app.bizApi.src_settings', 'in Settings') : t('app.bizApi.src_chat', 'in the chat');
  return (b.state === 'yes' ? t('app.bizApi.allowed', 'Allowed {d}, {w}') : t('app.bizApi.stopped', 'Stopped {d}, {w}')).replace('{d}', day).replace('{w}', where);
}
/** Allowed first, then by newest. */
export const ordered = (l: Mine['businesses']) => [...l].sort((a, b) => (a.state === b.state ? b.at - a.at : a.state === 'yes' ? -1 : 1));

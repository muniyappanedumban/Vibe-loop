// What the home-screen widget may show (features.homeWidget, OFF). Pure. Only two numbers and a time ever leave the app for it: no name, no word, no picture.
export type Shown = { talks?: string; talksLabel?: string; alerts?: string; alertsLabel?: string; when?: string; postLabel: string };
const n = (x: number) => (x > 99 ? '99+' : String(Math.max(0, Math.floor(x) || 0)));
/** null: signed out, so the widget only opens the app. With App Lock on there are no numbers: the home screen is seen by anyone holding the phone. */
export function widgetShows(o: { online: boolean; locked: boolean; /** null: chats are switched off here */ talks: number | null; alerts: number; when: string; words: { talks: string; alerts: string; post: string } }): Shown | null {
  if (!o.online) return null;
  return o.locked ? { postLabel: o.words.post } : { ...(o.talks === null ? {} : { talks: n(o.talks), talksLabel: o.words.talks }), alerts: n(o.alerts), alertsLabel: o.words.alerts, when: o.when, postLabel: o.words.post };
}
/** Offer the widget, take it away (which also removes a placed one), or wait. Only settings that came after this person signed in may take it away. */
export const widgetOffer = (o: { online: boolean; on: boolean; loadedAt: number | null; since: number }): 'allow' | 'remove' | 'wait' =>
  !o.online || !o.loadedAt || o.loadedAt < o.since ? 'wait' : o.on ? 'allow' : 'remove';
/** Where a tap on the widget goes. */
export const WIDGET_TO: Record<string, string> = { talks: 'Chats', alerts: 'Notifications', post: 'NewPost' };

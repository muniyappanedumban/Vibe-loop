// Simple LoopVib (owner, 13 Dec, point 6): Settings in at most 8 groups, search on top. Each row is an existing settings page under a plain
// name; nothing is removed: every other setting is found by the search, and "All settings" opens the full page. Pure, tested.
import { entryShown, type SettingEntry } from './settingsSearch';
import type { SectionCfg } from './sectionsOpen';
import { simpleOn } from './simpleMode';

export type SimpleGroup = { key: string; label: string; icon: string; ids: string[] };
/** The 8 groups, in order. `ids` are entries of the settings index (screens/SettingsFinder SETTINGS_INDEX). */
export const SIMPLE_GROUPS: SimpleGroup[] = [
  { key: 'account', label: 'Account', icon: 'user', ids: ['ep-photos', 'handle', 'accounts', 'delete'] },
  { key: 'privacy', label: 'Privacy', icon: 'eye', ids: ['trust', 'hprivacy', 'hblocked', 'pdash', 'mydata'] },
  { key: 'security', label: 'Security', icon: 'shield', ids: ['twofactor', 'devices', 'activity', 'seccenter', 'hsec'] },
  { key: 'notify', label: 'Notifications', icon: 'bell', ids: ['notifs', 'hnotif', 'hn-quiet'] },
  { key: 'chats', label: 'Chats and calls', icon: 'chat', ids: ['hchats', 'hcalls', 'sound', 'player', 'hstorage', 'harchive'] },
  { key: 'display', label: 'Language and feed', icon: 'globe', ids: ['region', 'elder', 'feed', 'well'] },
  { key: 'payments', label: 'Payments and ads', icon: 'wallet', ids: ['money', 'ads'] },
  { key: 'help', label: 'Help and about', icon: 'book', ids: ['datause', 'habout'] },
];
/** One plain word for one thing: the name shown in the simple list (the page itself keeps its own title). */
export const PLAIN: Record<string, string> = {
  'ep-photos': 'Edit profile', handle: 'Change @ID', accounts: 'Switch account', delete: 'Delete account',
  trust: 'Privacy and safety', hprivacy: 'Who can message me', hblocked: 'Blocked people', pdash: 'What LoopVib holds about me', mydata: 'Download my data',
  twofactor: 'Two-step sign-in', devices: 'Devices', activity: 'Account activity', seccenter: 'Security check', hsec: 'Chat lock',
  notifs: 'Notifications', hnotif: 'Chat notifications', 'hn-quiet': 'Quiet hours',
  hchats: 'Chats', hcalls: 'Calls', sound: 'Sound and picture', player: 'Player', hstorage: 'Storage', harchive: 'Archived chats',
  region: 'Language and state', elder: 'Elder Mode', feed: 'What I see in my feed', well: 'Time limits and breaks',
  money: 'Payouts', ads: 'Ad preferences', datause: 'What uses my data', habout: 'About',
};
export type SimpleRow = { e: SettingEntry; title: string };
export type ShownGroup = { key: string; label: string; icon: string; rows: SimpleRow[] };

/** The groups a person gets: only rows whose page is on for them; a group with no row is left out. Never more than 8. */
export function simpleGroups(index: SettingEntry[], features?: Record<string, boolean>, sections?: SectionCfg): ShownGroup[] {
  const by = new Map(index.map(e => [e.id, e]));
  return SIMPLE_GROUPS.map(g => ({ key: g.key, label: g.label, icon: g.icon,
    rows: g.ids.map(id => by.get(id)).filter((e): e is SettingEntry => !!e && entryShown(e, features, sections)).map(e => ({ e, title: PLAIN[e.id] ?? e.t })) }))
    .filter(g => g.rows.length);
}
/** The simple page is used while Simple is on for this person (switch on, "More tools" not chosen) and they did not ask for the full page. */
export const simpleSettingsOn = (features: Record<string, boolean> | undefined, settings: { moreTools?: boolean } | undefined, full?: boolean) => simpleOn(features, settings) && full !== true;

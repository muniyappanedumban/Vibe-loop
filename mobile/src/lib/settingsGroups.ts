// R185 §5: the owner's 18 numbered setting categories, on top of the R168 sections from GET /me/vibecontrol.
// Nothing is removed and no registry key changes: each R168 section is placed in one category, and a few rows move by id.
export type Setting = { id: string; name: string; kind: string; value: any; change: string; may: boolean; why?: string };
export type Section = { id: string; name: string; settings: Setting[] };
export type Group = { n: number; key: string; sections: Section[] };

export const CATEGORIES: [string, string][] = [
  ['account', 'Account'], ['personal', 'Personal information'], ['region', 'Language and region'], ['privacy', 'Privacy'],
  ['hush', 'Hush settings'], ['glow', 'Glow settings'], ['notify', 'Notifications'], ['display', 'Appearance and display'],
  ['media', 'Media and storage'], ['security', 'Security'], ['location', 'Location and maps'], ['payments', 'Subscription and payments'],
  ['creator', 'Creator'], ['business', 'Business'], ['ads', 'Ads preferences'], ['a11y', 'Accessibility'],
  ['help', 'Help and support'], ['legal', 'Legal and about'],
];

/** R168 section → category. An unknown section goes to Account, so nothing new is ever lost. */
export const SECTION_TO: Record<string, string> = {
  id: 'account', control: 'account', shield: 'privacy', connect: 'privacy', taste: 'glow', lingo: 'region',
  hush: 'hush', talk: 'hush', circle: 'hush', glow: 'glow', pulse: 'glow', flow: 'glow', flicks: 'glow', blinks: 'glow',
  notify: 'notify', sound: 'display', vault: 'media', map: 'location', plus: 'payments', creator: 'creator', market: 'business',
  reach: 'ads', assist: 'help', govern: 'legal',
};
/** Rows that belong elsewhere than their section (registry key unchanged). */
export const ROW_TO: Record<string, string> = { 'shield.twoFactor': 'security', 'shield.sessions': 'security' };

/** Not offered to this person at all: hidden, never shown as a fake row. Held rows (off, set by VibeLoop, update the app) stay, with the reason. */
export const HIDDEN_WHY = new Set(['not available', 'not yet', 'ended']);
export const visible = (s: Setting) => s.may || !HIDDEN_WHY.has(s.why ?? '');

const has = (q: string, ...xs: string[]) => xs.some(x => x.toLowerCase().includes(q));

/** The 18 numbered categories that have something to show, filtered by a search text (setting, section or category name). */
export function grouped(sections: Section[], query = ''): Group[] {
  const q = query.trim().toLowerCase();
  const out = new Map<string, Map<string, Section>>();
  for (const sec of sections) for (const s of sec.settings) {
    if (!visible(s)) continue;
    const cat = ROW_TO[s.id] ?? SECTION_TO[sec.id] ?? 'account';
    const label = CATEGORIES.find(c => c[0] === cat)?.[1] ?? '';
    if (q && !has(q, s.name, sec.name, label)) continue;
    const m = out.get(cat) ?? new Map<string, Section>(); out.set(cat, m);
    const sub = m.get(sec.id) ?? { id: sec.id, name: sec.name, settings: [] }; m.set(sec.id, sub); sub.settings.push(s);
  }
  return CATEGORIES.map(([key], i) => ({ n: i + 1, key, sections: [...(out.get(key)?.values() ?? [])] })).filter(g => g.sections.length);
}

/** R190 Skyline: the icon each category shows (names from components/Icon). */
export const CATEGORY_ICON: Record<string, string> = {
  account: 'user', personal: 'user', region: 'globe', privacy: 'eye', hush: 'lock', glow: 'spark', notify: 'bell', display: 'palette',
  media: 'image', security: 'shield', location: 'pin', payments: 'wallet', creator: 'star', business: 'shop', ads: 'chart',
  a11y: 'heart', help: 'chat', legal: 'book',
};

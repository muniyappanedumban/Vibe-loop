// R166 VibeMarks: one library of VibeLoop's own marks (VL_* ids). Pure helpers; the component is components/Mark.tsx.
export type MarkRow = { id: string; category: string; name: string; icon: string | null;
  /** a VibeMoji number drawn by the VibeMoji renderer (no art copied); staff can hide it (vibemojiHidden) */ moji?: number;
  /** a motionCatalogue key: the mark animates only through <Mo>, so the admin switches and Reduce Motion apply */ motion?: string };
export type MarkArt = { light: string; dark?: string | null; active?: string | null; disabled?: string | null; alt: string };
export const indexMarks = (rows: MarkRow[]): Record<string, MarkRow> => Object.fromEntries(rows.map(r => [r.id, r]));

/** What to draw for one mark: uploaded art (only while the switch is on), else our built-in icon, else the text label. Never nothing. */
export type Resolved = ({ kind: 'art'; uri: string } | { kind: 'icon'; icon: string } | { kind: 'moji'; moji: number } | { kind: 'text' }) & { alt: string; motion?: string };
export function resolveMark(marks: Record<string, MarkRow>, id: string, art: Record<string, MarkArt> | null,
  opts: { on: boolean; dark?: boolean; state?: 'active' | 'disabled'; hiddenMoji?: unknown }): Resolved {
  const row = marks[id]; const alt = row?.name ?? id.replace(/^VL_[A-Z]+_/, '').replace(/_/g, ' ').toLowerCase();
  const a = opts.on ? art?.[id] : undefined;
  if (a) {
    const uri = (opts.state && a[opts.state]) || (opts.dark && a.dark) || a.light;
    if (uri) return { kind: 'art', uri, alt: a.alt || alt, motion: row?.motion };
  }
  const hidden = Array.isArray(opts.hiddenMoji) && typeof row?.moji === 'number' && opts.hiddenMoji.includes(row.moji);
  /* OFF draws exactly today's icon or text; VibeMoji only while VibeMarks is on */
  if (opts.on && typeof row?.moji === 'number' && !hidden) return { kind: 'moji', moji: row.moji, alt, motion: row.motion };
  if (row?.icon) return { kind: 'icon', icon: row.icon, alt, motion: row.motion };
  return { kind: 'text', alt };
}

/** The bottom tabs' marks (TabBar, DesignTabBar, ElevenBar, FloatDock). */
export const NAV_MARK: Record<string, string> = { Home: 'VL_NAV_HOME', Today: 'VL_NAV_HOME', Explore: 'VL_NAV_EXPLORE', Create: 'VL_NAV_CREATE',
  Motion: 'VL_NAV_FLICKS', Profile: 'VL_NAV_PROFILE', Me: 'VL_NAV_PROFILE', Spaces: 'VL_GROUP_GROUP_CHAT', Chats: 'VL_NAV_MESSAGES', Friends: 'VL_SEARCH_SEARCH_PEOPLE',
  Vibes: 'VL_BLINK_VIEW_STORY', Towns: 'VL_SEARCH_SEARCH_COMMUNITIES', ChatMe: 'VL_NAV_PROFILE', Inbox: 'VL_NAV_MESSAGES', Rooms: 'VL_GROUP_GROUP_CHAT' };

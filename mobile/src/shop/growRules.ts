// Where buyers come from and a store's growth (server: shop_doors.py; leadDoors, growthView OFF). Plain rules only.
export const DOORS = ['shop', 'chat', 'group', 'post', 'qr', 'web', 'company', 'ad', 'friend', 'passed', 'before', 'other'] as const;
export type Door = (typeof DOORS)[number];
/** What a page was opened with; anything that isn't in the closed list counts as nothing. */
export const doorOf = (x: unknown): Door | null => (typeof x === 'string' && (DOORS as readonly string[]).includes(x) ? (x as Door) : null);
/** What a person is asked after an order: only what a person can know. */
export const ASKED: Door[] = ['shop', 'friend', 'passed', 'chat', 'post', 'qr', 'ad', 'before', 'other'];

export type Growth = { days: number; least: number; buyers: number | null; doors: { door: Door; people: number }[]; itself: number | null; signs: ({ key: 'more' | 'fewer' | 'same' | 'back'; percent: number } | { key: 'top'; door: Door })[]; leads: { door: Door; people: number }[]; asks: boolean };
/** The length of a bar, 4 to 100: the longest is full, so the smallest is still seen. */
export const bar = (n: number, all: { people: number }[]): number => Math.max(4, Math.round((n / Math.max(1, ...all.map(x => x.people))) * 100));

// LoopVib Business home: the pure part, for node tests.
export type Part = { id: string; name: string; sub: string; open: string; on: boolean };
export type Home = { on: boolean; parts: Part[]; note: string | null };
/** Only parts that are on are listed: a part the admin has off is not shown greyed out, it is simply not there. */
export const shown = (h: Home): Part[] => h.on ? h.parts.filter(p => p.on && !!p.open) : [];

/** Release 22 point 54: each part has its own icon. A part this app does not know yet keeps the shop icon. */
const ICONS = { page: 'shop', glow: 'spark', hush: 'lock', chatTools: 'chat', inbox: 'send', raji: 'wand', customers: 'users', requests: 'bolt', reviews: 'star', numbers: 'chart', stamps: 'gift', suppliers: 'book', places: 'home' } as const;
export const partIcon = (id: string): (typeof ICONS)[keyof typeof ICONS] => ICONS[id as keyof typeof ICONS] ?? 'shop';
/** Point 55: three short lists instead of one long one, in the server's order; an empty group is not drawn and unknown parts go under Shop. */
export type Group = 'shop' | 'customers' | 'numbers';
const CUSTOMERS = ['hush', 'chatTools', 'inbox', 'customers', 'requests'], NUMBERS = ['reviews', 'numbers', 'stamps'];
export const groupOf = (id: string): Group => (CUSTOMERS.includes(id) ? 'customers' : NUMBERS.includes(id) ? 'numbers' : 'shop');
export const grouped = (parts: Part[]): [Group, Part[]][] => (['shop', 'customers', 'numbers'] as const).map(g => [g, parts.filter(p => groupOf(p.id) === g)] as [Group, Part[]]).filter(([, l]) => l.length > 0);

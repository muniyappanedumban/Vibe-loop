// Where buyers come from, a store's growth and the 12 weeks (server: shop_doors.py, shop_plan12.py; leadDoors, growthView, contentPlan OFF). Plain rules only.
export const DOORS = ['shop', 'chat', 'group', 'post', 'qr', 'web', 'company', 'ad', 'friend', 'passed', 'before', 'other'] as const;
export type Door = (typeof DOORS)[number];
/** What a page was opened with; anything that isn't in the closed list counts as nothing. */
export const doorOf = (x: unknown): Door | null => (typeof x === 'string' && (DOORS as readonly string[]).includes(x) ? (x as Door) : null);
/** What a person is asked after an order: only what a person can know. */
export const ASKED: Door[] = ['shop', 'friend', 'passed', 'chat', 'post', 'qr', 'ad', 'before', 'other'];

export type Growth = { days: number; least: number; buyers: number | null; doors: { door: Door; people: number }[]; itself: number | null; signs: ({ key: 'more' | 'fewer' | 'same' | 'back'; percent: number } | { key: 'top'; door: Door })[]; leads: { door: Door; people: number }[]; asks: boolean };
/** The length of a bar, 4 to 100: the longest is full, so the smallest is still seen. */
export const bar = (n: number, all: { people: number }[]): number => Math.max(4, Math.round((n / Math.max(1, ...all.map(x => x.people))) * 100));

export type Topic = 'product' | 'people' | 'ask' | 'making' | 'thanks' | 'festival';
export type Week = { n: number; from: string; to: string; topic: Topic; product: { id: string; name: string; price: number; picture: string | null } | null; festival: { name: string; date: string } | null; text: string; lang: string | null; by: 'raji' | 'words' | 'you' | null; done: boolean; missing: boolean; changed: boolean };
export type Plan = { from: string | null; today: string; weeks: Week[] };
/** The week that is open at first: this week, else the first that isn't done. */
export const weekNow = (p: Plan): number | null => (p.weeks.find(w => w.from <= p.today && p.today <= w.to) ?? p.weeks.find(w => !w.done) ?? p.weeks[0])?.n ?? null;
export const planOver = (p: Plan): boolean => p.weeks.length > 0 && p.weeks[p.weeks.length - 1].to < p.today;
/** For the ordinary new-post page. It keeps 200 letters of a plain text, more when RAJI wrote it, and then says so on the post. */
export const postWith = (w: Week): { text: string; aiMade?: true } => (w.by === 'raji' ? { text: w.text, aiMade: true } : { text: w.text });
export const PLAIN_MOST = 200;

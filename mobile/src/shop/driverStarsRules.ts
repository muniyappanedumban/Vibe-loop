// What people say about the driver (server driver_stars.py; driverStars, OFF): rules without a screen, tested in test/driverStars.test.ts.
export type Said = { key: string; name: string; good: boolean };
export type StarSum = { stars: number | null; count: number; by: Record<string, number>; waiting: number };
export type DriverSaid = { step: number; lift: StarSum; delivery: StarSum; said: (Said & { n: number })[] };
/** Good sentences first with 4 or 5 stars, the others first with 1 or 2. Three stars: as the server gives them. */
export const inOrder = (all: Said[], stars: number): Said[] => stars === 3 ? all : [...all.filter(x => x.good === stars > 3), ...all.filter(x => x.good !== stars > 3)];
export const flip = (now: string[], key: string): string[] => now.includes(key) ? now.filter(k => k !== key) : [...now, key];
/** How many more are needed before the next step is shown. */
export const toNext = (s: StarSum, step: number): number => step - s.waiting;

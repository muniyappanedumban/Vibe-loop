// LoopVib Business home: the pure part, for node tests.
export type Part = { id: string; name: string; sub: string; open: string; on: boolean };
export type Home = { on: boolean; parts: Part[]; note: string | null };
/** Only parts that are on are listed: a part the admin has off is not shown greyed out, it is simply not there. */
export const shown = (h: Home): Part[] => h.on ? h.parts.filter(p => p.on && !!p.open) : [];

// My bills: the month shown and how long a bar is. Months are India's.
export const monthNow = (now = Date.now()): string => new Date(now + 19_800_000).toISOString().slice(0, 7);
export const monthStep = (m: string, n: number): string => { const k = Number(m.slice(0, 4)) * 12 + Number(m.slice(5)) - 1 + n; return `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, '0')}`; };
export const share = (part: number, all: number): number => (all > 0 && part > 0 ? Math.min(100, Math.round((part / all) * 100)) : 0);

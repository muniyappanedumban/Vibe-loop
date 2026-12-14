// Pure rules of the small chat tools (test/chatToolRules.test.ts).
/** Typed rupees to paise; null when it isn't an amount. */
export const paiseOf = (s: string): number | null => { const m = /^(\d{1,6})(?:\.(\d{1,2}))?$/.exec(s.trim().replace(/,/g, '')); const n = m ? Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0')) : 0; return n >= 100 ? n : null; };
export const topicsOf = (s: string): string[] => [...new Set(s.split(',').map(x => x.trim().toLowerCase()).filter(Boolean))].slice(0, 8);

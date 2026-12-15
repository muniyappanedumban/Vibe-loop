export type Pause = { on: boolean; maxDays: number; canPause: boolean; why?: string | null; paused: { planName: string; daysLeft: number; until: number | null } | null };
/** Is this the server's answer about a pause? Anything else shows nothing. */
export const isPause = (x: any): x is Pause => !!x && typeof x.on === 'boolean' && typeof x.canPause === 'boolean' && typeof x.maxDays === 'number' && (x.paused === null || (typeof x.paused?.planName === 'string' && typeof x.paused.daysLeft === 'number'));
/** 33abcde… as typed → capitals without spaces; ok when it has the shape of a GSTIN (the server checks the last letter). */
export const cleanGstin = (s: string) => s.replace(/\s/g, '').toUpperCase();
export const gstinShape = (s: string) => /^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(s);

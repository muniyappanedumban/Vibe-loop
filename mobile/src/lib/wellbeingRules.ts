// Wellbeing (owner R4): the person's own take-a-break and daily-limit settings, acted on in the app. Pure, tested.
/** Continuous active time reached the person's "every N minutes" reminder (0 = off). */
export const breakDue = (activeMs: number, everyMin: number | null | undefined) => !!everyMin && everyMin > 0 && activeMs >= everyMin * 60_000;
/** W2: a short trip to the background (notification shade, share sheet) keeps the break timer; a real pause restarts it. */
export const SHORT_PAUSE_MS = 60_000;
export const keepBreakTimer = (awayMs: number) => awayMs < SHORT_PAUSE_MS;
/** W1b: the shown-day per account ({account: day}); a JSON parse that fails counts as empty. */
export const shownMap = (raw: string | null): Record<string, string> => { try { const v = JSON.parse(raw ?? '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch { return {}; } };

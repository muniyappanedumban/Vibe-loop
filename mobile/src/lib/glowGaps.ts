// Glow gaps (tab vibeloop7): small pure rules the screens share, tested in test/glowGaps.test.ts.
/** L1146: a thought may be long only while features.longThoughts is on (server: glow_profile.long_ok). */
export const LONG_THOUGHT = 10000;
export const captionMax = (mode: 'post' | 'thought' | 'story', longOn: boolean) => mode === 'story' ? 200 : mode === 'thought' && longOn ? LONG_THOUGHT : 2200;
/** L1146: in the feed a long thought shows its first FOLD_LINES lines with "Read more" (only while longThoughts is on). */
export const FOLD_LINES = 8;
export const foldsLong = (text: string | null | undefined, perLine = 45) => !!text && (text.split('\n').length > FOLD_LINES || text.length > FOLD_LINES * perLine);
/** L1807: "1 view", "2 views": never "1 views". */
export const countWord = (n: number | null | undefined, one: string, many: string) => `${n ?? 0} ${(n ?? 0) === 1 ? one : many}`;

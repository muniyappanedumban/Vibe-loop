/** Ideas for the words of an ad from RAJI on the website (server: raji_ads.py). Pure parts, tested in test/rajiLines.test.ts. */
export type Ideas = { lines: string[]; left: number | null; source: 'model' | 'list'; note: string };
type F = Record<string, unknown> | null | undefined;
/** Both must be exactly on: the ideas, and RAJI for ads. */
export const ideasOn = (f: F) => f?.adsTaglineIdeas === true && f?.rjiAds === true;
/** What the box starts with: the person's own sentence here, else what the form already says. */
export const said = (own: string | null, about: string) => (own ?? about).trim();
export const problem = (t: string) => (t.length < 3 ? 'Say in a few words what the ad is about.' : t.length > 400 ? 'Keep it under 400 letters.' : null);
/** Only lines that fit the field they go into. */
export const fits = (g: Ideas, max: number) => g.lines.filter(l => l.length <= max);
export const footer = (g: Ideas, shown: number) => [shown ? g.note : g.lines.length ? 'RAJI’s lines were too long for this field. Try again with fewer words.' : g.note, g.left === null ? '' : `${g.left} left today.`].filter(Boolean).join(' ');
/** The person's own switch "Advertising assistant" is off (it starts off): they can turn it on right here. */
export const switchedOff = (err: string | null) => /is off in your RAJI settings/i.test(err ?? '');

/** Plain mode (curated #048) and vibration (curated #049): the rules, pure (test/comfort.test.ts).
 *  Each needs its admin switch ON (features.plainMode / features.hapticControls, both OFF by default) AND the person's own choice. */
export type Buzz = 'off' | 'light' | 'strong';
export type Comfort = { plain: boolean; buzz: Buzz };
export const NO_COMFORT: Comfort = { plain: false, buzz: 'off' };
type F = Record<string, unknown> | null | undefined;
export const plainOn = (f: F, plain: boolean) => f?.plainMode === true && plain;
/** Only Android lets an app choose how long a vibration is; an iPhone would give its full alert buzz on every tap, so it gets none. */
export const buzzOffered = (f: F, os: string) => f?.hapticControls === true && os === 'android';
export const buzzMs = (f: F, os: string, b: Buzz) => (buzzOffered(f, os) ? { off: 0, light: 12, strong: 35 }[b] ?? 0 : 0);
export const cleanComfort = (v: any): Comfort => ({ plain: v?.plain === true, buzz: ['light', 'strong'].includes(v?.buzz) ? v.buzz : 'off' });

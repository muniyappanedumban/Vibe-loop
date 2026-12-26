/** Plain mode (curated #048) and vibration (curated #049): the rules, pure (test/comfort.test.ts).
 *  Each needs its admin switch ON (features.plainMode / features.hapticControls, both OFF by default) AND the person's own choice. */
export type Buzz = 'off' | 'light' | 'strong';
export type Comfort = { plain: boolean; buzz: Buzz; still?: boolean };   // still: the person's app-wide Less motion (features.lessMotion, OFF)
export const NO_COMFORT: Comfort = { plain: false, buzz: 'off' };
type F = Record<string, unknown> | null | undefined;
export const plainOn = (f: F, plain: boolean) => f?.plainMode === true && plain;
/** UX lane 1: one app-wide Less motion for the person, on top of the phone's own Reduce Motion (never instead of it). */
export const stillOn = (f: F, still: boolean | undefined) => f?.lessMotion === true && still === true;
/** Only Android lets an app choose how long a vibration is; an iPhone would give its full alert buzz on every tap, so it gets none. */
export const buzzOffered = (f: F, os: string) => f?.hapticControls === true && os === 'android';
export const buzzMs = (f: F, os: string, b: Buzz) => (buzzOffered(f, os) ? { off: 0, light: 12, strong: 35 }[b] ?? 0 : 0);
export const cleanComfort = (v: any): Comfort => ({ plain: v?.plain === true, buzz: ['light', 'strong'].includes(v?.buzz) ? v.buzz : 'off', ...(v?.still === true ? { still: true } : {}) });

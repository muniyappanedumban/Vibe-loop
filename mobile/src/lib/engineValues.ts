// An engine's own values: what the admin set, each only if it has the right kind, else what it ships with. Pure (test/socialEngines.test.ts).
import { ENGINE_DEFAULTS } from './socialEngines.data';
type All = typeof ENGINE_DEFAULTS; type Wide<T> = T extends boolean ? boolean : T extends number ? number : T extends string ? string : T extends readonly (infer U)[] ? Wide<U>[] : T;
export type EngineKey = keyof All; export type EngineValues<K extends EngineKey> = { -readonly [P in keyof All[K]]: Wide<All[K][P]> };
export function valuesOf<K extends EngineKey>(key: K, sent: unknown): EngineValues<K> {
  const own = ENGINE_DEFAULTS[key] as Record<string, unknown>; const s = (sent && typeof sent === 'object' ? sent : {}) as Record<string, unknown>;
  return Object.fromEntries(Object.entries(own).map(([k, d]) => { const v = s[k]; const ok = Array.isArray(d) ? Array.isArray(v) : typeof v === typeof d && (typeof v !== 'number' || Number.isFinite(v)); return [k, ok ? v : d]; })) as EngineValues<K>;
}
export type Run = 'full' | 'save' | 'still';
/** How the admin lets one engine run (defaults.social.enginesSave and enginesStill, lists of names): frozen wins; in neither list = full speed. */
export const runOf = (key: string, sent: unknown): Run => { const s = (sent && typeof sent === 'object' ? sent : {}) as Record<string, unknown>; const has = (k: string) => Array.isArray(s[k]) && (s[k] as unknown[]).includes(key); return has('enginesStill') ? 'still' : has('enginesSave') ? 'save' : 'full'; };
/** The time between two drawings: in power saver at least 90 thousandths of a second. */
export const paceOf = (save: boolean, ms: number): number => (save ? Math.max(90, ms) : ms);

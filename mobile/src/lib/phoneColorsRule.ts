/** Curated 060: own colours kept on this phone only. Pure (test/phoneColors.test.ts). */
export type Pal = { bg: string; surface: string; ink: string; primary: string; accent: string };
export type Pals = { glow?: Pal; hush?: Pal };
const KEYS = ['bg', 'surface', 'ink', 'primary', 'accent'] as const;
const okPal = (p: any): p is Pal => !!p && KEYS.every(k => typeof p[k] === 'string' && /^#[0-9A-Fa-f]{6}$/.test(p[k]));
/** What was read from the phone; anything broken is left out. */
export function readPals(raw: string | null): Pals {
  try { const v = JSON.parse(raw ?? '{}'), out: Pals = {}; for (const m of ['glow', 'hush'] as const) if (okPal(v?.[m])) out[m] = v[m]; return out; } catch { return {}; }
}
/** The colours to show: this phone's own win over the account's, each module by itself. Switch off: only the account's. */
export const shownPals = (account: Pals | null | undefined, phone: Pals, on: boolean): Pals => ({ ...(account ?? {}), ...(on ? phone : {}) });

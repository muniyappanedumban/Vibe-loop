// The person's own font (owner: user font choice; features.fontChoice, OFF). Fonts every phone already has: nothing is downloaded, and letters a font lacks
// (Indian scripts, emoji) keep the phone's own. Text reads it through scripts/babel-text-size.js, so a font a screen sets itself stays.
export type FontId = 'standard' | 'rounded' | 'serif' | 'narrow';
const FAMILY: Record<string, Partial<Record<FontId, string>>> = {
  ios: { rounded: 'ui-rounded', serif: 'ui-serif' }, android: { serif: 'serif', narrow: 'sans-serif-condensed' },
  web: { rounded: 'ui-rounded, "Arial Rounded MT Bold", sans-serif', serif: 'ui-serif, Georgia, serif' },
};
const NAME: Record<FontId, string> = { standard: 'Standard', rounded: 'Rounded', serif: 'Serif', narrow: 'Narrow' };
export const fontChoices = (os: string): { key: FontId; label: string }[] => (['standard', 'rounded', 'serif', 'narrow'] as const).filter(k => k === 'standard' || FAMILY[os]?.[k]).map(key => ({ key, label: NAME[key] }));
export const cleanFont = (v: unknown, os: string): FontId => (fontChoices(os).some(f => f.key === v) ? (v as FontId) : 'standard');
/** The style in front of every text's own, or undefined: the phone's standard font. */
export const fontStyle = (f: FontId, os: string, allowed: boolean) => (allowed && FAMILY[os]?.[f] ? { fontFamily: FAMILY[os][f] } : undefined);

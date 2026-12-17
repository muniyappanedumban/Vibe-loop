// R123/R132 seal designs (vibeloop7), aligned with the OWNER-APPROVED prototype (R126 screen 5: "10 original seals": own shapes and
// colours, no copied badge). Pure (test/sealSpec.test.ts); components/Seal.tsx draws it. Who holds a seal and where it shows is the
// server's and vibeloop4's. Shapes differ by kind, so colour is never the only cue; the check mark is >= 3:1 on its fill (a dark check on
// the two light fills, gold and saffron, where white would not reach 3:1).
export type SealKind = 'realmark' | 'maker' | 'spotlight' | 'trusted_business' | 'pro' | 'public_voice' | 'org' | 'seva' | 'inner_circle' | 'loop_both' | 'teacher';
export type SealShape = 'hex' | 'squircle' | 'star' | 'shield' | 'oct' | 'diamond' | 'pent' | 'petal' | 'ring' | 'split' | 'book';
export type SealSpec = { kind: SealKind; shape: SealShape; fill: string; fill2?: string; glyph: string; label: string; who: string };
const BASE: Record<SealKind, Omit<SealSpec, 'kind'>> = {
  realmark: { shape: 'hex', fill: '#C8371E', glyph: '#FFFFFF', label: 'Realmark', who: 'Individual' },
  maker: { shape: 'squircle', fill: '#7B3FE4', glyph: '#FFFFFF', label: 'Maker', who: 'Creator' },
  spotlight: { shape: 'star', fill: '#E0479E', glyph: '#FFFFFF', label: 'Starmark', who: 'Influencer' },
  trusted_business: { shape: 'shield', fill: '#1D8A4F', glyph: '#FFFFFF', label: 'Trusted Business', who: 'Business' },
  pro: { shape: 'oct', fill: '#1F3F8F', glyph: '#FFFFFF', label: 'Pro', who: 'Professional' },
  public_voice: { shape: 'diamond', fill: '#B98A12', glyph: '#1A1203', label: 'Public Voice', who: 'Public figure' },
  org: { shape: 'pent', fill: '#4D5B6B', glyph: '#FFFFFF', label: 'Org', who: 'Organisation' },
  seva: { shape: 'petal', fill: '#E88A14', glyph: '#1A1203', label: 'Seva', who: 'Charity' },
  inner_circle: { shape: 'ring', fill: '#0F8F86', glyph: '#FFFFFF', label: 'Inner Circle', who: 'Exclusive creator' },
  loop_both: { shape: 'split', fill: '#C8371E', fill2: '#0F8F86', glyph: '#FFFFFF', label: 'Loop Both', who: 'Glow + Hush' },
  teacher: { shape: 'book', fill: '#0B6E99', glyph: '#FFFFFF', label: 'Checked by us', who: 'Teacher' },      // teacherCheck: only where somebody teaches
};
/** Older / server names for the same seals. */
const ALIAS: Record<string, SealKind> = { trusted: 'trusted_business', inner: 'inner_circle', public: 'public_voice', both: 'loop_both', spark: 'spotlight' };
export const SEAL_KINDS = Object.keys(BASE) as SealKind[];
export const REALMARK_TIERS = ['spark', 'flame', 'blaze', 'nova'] as const;   // plans (server SKUs); the seal itself looks the same
/** How a seal looks; unknown kinds get null (never a made-up seal). */
export function sealSpec(kind: string): SealSpec | null {
  const k = ((BASE as any)[kind] ? kind : ALIAS[kind]) as SealKind | undefined; if (!k) return null;
  return { kind: k, ...BASE[k] };
}

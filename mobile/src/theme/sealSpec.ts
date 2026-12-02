// R123 seal designs (vibeloop7): one visual spec per seal, pure (test/sealSpec.test.ts). components/Seal.tsx draws it.
// Seal display (where and when a seal shows) is vibeloop4's lane and the server's decision; this file only says how a seal looks.
// Shapes differ by kind (not colour alone) so they read for colour-blind people; every glyph is >= 3:1 on its fill.
export type SealKind = 'realmark' | 'maker' | 'inner_circle' | 'trusted_business' | 'seva' | 'pro';
export type RealmarkTier = 'spark' | 'flame' | 'blaze' | 'nova';
export type SealShape = 'shield' | 'rosette' | 'ring' | 'hex' | 'lotus' | 'diamond';
export type SealSpec = { kind: SealKind; shape: SealShape; fill: string; edge: string; glyph: string; mark: string; label: string };
const TIER: Record<RealmarkTier, { fill: string; edge: string }> = {
  spark: { fill: '#2746E8', edge: '#1B2A7A' }, flame: { fill: '#C2410C', edge: '#7C2D12' }, blaze: { fill: '#7B3FC4', edge: '#4C1D95' }, nova: { fill: '#0F172A', edge: '#E5B53A' },
};
const BASE: Record<SealKind, Omit<SealSpec, 'kind'>> = {
  realmark: { shape: 'shield', fill: TIER.spark.fill, edge: TIER.spark.edge, glyph: '#FFFFFF', mark: 'check', label: 'Realmark' },
  maker: { shape: 'rosette', fill: '#C2408F', edge: '#831843', glyph: '#FFFFFF', mark: 'spark', label: 'Maker' },
  inner_circle: { shape: 'ring', fill: '#0E7490', edge: '#164E63', glyph: '#FFFFFF', mark: 'circle', label: 'Inner Circle' },
  trusted_business: { shape: 'hex', fill: '#15803D', edge: '#14532D', glyph: '#FFFFFF', mark: 'shop', label: 'Trusted Business' },
  seva: { shape: 'lotus', fill: '#B45309', edge: '#78350F', glyph: '#FFFFFF', mark: 'heart', label: 'Seva' },
  pro: { shape: 'diamond', fill: '#1E3A8A', edge: '#172554', glyph: '#FFFFFF', mark: 'star', label: 'Pro' },
};
export const SEAL_KINDS = Object.keys(BASE) as SealKind[];
/** How a seal looks. Realmark takes its tier colour; unknown kinds get null (never a made-up seal). */
export function sealSpec(kind: string, tier?: string | null): SealSpec | null {
  const b = (BASE as any)[kind] as Omit<SealSpec, 'kind'> | undefined; if (!b) return null;
  const t = kind === 'realmark' && tier && (TIER as any)[tier] ? (TIER as any)[tier] : null;
  return { kind: kind as SealKind, ...b, ...(t ?? {}), label: kind === 'realmark' && t ? `Realmark ${tier![0].toUpperCase()}${tier!.slice(1)}` : b.label };
}

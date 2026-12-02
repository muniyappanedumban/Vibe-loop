// R123 seal mark (vibeloop7 design). Draws a seal from theme/sealSpec: shape by kind, tier colour for Realmark, a white glyph.
// Purely visual: whether a person HAS a seal, and where it shows, comes from the server and vibeloop4's screens.
import React from 'react';
import Svg, { Path, Circle, Polygon } from 'react-native-svg';
import { sealSpec } from '../theme/sealSpec';
import { t as $t } from '../lib/config';
import { isDark } from '../theme/appearance';

const SHAPES: Record<string, (f: string, e: string) => React.ReactNode> = {
  shield: (f, e) => <Path d="M12 2l8 3v6c0 5-3.4 9.3-8 11-4.6-1.7-8-6-8-11V5z" fill={f} stroke={e} strokeWidth={1.6} />,
  rosette: (f, e) => <Path d="M12 1.5l2.3 2 3-.6.9 2.9 2.9.9-.6 3 2 2.3-2 2.3.6 3-2.9.9-.9 2.9-3-.6-2.3 2-2.3-2-3 .6-.9-2.9-2.9-.9.6-3-2-2.3 2-2.3-.6-3 2.9-.9.9-2.9 3 .6z" fill={f} stroke={e} strokeWidth={1} />,
  ring: (f, e) => <Circle cx={12} cy={12} r={10} fill={f} stroke={e} strokeWidth={2.4} />,
  hex: (f, e) => <Polygon points="12,1.5 21,6.8 21,17.2 12,22.5 3,17.2 3,6.8" fill={f} stroke={e} strokeWidth={1.2} />,
  lotus: (f, e) => <Path d="M12 3c2 2.5 3 5 3 7.5 2-1.3 4.2-1.8 6.5-1.5-.6 6-4.6 11-9.5 11.5C7.1 20 3.1 15 2.5 9c2.3-.3 4.5.2 6.5 1.5C9 8 10 5.5 12 3z" fill={f} stroke={e} strokeWidth={1} />,
  diamond: (f, e) => <Polygon points="12,1.5 22.5,12 12,22.5 1.5,12" fill={f} stroke={e} strokeWidth={1.2} />,
};
const MARKS: Record<string, (g: string) => React.ReactNode> = {
  check: g => <Path d="M8 12.3l2.6 2.6L16.2 9" fill="none" stroke={g} strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" />,
  spark: g => <Path d="M12 6.5l1.4 4.1 4.1 1.4-4.1 1.4L12 17.5l-1.4-4.1L6.5 12l4.1-1.4z" fill={g} />,
  circle: g => <Circle cx={12} cy={12} r={4} fill="none" stroke={g} strokeWidth={2.2} />,
  shop: g => <Path d="M7.5 10.5h9l-1 6h-7zM9.5 10.5V9a2.5 2.5 0 015 0v1.5" fill="none" stroke={g} strokeWidth={1.8} strokeLinejoin="round" />,
  heart: g => <Path d="M12 17s-4.5-2.8-4.5-6A2.5 2.5 0 0112 9.5a2.5 2.5 0 014.5 1.5c0 3.2-4.5 6-4.5 6z" fill={g} />,
  star: g => <Path d="M12 6.8l1.6 3.3 3.6.5-2.6 2.5.6 3.6L12 15l-3.2 1.7.6-3.6-2.6-2.5 3.6-.5z" fill={g} />,
};
/** A seal of `kind` (Realmark with its `tier`), `size` points square. Unknown kind: nothing. */
export function Seal({ kind, tier, size = 18 }: { kind: string; tier?: string | null; size?: number }) {
  const s = sealSpec(kind, tier); if (!s) return null;
  const name = ({ realmark: $t("app.components.Seal.realmark", "Realmark"), maker: $t("app.components.Seal.maker", "Maker"), inner_circle: $t("app.components.Seal.inner_circle", "Inner Circle"),
    trusted_business: $t("app.components.Seal.trusted_business", "Trusted Business"), seva: $t("app.components.Seal.seva", "Seva"), pro: $t("app.components.Seal.pro", "Pro") } as Record<string, string>)[s.kind];
  const TIERS: Record<string, string> = { spark: $t("app.components.Seal.tier_spark", "Spark"), flame: $t("app.components.Seal.tier_flame", "Flame"), blaze: $t("app.components.Seal.tier_blaze", "Blaze"), nova: $t("app.components.Seal.tier_nova", "Nova") };
  const label = s.kind === 'realmark' && tier && TIERS[tier] ? `${name} ${TIERS[tier]}` : name;   // vibeloop4 read: tier word translated too
  const d = isDark() && s.fill === '#0F172A' ? { fill: '#1E293B', edge: '#F2C94C' } : s;   // vibeloop4 read: Nova stays visible on Dark/Black grounds
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessibilityRole="image" accessibilityLabel={label}>{SHAPES[s.shape](d.fill, d.edge)}{MARKS[s.mark](s.glyph)}</Svg>;
}

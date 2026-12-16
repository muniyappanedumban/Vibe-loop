// R123/R132 seal mark (vibeloop7), drawn as in the owner-approved prototype (R126 screen 5). Purely visual: whether a person HAS a
// seal, and where it shows, comes from the server and vibeloop4's screens.
import React from 'react';
import Svg, { Path } from 'react-native-svg';
import { sealSpec } from '../theme/sealSpec';
import { t as $t } from '../lib/config';
import { isDark } from '../theme/appearance';

const P: Record<string, string> = {
  hex: 'M12 1 22 6.5v11L12 23 2 17.5v-11z', squircle: 'M12 1c9 0 11 2 11 11s-2 11-11 11S1 21 1 12 3 1 12 1z', star: 'M12 1l3 7 8 1-6 5 2 8-7-4-7 4 2-8-6-5 8-1z',
  shield: 'M12 1 22 5v7c0 6-5 10-10 11C7 22 2 18 2 12V5z', oct: 'M8 1h8l7 7v8l-7 7H8l-7-7V8z', diamond: 'M12 1 23 12 12 23 1 12z', pent: 'M12 1 23 9l-4 14H5L1 9z',
  petal: 'M12 1c3 3 3 6 0 8 4-2 8 0 10 3-3 3-7 3-10 1 2 4 0 8-3 10-2-3-2-7 0-10-3 2-7 2-9-1 2-3 6-4 9-2C6 7 8 3 12 1z',
  ring: 'M12 1a11 11 0 1 0 0 22 11 11 0 1 0 0-22zm0 4a7 7 0 1 1 0 14 7 7 0 1 1 0-14z', split: 'M12 1a11 11 0 0 0 0 22z', book: 'M1 4c4-2 8-2 11 0 3-2 7-2 11 0v16c-4-2-8-2-11 0-3-2-7-2-11 0z',
};
/** A seal of `kind`, `size` points square; Realmark may carry its plan `tier` in the spoken name. Unknown kind: nothing. */
export function Seal({ kind, tier, size = 18 }: { kind: string; tier?: string | null; size?: number }) {
  const s = sealSpec(kind); if (!s) return null;
  const NAME: Record<string, string> = { realmark: $t("app.components.Seal.realmark", "Realmark"), maker: $t("app.components.Seal.maker", "Maker"), spotlight: $t("app.components.Seal.spotlight", "Starmark"),
    trusted_business: $t("app.components.Seal.trusted_business", "Trusted Business"), pro: $t("app.components.Seal.pro", "Pro"), public_voice: $t("app.components.Seal.public_voice", "Public Voice"),
    org: $t("app.components.Seal.org", "Org"), seva: $t("app.components.Seal.seva", "Seva"), inner_circle: $t("app.components.Seal.inner_circle", "Inner Circle"), loop_both: $t("app.components.Seal.loop_both", "Loop Both"), teacher: $t("app.teacher.checked", "Checked by us") };
  const TIERS: Record<string, string> = { spark: $t("app.components.Seal.tier_spark", "Spark"), flame: $t("app.components.Seal.tier_flame", "Flame"), blaze: $t("app.components.Seal.tier_blaze", "Blaze"), nova: $t("app.components.Seal.tier_nova", "Nova") };
  const label = `${NAME[s.kind]}${s.kind === 'realmark' && tier && TIERS[tier] ? ` ${TIERS[tier]}` : ''} ${$t("app.components.Seal.seal", "seal")}`;
  const edge = isDark() ? 'rgba(255,255,255,0.55)' : 'transparent';   // a thin light edge keeps dark fills visible on Dark/Black grounds
  return <Svg width={size} height={size} viewBox="0 0 24 24" accessibilityRole="image" accessibilityLabel={label}>
    <Path d={P[s.shape]} fill={s.fill} fillRule="evenodd" stroke={edge} strokeWidth={0.8} />
    {s.fill2 ? <Path d="M12 1a11 11 0 0 1 0 22z" fill={s.fill2} /> : null}
    {s.shape !== 'ring' ? <Path d="M7.5 12.5l3 3 6-6.5" stroke={s.glyph} strokeWidth={2.4} fill="none" strokeLinecap="round" strokeLinejoin="round" /> : null}
  </Svg>;
}

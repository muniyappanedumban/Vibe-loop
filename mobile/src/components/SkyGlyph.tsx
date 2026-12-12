// R190 Skyline: a text glyph drawn as an icon (star, tick) becomes an <Icon> while Skyline is on; OFF = the same text as before.
// Hooks live here, so callers (lists, helpers) never call one conditionally. Use only inside <Text> (or as a Pressable child via a Text).
import React from 'react';
import { Icon, IconName } from './Icon';
import { useSkyline } from '../theme/skylineHooks';

export function SkyGlyph({ name, off, size = 14, tone = 'ink' }: { name: IconName; off: string; size?: number; tone?: 'ink' | 'accent' | 'dim' }) {
  const sky = useSkyline('glow');
  if (!sky) return <>{off}</>;
  return <Icon name={name} size={size} color={tone === 'accent' ? sky.c.accent : tone === 'dim' ? sky.c.line : sky.c.ink} />;
}

// n filled stars then (of - n) empty ones; OFF = the old '★'/'☆' text
export function SkyStars({ n, of = 5, size = 14 }: { n: number; of?: number; size?: number }) {
  const sky = useSkyline('glow');
  if (!sky) return <>{'★'.repeat(n)}{'☆'.repeat(Math.max(0, of - n))}</>;
  return <>{Array.from({ length: of }, (_, i) => <Icon key={i} name="star" size={size} color={i < n ? sky.c.accent : sky.c.line} />)}</>;
}

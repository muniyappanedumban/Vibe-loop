// 19 Dec compact look for vl4's screens (Ads Manager, business, settings, privacy): the same Card, with the LOOK padding, corner,
// thin border, light shadow and row gap. Only when features.lookCompact is on (OFF = the card exactly as before).
import React from 'react';
import { Card as Base } from './UI';
import { useFeature } from '../lib/config';
import { LOOK } from '../theme/tokens';

const SHAPE = { padding: LOOK.cardPad, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, shadowOpacity: LOOK.shadowOpacity, marginBottom: LOOK.rowGap };
export function Card(p: React.ComponentProps<typeof Base>) {
  const on = useFeature('lookCompact');
  return <Base {...p} style={on ? [SHAPE, ...(Array.isArray(p.style) ? p.style : p.style ? [p.style] : [])] as any : p.style} />;
}

// RJI screens: the shared Card with the Skyline gap between cards (Skyline check 13 Dec: cards sat edge to edge).
// Not a new card: it is UI.tsx's Card plus a bottom margin from the Skyline spacing scale, only while Skyline is on.
import React from 'react';
import { Card as UICard } from '../components/UI';
import { useSkyline } from '../theme/skylineHooks';

export function Card(p: React.ComponentProps<typeof UICard>) {
  const sky = useSkyline('glow');
  return <UICard {...p} style={[...(sky ? [{ marginBottom: sky.space.md }] : []), ...(Array.isArray(p.style) ? p.style : p.style ? [p.style] : [])]} />;
}

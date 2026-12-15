// 13 Dec conform: a page both sides share (accounts, language, follow requests) wears the colours of the side it was opened from.
// The side is read once, when the page opens; with Skyline off nothing changes.
import React, { useState } from 'react';
import { useSession } from '../lib/api';
import { SkySide } from './skylineHooks';

export const bySide = <P extends object>(Comp: React.ComponentType<P>) => function BySide(props: P) {
  const [side] = useState(() => (useSession.getState().module === 'chat' ? 'hush' as const : 'glow' as const));
  return <SkySide.Provider value={side}><Comp {...props} /></SkySide.Provider>;
};

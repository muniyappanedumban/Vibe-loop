// R123: a person's seals beside their name. Strict OFF: features.trust with sealsGlow (or sealsHush); the server leaves `seals` out then too, but a saved copy may still have it.
import React from 'react';
import { View } from 'react-native';
import { useConfig } from '../lib/config';
import { sealSpec } from '../theme/sealSpec';
import { sealList, type HasSeals } from '../lib/sealList';
import { Seal } from './Seal';
export function Seals({ of, side = 'glow', size = 15 }: { of: unknown; side?: 'glow' | 'hush'; size?: number }) {
  const on = useConfig(s => { const f = s.cfg.features as any; return f.trust === true && f[side === 'glow' ? 'sealsGlow' : 'sealsHush'] === true; });
  const l = on ? sealList(of as HasSeals, t => !!sealSpec(t)) : [];
  return l.length ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 3 }}>{l.map(t => <Seal key={t} kind={t} size={size} />)}</View> : null;
}

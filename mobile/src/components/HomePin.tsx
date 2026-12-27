// Simple mode: the ONE tool the admin may pin to Glow Home, under the stories. Nothing pinned = nothing drawn.
import { vsp } from '../theme/tokens';
import React from 'react';
import { useConfig } from '../lib/config';
import { homeFrom } from '../lib/simplePlaces';
import { snapOn } from '../lib/snapFirst';
import { Card, Row } from './UI';
import { S } from '../theme/tokens';

export function HomePin({ navigation }: { navigation: any }) {
  const it = useConfig(s => { const x = homeFrom(s.cfg as any); return x?.route === 'LiveCamera' && snapOn(s.cfg.features) ? null : x; });      // camera first: + and "Your story" open the same camera, a second row for it is not needed
  return it ? <Card style={{ paddingVertical: vsp(4), marginTop: S.md }}><Row icon={it.icon as any} title={it.title} onPress={() => navigation.navigate(it.route)} /></Card> : null;
}

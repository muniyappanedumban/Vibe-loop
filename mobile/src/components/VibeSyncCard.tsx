// R167-03 VibeSync (features.vibeSync, OFF; server backend/app/vibesync.py): open Glow sessions starting soon across the session modules,
// what one joined before first. Shows nothing while the switch is off for this person, offline, or when nothing starts soon.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { Card, Row } from './UI';
import { S, T } from '../theme/tokens';

type Item = { id: string; title: string; module: string; startsAt: number; match: 'same' | null };
const at = (ms: number) => new Date(ms).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });

export function VibeSyncCard({ navigation }: { navigation: any }) {
  const on = useConfig(c => (c.cfg.features as any)?.vibeSync === true); const [items, setItems] = useState<Item[]>([]);
  useEffect(() => { setItems([]); if (on && online()) call<{ items: Item[] }>('GET', '/vibesync/now?within=120').then(r => setItems(r.items ?? [])).catch(() => {}); }, [on]);
  if (!on || !items.length) return null;
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{$t("app.components.VibeSyncCard.title", "Happening soon")}</Text>
    <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.components.VibeSyncCard.sub", "Join people doing something now")}</Text>
    {items.slice(0, 5).map(s => <Row key={s.id} icon="calendar" title={s.title} sub={`${at(s.startsAt)}${s.match === 'same' ? ` · ${$t("app.components.VibeSyncCard.like_before", "like ones you joined")}` : ''}`}
      onPress={() => navigation.navigate('LoopSession', { id: s.id })} />)}
  </Card>;
}

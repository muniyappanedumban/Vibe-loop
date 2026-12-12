// L1538 (OFF): Creator Trust Card and Collab Map on a creator's profile, read-only, from what the server already stores.
// Each shows only when its own admin switch is on (features.creatorTrustCard / features.collabMap); nothing is invented.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Card, Row, Section } from './UI';
import { T } from '../theme/tokens';

export function CreatorCards({ handle, navigation }: { handle?: string; navigation: any }) {
  const trustOn = useConfig(c => (c.cfg.features as any).creatorTrustCard === true);
  const mapOn = useConfig(c => (c.cfg.features as any).collabMap === true);
  const [trust, setTrust] = useState<any>(null); const [map, setMap] = useState<any[]>([]);
  const h = (handle ?? '').replace(/^@/, '');
  useEffect(() => {
    if (!h || !online()) return;
    if (trustOn) call<any>('GET', `/people/${encodeURIComponent(h)}/trust-card`).then(setTrust).catch(() => setTrust(null));
    if (mapOn) call<any>('GET', `/people/${encodeURIComponent(h)}/collab-map`).then(r => setMap(r.items ?? [])).catch(() => setMap([]));
  }, [h, trustOn, mapOn]);
  return <>
    {trustOn && trust ? <Section title={$t('app.components.CreatorCards.trust', 'Trust card')}><Card>
      <Row icon="shield" title={trust.verified ? $t('app.components.CreatorCards.verified', 'Verified creator') : $t('app.components.CreatorCards.not_verified', 'Not verified yet')} sub={`${$t('app.components.CreatorCards.joined', 'Joined')} ${trust.joined}`} />
      <Text style={T.small}>{`${trust.publicDrops} ${$t('app.components.CreatorCards.drops', 'public Drops')} · ${trust.collabs} ${$t('app.components.CreatorCards.collabs', 'collaborations')}`}</Text>
    </Card></Section> : null}
    {mapOn && map.length ? <Section title={$t('app.components.CreatorCards.map', 'Made together')}>
      {map.map(p => <Card key={p.id} style={{ marginBottom: 8 }} onPress={() => navigation.push('CreatorProfile', { id: p.id })}>
        <Row icon="users" title={p.name} sub={`${p.handle} · ${p.drops} ${$t('app.components.CreatorCards.together', 'together')}`} />
      </Card>)}
    </Section> : null}
  </>;
}

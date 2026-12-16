// L1538 (OFF): Creator Trust Card and Collab Map on a creator's profile, read-only, from what the server already stores.
// Each shows only when its own admin switch is on (features.creatorTrustCard / features.collabMap); nothing is invented.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { View } from 'react-native';
import { Card, Row, Section, Tag } from './UI';
import { T } from '../theme/tokens';
import { KIND } from '../lib/special';

export function CreatorCards({ handle, navigation }: { handle?: string; navigation: any }) {
  const trustOn = useConfig(c => (c.cfg.features as any).creatorTrustCard === true);
  const mapOn = useConfig(c => (c.cfg.features as any).collabMap === true);
  const special = useConfig(c => (c.cfg.features as any).specialAccounts === true); const [badges, setBadges] = useState<{ name: string; kind: string }[]>([]);
  const [trust, setTrust] = useState<any>(null); const [map, setMap] = useState<any[]>([]);
  const h = (handle ?? '').replace(/^@/, '');
  useEffect(() => {
    if (!h || !online()) return;
    if (trustOn) call<any>('GET', `/people/${encodeURIComponent(h)}/trust-card`).then(setTrust).catch(() => setTrust(null));
    if (mapOn) call<any>('GET', `/people/${encodeURIComponent(h)}/collab-map`).then(r => setMap(r.items ?? [])).catch(() => setMap([]));
    if (special) call<any>('GET', `/people/${encodeURIComponent(h)}/special`).then(r => setBadges(r.badges ?? [])).catch(() => setBadges([]));
  }, [h, trustOn, mapOn, special]);
  return <>
    {special && badges.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{badges.map(b => <Tag key={b.name + b.kind} label={`${b.name} · ${$t('app.screens.SpecialAccounts.k_' + b.kind, KIND[b.kind] ?? b.kind)}`} />)}</View> : null}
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

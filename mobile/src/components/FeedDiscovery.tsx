// Stream preferences: posts from your state (features.locationDiscovery) and in the languages you read (features.feedLanguages), both OFF. Server: /me/discovery.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Chip, Row, Section, ToggleRow } from './UI';
import { IN_STATES } from '../lib/india';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { saver } from '../lib/saver';

type Disc = { available: boolean; useLocation: boolean; state: string | null; profileState?: string | null; note: string; languagesAvailable?: boolean; langs?: string[]; languages?: { code: string; name: string }[] };
export function FeedDiscovery({ fail }: { fail: (e: any) => void }) {
  const [d, setD] = useState<Disc | null>(null); const get = () => call<Disc>('GET', '/me/discovery'); const no = useRef(fail); no.current = fail;
  useEffect(() => { let live = true; get().then(x => { if (live) setD(x); }).catch(() => {}); return () => { live = false; }; }, []);
  const keep = useRef(saver<Disc>({ set: setD, load: get, fail: e => no.current(e) })).current;
  const [pick, setPick] = useState(false);
  if (!d) return null; const mine = d.langs ?? []; const used = d.state || d.profileState || null; const choosing = d.useLocation && (pick || !used);
  const flip = (c: string) => keep(() => call<Disc>('PUT', '/me/discovery', { langs: mine.includes(c) ? mine.filter(x => x !== c) : [...mine, c] }));
  return <>
    {d.languagesAvailable ? <Section title={$t("app.components.FeedDiscovery.languages", "Languages you read")}><Card>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(d.languages ?? []).map(l => <Chip key={l.code} label={l.name} active={mine.includes(l.code)} onPress={() => flip(l.code)} />)}</View>
      <Text style={[T.small, { marginTop: 8 }]}>{mine.length ? $t("app.components.FeedDiscovery.some", "Posts in these languages come first.") : $t("app.components.FeedDiscovery.all", "None chosen: posts in every language.")}</Text></Card></Section> : null}
    {d.available ? <Section title={$t("app.components.FeedDiscovery.place", "Near you")}><Card>
      <ToggleRow label={$t("app.components.FeedDiscovery.state", "More posts from my state")} value={d.useLocation} onChange={v => keep(() => call<Disc>('PUT', '/me/discovery', { useLocation: v, state: d.state }))} />
      {d.useLocation && used && !pick ? <Row title={$t("app.components.FeedDiscovery.your_state", "Your state")} sub={IN_STATES.find(s => s.code === used)?.name ?? used} onPress={() => setPick(true)} /> : null}
      {choosing ? <><Text style={[T.body, { marginBottom: 8 }]}>{$t("app.components.FeedDiscovery.pick_state", "Choose your state")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{IN_STATES.map(s => <Chip key={s.code} label={s.name} active={used === s.code} onPress={() => { setPick(false); keep(() => call<Disc>('PUT', '/me/discovery', { useLocation: true, state: s.code })); }} />)}</View></> : null}
      <Text style={T.small}>{d.note}</Text></Card></Section> : null}</>;
}

// Stream preferences: posts from your state (features.locationDiscovery) and in the languages you read (features.feedLanguages), both OFF. Server: /me/discovery.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { T } from '../theme/tokens';
import { Card, Chip, Section, ToggleRow } from './UI';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { saver } from '../lib/saver';

type Disc = { available: boolean; useLocation: boolean; state: string | null; note: string; languagesAvailable?: boolean; langs?: string[]; languages?: { code: string; name: string }[] };
export function FeedDiscovery({ fail }: { fail: (e: any) => void }) {
  const [d, setD] = useState<Disc | null>(null); const get = () => call<Disc>('GET', '/me/discovery'); const no = useRef(fail); no.current = fail;
  useEffect(() => { let live = true; get().then(x => { if (live) setD(x); }).catch(() => {}); return () => { live = false; }; }, []);
  const keep = useRef(saver<Disc>({ set: setD, load: get, fail: e => no.current(e) })).current;
  if (!d) return null; const mine = d.langs ?? [];
  const flip = (c: string) => keep(() => call<Disc>('PUT', '/me/discovery', { langs: mine.includes(c) ? mine.filter(x => x !== c) : [...mine, c] }));
  return <>
    {d.languagesAvailable ? <Section title={$t("app.components.FeedDiscovery.languages", "Languages you read")}><Card>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(d.languages ?? []).map(l => <Chip key={l.code} label={l.name} active={mine.includes(l.code)} onPress={() => flip(l.code)} />)}</View>
      <Text style={[T.small, { marginTop: 8 }]}>{mine.length ? $t("app.components.FeedDiscovery.some", "Posts in these languages come first.") : $t("app.components.FeedDiscovery.all", "None chosen: posts in every language.")}</Text></Card></Section> : null}
    {d.available ? <Section title={$t("app.components.FeedDiscovery.place", "Near you")}><Card>
      <ToggleRow label={$t("app.components.FeedDiscovery.state", "More posts from my state")} value={d.useLocation} onChange={v => keep(() => call<Disc>('PUT', '/me/discovery', { useLocation: v, state: d.state }))} />
      <Text style={T.small}>{d.note}</Text></Card></Section> : null}</>;
}

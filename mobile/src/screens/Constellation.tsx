// R167-04 VibeConstellation (tab vibeloop7): my Glow interests and the people who chose the same ones (GET /constellation). features.vibeConstellation (strict OFF)
// and the person's own off, asked by the server; it never lists somebody a minor may not meet.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { Mo } from '../lib/motionKit';
import { Card, Header, LoadState, Row, Screen } from '../components/UI';
import { S, T } from '../theme/tokens';
import { constellationOn, stars, type StarGraph } from '../lib/vibeModules';
export { constellationOn };

type Graph = StarGraph;

export function Constellation({ navigation }: any) {
  const on = useConfig(s => constellationOn(s.cfg.features));
  const [g, setG] = useState<Graph | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<Graph>('GET', '/constellation').then(setG).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const list = g ? stars(g) : [];
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.Constellation.title", "Constellation")} sub={$t("app.screens.Constellation.sub", "People who share your interests")} />
    {!on ? <Text style={T.small}>{$t("app.screens.Constellation.off", "Constellation isn't available right now.")}</Text>
      : <LoadState offline={!online()} loading={!g && !err} err={g ? null : err} onRetry={load} empty={g && !list.length ? $t("app.screens.Constellation.empty", "Pick some interests to see your constellation.") : null} {...nextStep({ route: 'FeedPrefs', title: $t('app.next.interests', 'Choose interests') })} />}
    {on ? list.map(s => <Mo key={s.id} motionKey="glow.interest_chips" trigger={s.people.length}><Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{s.label}</Text>
      {s.people.length ? <View>{s.people.map(p => <Row key={p.id} icon="user" title={p.name} sub={'@' + p.handle.replace(/^@/, '')} onPress={() => navigation.navigate('VibeId', { id: p.id })} />)}</View>
        : <Text style={T.small}>{$t("app.screens.Constellation.nobody_yet", "Nobody else here yet.")}</Text>}
    </Card></Mo>) : null}
    {on && g?.moreMayExist === true ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Constellation.more", "More people may share these interests.")}</Text> : null}
  </Screen>;
}

// The social engines that have a page of their own (owner 26 Dec 2026). One route, one page for each `kind`; without a kind, the list of those that are on.
// Each has its own admin switch (all OFF, backend app/social_engines.py) and is checked here, so an old link never opens one that is off.
import React from 'react';
import { Text } from 'react-native';
import { useSwitch, t as $t } from '../lib/config';
import { C, T } from '../theme/tokens';
import { Card, Header, Row, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { AutoCollage } from '../components/engines/AutoCollage';
import { MirrorLens } from '../components/engines/MirrorLens';
import { PhotoBooth } from '../components/engines/PhotoBooth';
const K = 'app.screens.Engines.';
export type EnginePage = { key: string; title: string; sub: string; icon: any; page: React.ComponentType<any>; /** it scrolls or drags by itself */ own?: boolean };
export const enginePages = (): EnginePage[] => [
  { key: 'photoBooth', title: $t(K + 'booth', 'Photo booth'), sub: $t(K + 'booth_sub', 'A strip of photos with your words on it'), icon: 'camera', page: PhotoBooth },
  { key: 'autoCollage', title: $t(K + 'collage', 'Collage'), sub: $t(K + 'collage_sub', 'Your photos laid out by themselves'), icon: 'layers', page: AutoCollage },
  { key: 'mirrorLens', title: $t(K + 'mirror', 'Mirror lens'), sub: $t(K + 'mirror_sub', 'A photo folded into a turning pattern'), icon: 'image', page: MirrorLens },
];
function Page({ e, ...p }: any) { const on = useSwitch(e.key); const Body = e.page; return <Screen scroll={!e.own}><Header title={e.title} />{on ? <Body {...p} /> : <OffNote text={$t(K + 'off', 'It opens here when it is switched on.')} />}</Screen>; }
function Line({ e, navigation }: { e: EnginePage; navigation: any }) { return useSwitch(e.key) ? <Row icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.push('Engines', { kind: e.key })} /> : null; }
export function Engines({ navigation, route }: any) {
  const all = enginePages(); const e = all.find(x => x.key === route?.params?.kind); if (e) return <Page key={e.key} e={e} navigation={navigation} route={route} />;
  return <Screen><Header title={$t(K + 'title', 'Fun with photos and friends')} /><Text style={[T.small, { color: C.inkSoft, marginBottom: 8 }]}>{$t(K + 'why', 'Small things to make and play. Nothing is posted until you say so.')}</Text><Card>{all.map(x => <Line key={x.key} e={x} navigation={navigation} />)}</Card></Screen>;
}

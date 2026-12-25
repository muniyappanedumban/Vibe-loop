// CAT10K M054.A02 feature tour: five short cards about what LoopVib already does, each with a button that opens the
// real screen. No fake promises — every card points at something that works today. Skip any time.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn } from '../components/UI';
import { useConfig } from '../lib/config';
import { sideOpen } from '../lib/sides';
import { switchModule } from '../components/ModuleSwitch';

const ALL: { title: string; body: string; cta: string; go: (n: any) => void }[] = [
  { title: 'Glow and Hush', body: 'Glow is your public side — Posts, videos and Loops. Hush is private chats and calls with the people you choose. Switch between them any time.', cta: 'Open Hush', go: n => switchModule(n, 'chat') },
  { title: 'Your Stream, your rules', body: 'Mix, Circle and Fresh (newest first). Tune it in Feed preferences, or mark things “Not interested”.', cta: 'Feed preferences', go: n => n.navigate('FeedPrefs') },
  { title: 'Make something', body: 'Share a post, record a video, or start a Loop. Studio tools trim, caption and add music.', cta: 'Create', go: n => n.navigate('Main', { screen: 'Create' }) },
  { title: 'Stay safe', body: 'Block, report and two-factor sign-in live in one place, with tips and account recovery.', cta: 'Safety centre', go: n => n.navigate('SafetyCentre') },
  { title: 'Help is here', body: 'Search the Help Centre, or ask Saathi. A person on our team can take over when you need one.', cta: 'Help Centre', go: n => n.navigate('ContentHub') },
];

export function FeatureTour({ navigation }: any) {
  const both = useConfig(s => sideOpen(s.cfg.modules, 'social') && sideOpen(s.cfg.modules, 'chat')); const glow = useConfig(s => sideOpen(s.cfg.modules, 'social')); const CARDS = ALL.slice(both ? 0 : glow ? 1 : 3);   // the first card is about the two sides, the next two about Glow
  const [i, setI] = useState(0); const c = CARDS[i]; const last = i === CARDS.length - 1;
  return (
    <Screen>
      <Header title={$t("app.screens.FeatureTour.quick_tour", "Quick tour")} sub={`${i + 1} of ${CARDS.length}`} />
      <Card style={{ minHeight: 220, justifyContent: 'center' }}>
        <Text style={T.h2}>{c.title}</Text>
        <Text style={[T.body, { marginTop: S.sm }]}>{c.body}</Text>
        <Btn small kind="ghost" title={c.cta} style={{ marginTop: S.md, alignSelf: 'flex-start' }} onPress={() => c.go(navigation)} />
      </Card>
      <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 6, marginVertical: S.md }}>{CARDS.map((_, k) => <View key={k} style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: k === i ? C.violet : C.line }} />)}</View>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {i > 0 ? <Btn kind="ghost" title={$t("app.screens.FeatureTour.back", "Back")} onPress={() => setI(i - 1)} /> : <Btn kind="ghost" title={$t("app.screens.FeatureTour.skip", "Skip")} onPress={() => navigation.goBack()} />}
        <Btn title={last ? 'Done' : 'Next'} onPress={() => (last ? navigation.goBack() : setI(i + 1))} style={{ flex: 1 }} />
      </View>
    </Screen>
  );
}

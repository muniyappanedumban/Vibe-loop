// RAJI 1.0 help on a module's own screen (owner 22 Dec control pass, vl5): "Ask RAJI" (as the top menu's door: RjiSupport with this
// screen's name) and "Talk to RAJI" (the voice page). Each shows only while its own switches are on; nothing at all otherwise.
import React from 'react';
import { View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { openRoute } from '../lib/guard';
import { talkOn } from '../screens/RajiTalk';
import { Btn } from './UI';
import { S } from '../theme/tokens';

export function RajiHelpRow({ screen }: { screen: string }) {
  const ask = useConfig(s => (s.cfg.features as any).rji === true && (s.cfg.features as any).rjiEverywhere === true);
  const talk = useConfig(s => talkOn(s.cfg.features));
  if (!ask && !talk) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
    {ask ? <Btn small kind="ghost" icon="spark" title={$t('app.components.RajiHelpRow.ask', 'Ask RAJI')} onPress={() => openRoute('RjiSupport', { screen })} /> : null}
    {talk ? <Btn small kind="ghost" icon="spark" title={$t('app.components.RajiHelpRow.talk', 'Talk to RAJI')} onPress={() => openRoute('RajiTalk')} /> : null}
  </View>;
}

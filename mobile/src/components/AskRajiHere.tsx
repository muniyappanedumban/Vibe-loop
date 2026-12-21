// "Ask RAJI" on a module page (owner 22 Dec): opens the one RAJI screen, which also has hold-to-talk for the voice assistant.
// Shown only while RAJI is on (rji + rajiAsk + its section) and the module's own switch is on; otherwise nothing, no empty box.
import React from 'react';
import { useNavigation } from '@react-navigation/native';
import { Btn } from './UI';
import { sectionOn } from '../lib/sectionSwitches';
import { t as $t, useConfig } from '../lib/config';

export function AskRajiHere({ about, on = true }: { about: string; on?: boolean }) {
  const nav = useNavigation<any>();
  const raji = useConfig(c => sectionOn('RajiAsk', c.cfg.features as any) && (c.cfg.features as any).rajiAsk === true && (c.cfg.features as any).rji === true);
  if (!raji || !on) return null;
  return <Btn small kind="ghost" icon="spark" title={$t('app.raji.ask_here', 'Ask RAJI')} onPress={() => nav.navigate('RajiAsk', { text: about })} />;
}

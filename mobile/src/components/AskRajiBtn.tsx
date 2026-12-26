// "Ask RAJI" on a module's screen (owner 22 Dec: RAJI 1.0 help on each module). Shown only while RAJI is on (raji01 + rji, and on the web
// the person's own RAJI switch); opens RajiAsk with a starting question about this screen. The voice entry is inside RajiAsk.
import React from 'react';
import { useNavigation } from '@react-navigation/native';
import { t as $t, useSwitch } from '../lib/config';
import { useRajiHere } from '../lib/rajiHere';
import { Btn } from './UI';

export function AskRajiBtn({ about }: { about: string }) {
  const nav = useNavigation<any>(); const a = useSwitch('raji01'), b = useSwitch('rji'), here = useRajiHere(); const on = a && b && here;
  if (!on) return null;
  return <Btn small kind="ghost" icon="spark" title={$t('app.components.AskRajiBtn.ask', 'Ask RAJI')} onPress={() => nav.navigate('RajiAsk', { text: about })} style={{ alignSelf: 'flex-start' }} />;
}

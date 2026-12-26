// The person's own switch for the light mode on a weak signal (features.lowSignal, OFF): by itself, always, or never. Look & accessibility, under the battery mode. Kept on this phone, for each account by itself.
import React, { useEffect } from 'react';
import { Text } from 'react-native';
import { choiceOf, type Choice } from '../engines/signalRules';
import { useKept } from '../engines/keep';
import { t as $t, useSwitch } from '../lib/config';
import { setSignalPref, useLightSignal } from '../lib/lowSignal';
import { T } from '../theme/tokens';
import { Card, Choices } from './UI';

const K = 'app.components.LightSignal.';
/** Mounted once in App: hands the kept choice to lib/lowSignal. Draws nothing. */
export function LightSignalHost() { return useSwitch('lowSignal') ? <Host /> : null; }
function Host() { const [c, , ready] = useKept<Choice>('signal', 'auto', choiceOf); useEffect(() => { if (ready) setSignalPref(c); }, [c, ready]); return null; }
export function LightSignalCard() { return useSwitch('lowSignal') ? <Mine /> : null; }
function Mine() {
  const [c, put] = useKept<Choice>('signal', 'auto', choiceOf), light = useLightSignal();
  const options = [{ key: 'auto' as const, label: $t(K + 'auto', 'By itself') }, { key: 'on' as const, label: $t(K + 'on', 'Always light') }, { key: 'off' as const, label: $t(K + 'off', 'Off') }];
  return <Card style={{ marginTop: 12 }}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'When the signal is weak')}</Text>
    <Text style={[T.small, { marginVertical: 6 }]}>{$t(K + 'why', 'Pictures come small and get sharp when you open them, videos wait for a tap, and what you send goes in small pieces that go on where they stopped.')}</Text>
    <Choices options={options} value={c} onChange={k => { put(k); setSignalPref(k); }} /><Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{light ? $t(K + 'now_on', 'LoopVib is light at the moment.') : $t(K + 'now_off', 'The signal is good: everything comes in full.')}</Text></Card>;
}

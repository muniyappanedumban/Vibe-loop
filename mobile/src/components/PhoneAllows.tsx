// What the phone lets us do (features.phoneAllows, OFF; owner 27 Dec, newest pattern): camera, microphone, notices and place in one list, on the privacy page.
// It asks only when the person taps Allow. A phone that no longer asks opens its own settings; there each one can be taken back.
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Linking, Platform, Text } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { AudioModule } from 'expo-audio';
import * as Notifications from 'expo-notifications';
import { Btn, Row, Section } from './UI';
import { Card } from './CompactCard';
import type { IconName } from './Icon';
import { t as $t, useSwitch } from '../lib/config';
import { opening } from '../lib/ownWindow';
import { allowPush } from '../lib/push';
import { askPlace } from '../lib/placePerm';
import { S, T } from '../theme/tokens';

type Ans = { granted: boolean; canAskAgain?: boolean };
type One = { key: string; icon: IconName; title: string; why: string; get: () => Promise<Ans>; ask: () => Promise<unknown> };
const place = () => require('expo-location');
const LIST = (): One[] => [
  { key: 'camera', icon: 'camera', title: $t('app.components.PhoneAllows.camera', 'Camera'), why: $t('app.components.PhoneAllows.camera_why', 'To take photos and films, and for video calls'), get: () => ImagePicker.getCameraPermissionsAsync(), ask: () => ImagePicker.requestCameraPermissionsAsync() },
  { key: 'mic', icon: 'mic', title: $t('app.components.PhoneAllows.mic', 'Microphone'), why: $t('app.components.PhoneAllows.mic_why', 'For voice notes, films and calls'), get: () => AudioModule.getRecordingPermissionsAsync(), ask: () => AudioModule.requestRecordingPermissionsAsync() },
  { key: 'notices', icon: 'bell', title: $t('app.components.PhoneAllows.notices', 'Notifications'), why: $t('app.components.PhoneAllows.notices_why', 'So a call can ring and a message is seen'), get: () => Notifications.getPermissionsAsync(), ask: () => allowPush() },
  { key: 'place', icon: 'pin', title: $t('app.components.PhoneAllows.place', 'Place'), why: $t('app.components.PhoneAllows.place_why', 'Only for things that need where you are'), get: () => place().getForegroundPermissionsAsync(), ask: () => askPlace(place()) }];

export function PhoneAllows() { return useSwitch('phoneAllows') && Platform.OS !== 'web' ? <Inner /> : null; }
function Inner() {
  const [got, setGot] = useState<Record<string, Ans>>({}); const [busy, setBusy] = useState(false); const list = LIST();
  const look = useCallback(() => { for (const o of LIST()) o.get().then(a => setGot(g => ({ ...g, [o.key]: a }))).catch(() => {}); }, []);
  useEffect(() => { look(); const s = AppState.addEventListener('change', v => { if (v === 'active') look(); }); return () => s.remove(); }, [look]);      // back from the phone's settings: read again
  const settings = () => { opening(); Linking.openSettings().catch(() => {}); };
  const tap = async (o: One) => { const a = got[o.key]; if (busy) return; if (a?.granted || (a?.canAskAgain === false && o.key !== 'notices')) return settings();
    setBusy(true); opening(); try { await o.ask(); } catch { /* the line keeps saying what the phone answers */ } finally { setBusy(false); look(); } };
  return <Section title={$t('app.components.PhoneAllows.title', 'What the phone lets us do')}><Card>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.PhoneAllows.sub', 'We ask only when you need it. You can take each one back.')}</Text>
    {list.map(o => got[o.key] ? <Row key={o.key} icon={o.icon} title={o.title} sub={`${got[o.key].granted ? $t('app.components.PhoneAllows.on', 'Allowed') : $t('app.components.PhoneAllows.off', 'Not allowed')} · ${o.why}`}
      right={<Btn small kind={got[o.key].granted ? 'ghost' : 'prism'} disabled={busy} title={got[o.key].granted ? $t('app.components.PhoneAllows.change', 'Change') : $t('app.components.PhoneAllows.allow', 'Allow')} onPress={() => void tap(o)} />} /> : null)}
  </Card></Section>;
}

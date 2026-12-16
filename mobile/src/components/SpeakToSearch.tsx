/** Search by speaking (features.voiceSearch, OFF): hold, say it, let go. The phone itself makes the words; no sound leaves it. Not shown where the phone can't do that. */
import React, { useMemo, useState } from 'react';
import { Platform, Pressable } from 'react-native';
import { Icon } from './Icon';
import { useHearMe } from './RajiCallLayer';
import { useShownLang, useSwitch, t as $t } from '../lib/config';
import { C } from '../theme/tokens';

const can = () => { if (Platform.OS === 'web') return false; try { return require('expo-speech-recognition').ExpoSpeechRecognitionModule?.supportsOnDeviceRecognition?.() === true; } catch { return false; } };
const ask = async () => { try { return (await require('expo-speech-recognition').ExpoSpeechRecognitionModule.requestPermissionsAsync())?.granted === true; } catch { return false; } };
export function SpeakToSearch({ onWords }: { onWords: (t: string) => void }) {
  const on = useSwitch('voiceSearch'); const able = useMemo(() => on && can(), [on]); const [hold, setHold] = useState(false); const lang = useShownLang();
  const down = React.useRef(false);
  useHearMe(hold && able, `${lang}-IN`, t => onWords(t.replace(/[.?!\u0964]+$/, '').slice(0, 80)));
  if (!able) return null;
  return <Pressable accessibilityRole="button" accessibilityLabel={$t('app.components.SpeakToSearch.hold', 'Hold and say what you look for')} accessibilityState={{ busy: hold }} hitSlop={12}
    onPressIn={() => { down.current = true; ask().then(ok => { if (ok && down.current) setHold(true); }); }} onPressOut={() => { down.current = false; setTimeout(() => { if (!down.current) setHold(false); }, 700); }}
    style={{ padding: 4, borderRadius: 14, backgroundColor: hold ? C.violetSoft : 'transparent' }}><Icon name="mic" size={18} color={hold ? C.violet : C.inkSoft} /></Pressable>;
}

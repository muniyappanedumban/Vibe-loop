/** Search by speaking (features.voiceSearch, OFF): hold, say it, let go. The phone itself makes the words; no sound leaves it. Not shown where the phone can't do that. */
import { vsp } from '../theme/tokens';
import React, { useMemo, useState } from 'react';
import { Platform, Pressable } from 'react-native';
import { Icon } from './Icon';
import { useHearMe } from './RajiCallLayer';
import { useShownLang, useSwitch, t as $t } from '../lib/config';
import { helpHear } from '../lib/hearHelp';
import type { Deaf } from '../lib/speechLang';
import { C } from '../theme/tokens';

const can = () => { if (Platform.OS === 'web') return false; try { return require('expo-speech-recognition').ExpoSpeechRecognitionModule?.supportsOnDeviceRecognition?.() === true; } catch { return false; } };
const ask = async () => { try { return (await require('expo-speech-recognition').ExpoSpeechRecognitionModule.requestPermissionsAsync())?.granted === true; } catch { return false; } };
/** `say`: the same hold-and-speak for another place (RAJI's "empty my head"), which has its own switch and takes more words. */
export function SpeakToSearch({ onWords, say }: { onWords: (t: string) => void; say?: { label: string; max: number } }) {
  const sw = useSwitch('voiceSearch'), on = !!say || sw; const able = useMemo(() => on && can(), [on]); const [hold, setHold] = useState(false); const lang = useShownLang();
  const down = React.useRef(false); const cannot = (why: Deaf) => { down.current = false; setHold(false); helpHear(why, `${lang}-IN`); };
  useHearMe(hold && able, `${lang}-IN`, t => onWords(t.replace(/[.?!\u0964]+$/, '').slice(0, say?.max ?? 80)), undefined, cannot);
  if (!able) return null;
  return <Pressable accessibilityRole="button" accessibilityLabel={say?.label ?? $t('app.components.SpeakToSearch.hold', 'Hold and say what you look for')} accessibilityState={{ busy: hold }} hitSlop={12}
    onPressIn={() => { down.current = true; ask().then(ok => { if (!ok) cannot('microphone'); else if (down.current) setHold(true); }); }} onPressOut={() => { down.current = false; setTimeout(() => { if (!down.current) setHold(false); }, 700); }}
    style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', padding: vsp(4), borderRadius: 14, backgroundColor: hold ? C.violetSoft : 'transparent' }}><Icon name="mic" size={say ? 24 : 18} color={hold ? C.violet : C.inkSoft} /></Pressable>;
}

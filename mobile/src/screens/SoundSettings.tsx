// Settings > Sound and picture: the person's own choices, inside what the admin allows (lib/clearSound).
import React, { useEffect, useRef, useState } from 'react';
import { View } from 'react-native';
import { createAudioPlayer, type AudioPlayer } from 'expo-audio';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { checkSound, cleanNote } from '../lib/soundNative';
import { Text } from 'react-native';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { CheckLines, type Check } from '../components/MediaChecks';
import { Screen, Header, Card, ToggleRow, Btn } from '../components/UI';
import { SoundControls, hasControls, hasWatch } from '../components/SoundControls';
import { setSound, useSound } from '../lib/soundPrefs';
import { S, T } from '../theme/tokens';

export function SoundSettings() {
  const [c, p] = useSound(); const side = useConfig(x => (x.cfg.features as any).videosSideVolume === true && (x.cfg.features as any).videoControls === true); const any = hasControls(c, true) || !!c?.notes || hasWatch(c);
  return <Screen><Header title={$t('app.screens.SoundSettings.title', 'Sound and picture')} sub={$t('app.screens.SoundSettings.sub', 'Kept on this phone')} />
    {!any && !c?.rji && !side ? <Text style={T.small}>{$t('app.screens.SoundSettings.off', 'These settings are not available right now.')}</Text> : null}
    {c && any ? <Card><SoundControls c={c} p={p} place="all" /></Card> : null}
    {side ? <Card style={{ marginTop: S.md }}><ToggleRow label={$t('app.screens.SoundSettings.bar', 'Show the volume bar on Videos')} value={p.bar} onChange={v => setSound({ ...p, bar: v })} /></Card> : null}
    {c?.notes && c.compare && p.notes ? <Card style={{ marginTop: S.md }}><NoteTry /></Card> : null}
    {c?.rji ? <Card style={{ marginTop: S.md }}><ToggleRow label={$t('app.screens.SoundSettings.rji', 'RAJI may change my sound')} value={p.rji} onChange={v => setSound({ ...p, rji: v })} />
      <Text style={T.small}>{$t('app.screens.SoundSettings.rji_note', 'RAJI always asks first. You tap yes or no.')}</Text></Card> : null}
  </Screen>;
}

const K = 'app.screens.SoundSettings.';
/** Screen 45: record a few words, then hear them as recorded and cleaned (features.clearNotes + soundCompare). Nothing is sent or kept. */
function NoteTry() {
  const [pair, setPair] = useState<{ raw: string; clean: string } | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const may = useSwitch('soundCheck'); const [checks, setChecks] = useState<Check[]>([]);
  const pl = useRef<AudioPlayer | null>(null); useEffect(() => () => { pl.current?.remove(); }, []);
  const rec = useVoiceRecorder(async f => { setBusy(true); setChecks([]); if (may) checkSound(f.uri).then(setChecks, () => {}); try { setPair({ raw: f.uri, clean: await cleanNote(f.uri, false) }); } finally { setBusy(false); } }, setErr, 15);
  const hear = (uri: string) => { pl.current?.remove(); pl.current = createAudioPlayer(uri); pl.current.play(); };
  return <View style={{ gap: S.sm }}>
    <Text style={T.body}>{$t(K + 'try_title', 'Hear a voice note before and after cleaning')}</Text>
    <Text style={T.small}>{$t(K + 'try_note', 'Say a few words. Nothing is sent or kept. Turn cleaning off above to send voice notes in original quality.')}</Text>
    <Btn small kind={rec.on ? 'danger' : 'ghost'} icon="mic" disabled={busy} title={rec.on ? $t(K + 'try_stop', 'Stop') : busy ? $t(K + 'try_busy', 'Cleaning...') : $t(K + 'try_rec', 'Record up to 15 seconds')} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />
    {pair ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t(K + 'try_raw', 'As recorded')} onPress={() => hear(pair.raw)} /><Btn small kind="ghost" title={$t(K + 'try_clean', 'Cleaned')} onPress={() => hear(pair.clean)} /></View> : null}
    {pair && pair.clean === pair.raw ? <Text style={T.small}>{$t(K + 'try_same', 'Cleaning could not run just now, so both sound the same.')}</Text> : null}
    {checks.length ? <CheckLines checks={checks} /> : null}
    {err ? <Text style={T.small}>{err}</Text> : null}
  </View>;
}

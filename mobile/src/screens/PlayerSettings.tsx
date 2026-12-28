// Settings > Player: the person's own on and off, inside what the admin allows; and videos kept on this phone. A part that is off is not drawn.
import React from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { t as $t } from '../lib/config';
import { Btn, Card, Header, Screen, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Icon } from '../components/Icon';
import { isSound, titleOf, type Item, type Prefs } from '../lib/playing';
import { forget, play, setPrefs, usePlayerCfg, usePlaying } from '../lib/playingNow';
import { clock } from '../lib/playerState';
import { canTv } from '../lib/tv';
import { flash } from '../lib/flash';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.PlayerSettings.';
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'The player is not available right now.')} of={of} /></Screen>;

export function PlayerSettings({ navigation }: any) {
  const c = usePlayerCfg(); const p = usePlaying(s => s.prefs); const title = $t(K + 'title', 'Player'); if (!c) return <Off title={title} of={['inAppPlayer', 'playerEverywhere']} />;
  const rows: [keyof Prefs, boolean, string, string?][] = [
    ['clean', !!c.clean, $t(K + 'clean', 'Hide the buttons while a video plays'), $t(K + 'clean_note', 'In Videos they go after a moment. Touch the screen to see them again.')],
    ['tapPause', !!c.tapPause, $t(K + 'tap_pause', 'Double tap to pause and play'), $t(K + 'tap_pause_note', 'Off: a double tap gives a heart, as before.')],
    ['background', c.background, $t(K + 'background', 'Keep playing in the background'), $t(K + 'background_note', 'With the phone locked, or another app open.')],
    ['window', c.window, $t(K + 'window', 'Small window over other apps')],
    ['calls', c.calls, $t(K + 'calls', 'Play during LoopVib calls'), $t(K + 'calls_note', 'Use headphones, or the other person may hear it through your microphone.')],
    ['resume', true, $t(K + 'resume', 'Carry on from where I stopped')],
    ['next', c.next, $t(K + 'next', 'Show what to play next')], ['autoNext', true, $t(K + 'auto_next', 'Play the next one by itself')],
    ['wifiHd', true, $t(K + 'wifi_hd', 'HD on Wi-Fi only'), $t(K + 'wifi_hd_note', 'Saves mobile data. A size you pick yourself is always used.')],
    ['tv', !!c.tv && (Platform.OS === 'ios' || canTv()), $t(K + 'tv', 'Play on a TV'), $t(K + 'tv_note', 'A button in the player. It looks for a TV only when you press it.')],
    ['raji', c.raji, $t(K + 'raji', 'RAJI may change the player'), $t(K + 'raji_note', 'RAJI always asks first. You tap yes or no.')]];
  return <Screen><Header title={title} sub={$t(K + 'sub', 'Kept on this phone')} />
    <Card>{rows.filter(r => r[1]).map(([k, , l, n]) => <View key={k} style={{ marginBottom: S.sm }}><ToggleRow label={l} value={p[k]} onChange={v => setPrefs({ [k]: v })} />{n ? <Text style={T.small}>{n}</Text> : null}</View>)}</Card>
    <View style={{ gap: S.sm, marginTop: S.md }}>{c.openWith ? <Btn title={$t(K + 'phone_videos', 'Videos and songs on this phone')} onPress={() => navigation.navigate('PhoneVideos')} /> : null}
      <Btn kind="ghost" title={$t(K + 'sound', 'Sound and picture')} onPress={() => navigation.navigate('SoundSettings')} /></View>
  </Screen>;
}

export function PhoneVideos() {
  const c = usePlayerCfg(); const { recent, places } = usePlaying(); const title = $t(K + 'phone_title', 'On this phone'); if (!c?.openWith) return <Off title={title} of={['inAppPlayer', 'playerEverywhere', 'playerOpenWith']} />;
  const choose = async () => {
    try {
      const r = await DocumentPicker.getDocumentAsync({ type: ['video/*', 'audio/*'], multiple: true, copyToCacheDirectory: Platform.OS !== 'android' }); if (r.canceled || !r.assets?.length) return;
      const list: Item[] = r.assets.map(a => ({ key: `phone:${a.name}:${a.size ?? 0}`, uri: a.uri, title: titleOf(a.name), kind: isSound(a.name, a.mimeType) ? 'audio' : 'video', phone: true })); play(list[0], list);
    } catch { flash($t(K + 'not_opened', 'The files could not be opened. Please try again.'), 'err'); }
  };
  return <Screen><Header title={title} sub={$t(K + 'phone_sub', 'Files stay on your phone. Nothing is sent to us.')} />
    <Btn title={$t(K + 'choose', 'Choose videos or songs')} onPress={choose} />
    {recent.length ? <><Text style={[T.h3, { marginTop: S.lg }]}>{$t(K + 'recent', 'Played before')}</Text>
      <Card style={{ marginTop: S.sm }}>{recent.map(x => <View key={x.key} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 56 }}>
        <Pressable accessibilityRole="button" accessibilityLabel={x.title} onPress={() => play(x, recent)} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: S.md }}><Icon name={x.kind === 'audio' ? 'wave' : 'play'} size={22} color={C.ink} />
          <View style={{ flex: 1 }}><Text numberOfLines={2} style={T.body}>{x.title}</Text>{places[x.key] ? <Text style={T.small}>{$t(K + 'from', 'Carry on from')} {clock(places[x.key][0])}</Text> : null}</View></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'remove', 'Remove from this list')}: ${x.title}`} onPress={() => forget(x.key)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={18} color={C.inkSoft} /></Pressable></View>)}</Card>
      <Btn small kind="ghost" title={$t(K + 'clear', 'Clear this list')} onPress={() => forget()} style={{ marginTop: S.sm }} /></> : <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'empty', 'What you play from your phone is listed here, only on this phone.')}</Text>}
  </Screen>;
}

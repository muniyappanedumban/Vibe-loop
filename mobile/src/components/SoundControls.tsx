// Clear sound and picture: the one set of controls, used by the call panel and by Settings. A control whose switch is off is not drawn.
import React from 'react';
import { Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { modeNow, nudge, stepVolume, volumeLimit, volumeNow, watchTune, withMode, MIN_VOLUME, type SoundCfg, type SoundPrefs, type Tone } from '../lib/clearSound';
import { setSound, useSound } from '../lib/soundPrefs';
import { can, knowsHeadset, openMicModes, setStrong, strongWaits, useHeadset } from '../lib/soundNative';
import { Btn, Chip, Segmented, ToggleRow } from './UI';
import { ChatIcon } from '../chat/ChatIcon';
import { MoModal } from '../lib/motion';
import { C, S, R, T, vfs } from '../theme/tokens';

const K = 'app.components.SoundControls.';
/** A + or − button that says out loud what it changes. */
export function Step({ sign, label, disabled, onPress }: { sign: string; label: string; disabled?: boolean; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!disabled }} disabled={disabled} onPress={onPress}
    style={{ width: 48, height: 48, borderRadius: R.pill, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center', opacity: disabled ? 0.4 : 1 }}><Text style={T.h2}>{sign}</Text></Pressable>;
}
export function Choice<V extends string>({ title, note, options, value, onChange }: { title: string; note?: string; options: { key: V; label: string }[]; value: V; onChange: (v: V) => void }) {
  return <View style={{ gap: S.xs }}><Text style={T.h3}>{title}</Text>{note ? <Text style={T.small}>{note}</Text> : null}<Segmented options={options} value={value} onChange={onChange} /></View>;
}
/** The five bands by name, each with + and −. Used while watching and while editing. */
export function Bands({ eq, onChange }: { eq: number[]; onChange: (eq: number[]) => void }) {
  const names = [$t(K + 'deep', 'Deep bass'), $t(K + 'bass', 'Bass'), $t(K + 'middle', 'Middle'), $t(K + 'voice', 'Voice'), $t(K + 'treble', 'Treble')];
  return <>{names.map((n, i) => <View key={n} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{n}</Text>
    <Step sign="−" label={`${n}: ${$t(K + 'lower', 'lower')}`} disabled={eq[i] <= -8} onPress={() => onChange(nudge(eq, i, -1))} /><Text style={[T.body, { width: 52, textAlign: 'center' }]}>{$t("app.components.SoundControls.n_db", "{n} dB").replace('{n}', () => `${eq[i]! > 0 ? '+' : ''}${eq[i]}`)}</Text>
    <Step sign="+" label={`${n}: ${$t(K + 'higher', 'higher')}`} disabled={eq[i] >= 8} onPress={() => onChange(nudge(eq, i, 1))} /></View>)}</>;
}
/** place: what is open now; 'all' = the Settings page. speaker: the sound comes from the loudspeaker now. live: a call is on (a phone's own microphone setting starts with the next call). */
export function SoundControls({ c, p, speaker = false, live = false, video = true, place = 'call' }: { c: SoundCfg; p: SoundPrefs; speaker?: boolean; live?: boolean; video?: boolean; place?: 'call' | 'watch' | 'all' }) {
  const now = volumeNow(c, p, speaker), top = volumeLimit(c.range, speaker); const web = Platform.OS === 'web';
  const h = useHeadset(); const call = place !== 'watch', watch = place !== 'call' && !!c.watch && can.watch; const w = watchTune(c, p, h), wTop = volumeLimit(c.range, h === 'none');
  React.useEffect(() => { setStrong(c, p); }, [c, p.clean]);   // kept by the phone for its next start: Travel mode and the admin switch count too
  const wStep = (by: 1 | -1) => setSound({ ...p, watchVolume: Math.max(MIN_VOLUME, Math.min(wTop, w.volume + by * c.range.volumeStep)) });
  return <View style={{ gap: S.lg }}>
    {c.modes ? <Choice title={$t(K + 'mode', 'Sound mode')} note={p.mode === 'travel' ? $t(K + 'travel_note', 'For trains, buses and bikes: strongest clean-up, louder speech.') : undefined} value={p.mode} onChange={m => setSound(withMode(p, m))}
      options={[{ key: 'normal', label: $t(K + 'normal', 'Normal') }, { key: 'headphones', label: $t(K + 'headphones', 'Headset') }, { key: 'travel', label: $t(K + 'travel', 'Travel') }]} /> : null}
    {c.modes && c.headset && knowsHeadset ? <View style={{ gap: S.xs }}>{place === 'all' ? <ToggleRow label={$t(K + 'auto_headset', 'Use Headset mode when one is connected')} value={p.auto} onChange={v => setSound({ ...p, auto: v })} /> : null}
      {h !== 'none' && modeNow(c, p, h) === 'headphones' ? <Text accessibilityLiveRegion="polite" style={T.small}>{$t(K + 'headset_on', 'A headset is connected: Headset mode is on.')}</Text> : null}</View> : null}
    {c.place && (call ? c.boost && !web : watch) ? <View style={{ gap: S.xs }}><Choice title={$t(K + 'place', 'Noise control')} note={$t(K + 'place_note', 'How loud is it around you? Voices get louder and clearer to match.')} value={p.place} onChange={v => setSound({ ...p, place: v, volume: null, watchVolume: null })}
      options={[{ key: 'quiet', label: $t(K + 'quiet', 'Quiet') }, { key: 'busy', label: $t(K + 'busy', 'Busy') }, { key: 'loud', label: $t(K + 'very_loud', 'Very loud') }]} />
      {h !== 'none' ? <Text style={T.small}>{$t(K + 'headset_anc', 'If your headphones can block outside noise, turn that on from the headphones too. Only they can do it.')}</Text> : null}</View> : null}
    {c.calls && call ? <Choice title={$t(K + 'clean', 'Clean my voice')} note={c.strong && p.clean === 'strong' && strongWaits() ? $t(K + 'strong_restart', 'Strong starts after you close the app and open it again.') : live && !web && !(c.strong && can.calls) ? $t(K + 'next_call', 'A change here starts with your next call.') : $t(K + 'clean_note', 'Less background noise for the other person.')} value={p.clean} onChange={v => setSound({ ...p, clean: v })}
      options={[{ key: 'off', label: $t(K + 'off', 'Off') }, { key: 'normal', label: $t(K + 'normal', 'Normal') }, { key: 'strong', label: $t(K + 'strong', 'Strong') }]} /> : null}
    {c.calls && c.strong && call && live && can.micModes && p.clean === 'strong' ? <Btn small kind="ghost" title={$t(K + 'isolation', 'Choose Voice Isolation')} onPress={openMicModes} /> : null}
    {c.notes && place === 'all' ? <View style={{ gap: S.xs }}><ToggleRow label={$t(K + 'notes', 'Clean my voice notes')} value={p.notes} onChange={v => setSound({ ...p, notes: v })} />
      <Text style={T.small}>{can.notes ? $t(K + 'notes_phone', 'Done on this phone before the note is sent.') : $t(K + 'notes_server', 'Done on our server before the note is sent; we keep no copy. Not in encrypted chats.')}</Text></View> : null}
    {c.boost && !web && call ? <View style={{ gap: S.xs }}><Text style={T.h3}>{$t(K + 'volume', 'Call volume')}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
        <Step sign="−" label={$t(K + 'softer', 'Softer')} disabled={now <= MIN_VOLUME} onPress={() => setSound({ ...p, volume: stepVolume(c, p, speaker, -1) })} />
        <Text accessibilityLiveRegion="polite" style={[T.h2, { minWidth: 76, textAlign: 'center' }]}>{now}%</Text>
        <Step sign="+" label={$t(K + 'louder', 'Louder')} disabled={now >= top} onPress={() => setSound({ ...p, volume: stepVolume(c, p, speaker, 1) })} /></View>
      {now > 150 ? <Text accessibilityRole="alert" style={T.small}>{$t(K + 'loud', 'Very loud sound can harm your hearing. Keep it short.')}</Text> : null}</View> : null}
    {watch ? <View style={{ gap: S.sm }}><Text style={T.h3}>{$t(K + 'tone', 'Equaliser for videos and stories')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{([['flat', $t(K + 'as_made', 'As made')], ['bass', $t(K + 'more_bass', 'More bass')], ['speech', $t(K + 'clear_speech', 'Clear speech')], ['theatre', $t(K + 'theatre', 'Theatre')], ['night', $t(K + 'night', 'Night')], ['own', $t(K + 'own', 'My own')]] as [Tone, string][]).map(([k, l]) =>
        <Chip key={k} label={l} active={p.tone === k} onPress={() => setSound({ ...p, tone: k })} />)}</View>
      {p.tone === 'own' ? <Bands eq={p.own} onChange={own => setSound({ ...p, own })} /> : null}
      <Text style={T.h3}>{$t(K + 'watch_volume', 'Video volume')}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Step sign="−" label={$t(K + 'softer', 'Softer')} disabled={w.volume <= MIN_VOLUME} onPress={() => wStep(-1)} />
        <Text accessibilityLiveRegion="polite" style={[T.h2, { minWidth: 76, textAlign: 'center' }]}>{w.volume}%</Text><Step sign="+" label={$t(K + 'louder', 'Louder')} disabled={w.volume >= wTop} onPress={() => wStep(1)} /></View>
      {w.volume > 150 ? <Text accessibilityRole="alert" style={T.small}>{$t(K + 'loud', 'Very loud sound can harm your hearing. Keep it short.')}</Text> : null}</View> : null}
    {c.picture && video ? <Choice title={$t(K + 'picture', 'Picture')} note={p.picture === 'clear' ? $t(K + 'more_data', 'Uses more data.') : undefined} value={p.picture} onChange={v => setSound({ ...p, picture: v })}
      options={[{ key: 'auto', label: $t(K + 'auto', 'Auto') }, { key: 'clear', label: $t(K + 'clearest', 'Clearest') }, { key: 'save', label: $t(K + 'save', 'Save data') }]} /> : null}
  </View>;
}
/** Is there anything to show? On the web a call's volume stays with the computer. */
/** For a video or a story: only with something that changes it on this phone. */
export const hasWatch = (c: SoundCfg | null) => !!c && ((!!c.watch && can.watch) || c.picture);
export const hasControls = (c: SoundCfg | null, video: boolean) => !!c && (c.modes || c.calls || (c.boost && Platform.OS !== 'web') || (c.picture && video));

export function SoundSheet({ open, onClose, ...rest }: { open: boolean; onClose: () => void } & Parameters<typeof SoundControls>[0]) {
  return <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose}>
    <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close sound')} onPress={onClose} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.4)' }} />
    <View style={{ backgroundColor: C.bg, borderTopLeftRadius: R.lg, borderTopRightRadius: R.lg, padding: S.xl, gap: S.lg, maxHeight: '80%' }}>
      <Text accessibilityRole="header" style={T.h2}>{$t(K + 'title', 'Sound')}</Text><ScrollView style={{ flexShrink: 1 }}><SoundControls {...rest} /></ScrollView><Btn title={$t(K + 'done', 'Done')} onPress={onClose} />
    </View></MoModal>;
}

/** The round Sound button on a video or a story, and its panel. onOpen: a story stops while the panel is open. */
export function WatchSound({ style, onOpen, label }: { style?: any; onOpen?: (open: boolean) => void; /** a word under the button, as the other rail buttons have */ label?: string }) {
  const [c, p] = useSound(); const [open, setOpen] = React.useState(false); if (!c || !hasWatch(c)) return null;
  const go = (v: boolean) => { setOpen(v); onOpen?.(v); };
  const btn = <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'title', 'Sound')} onPress={() => go(true)}
    style={[{ width: 44, height: 44, borderRadius: R.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.4)' }, style]}><ChatIcon name="tune" size={20} color="#fff" /></Pressable>;
  return <>{label ? <View style={{ alignItems: 'center', gap: S.xs }}>{btn}<Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12), textShadowColor: 'rgba(0,0,0,0.7)', textShadowRadius: 4 }}>{label}</Text></View> : btn}
    <SoundSheet open={open} onClose={() => go(false)} c={c} p={p} place="watch" /></>;
}
/** The same panel for a page that has its own speaker button: the More menu opens it. open = undefined: nothing to set. */
export function useWatchSheet(): { open?: () => void; panel: React.ReactNode } {
  const [c, p] = useSound(); const [open, setOpen] = React.useState(false); if (!c || !hasWatch(c)) return { panel: null };
  return { open: () => setOpen(true), panel: <SoundSheet open={open} onClose={() => setOpen(false)} c={c} p={p} place="watch" /> };
}
/** Search: previews stay silent; one line says that a mode is on and opens its page. */
export function SoundModeBar({ navigation }: { navigation: any }) {
  const [c, p] = useSound(); const h = useHeadset(); const m = c ? modeNow(c, p, h) : 'normal'; if (m === 'normal') return null;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.sm }}><Text style={[T.small, { flex: 1 }]}>{m === 'travel' ? $t(K + 'bar_travel', 'Travel sound is on') : $t(K + 'bar_headset', 'Headset sound is on')}</Text>
    <Btn small kind="ghost" title={$t(K + 'change', 'Change')} onPress={() => navigation.navigate('SoundSettings')} /></View>;
}

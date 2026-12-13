// Clear sound and picture: the one set of controls, used by the call panel and by Settings. A control whose switch is off is not drawn.
import React from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { stepVolume, volumeLimit, volumeNow, withMode, MIN_VOLUME, type SoundCfg, type SoundPrefs } from '../lib/clearSound';
import { setSound } from '../lib/soundPrefs';
import { Btn, Segmented } from './UI';
import { MoModal } from '../lib/motion';
import { C, S, R, T } from '../theme/tokens';

const K = 'app.components.SoundControls.';
/** A + or − button that says out loud what it changes. */
export function Step({ sign, label, disabled, onPress }: { sign: string; label: string; disabled?: boolean; onPress: () => void }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!disabled }} disabled={disabled} onPress={onPress}
    style={{ width: 48, height: 48, borderRadius: R.pill, borderWidth: 1, borderColor: C.line, alignItems: 'center', justifyContent: 'center', opacity: disabled ? 0.4 : 1 }}><Text style={T.h2}>{sign}</Text></Pressable>;
}
export function Choice<V extends string>({ title, note, options, value, onChange }: { title: string; note?: string; options: { key: V; label: string }[]; value: V; onChange: (v: V) => void }) {
  return <View style={{ gap: S.xs }}><Text style={T.h3}>{title}</Text>{note ? <Text style={T.small}>{note}</Text> : null}<Segmented options={options} value={value} onChange={onChange} /></View>;
}
/** speaker: the sound comes from the loudspeaker now. live: a call is on (a phone's own microphone setting starts with the next call). */
export function SoundControls({ c, p, speaker = false, live = false, video = true }: { c: SoundCfg; p: SoundPrefs; speaker?: boolean; live?: boolean; video?: boolean }) {
  const now = volumeNow(c, p, speaker), top = volumeLimit(c.range, speaker); const web = Platform.OS === 'web';
  return <View style={{ gap: S.lg }}>
    {c.modes ? <Choice title={$t(K + 'mode', 'Sound mode')} note={p.mode === 'travel' ? $t(K + 'travel_note', 'For trains, buses and bikes: strongest clean-up, louder speech.') : undefined} value={p.mode} onChange={m => setSound(withMode(p, m))}
      options={[{ key: 'normal', label: $t(K + 'normal', 'Normal') }, { key: 'headphones', label: $t(K + 'headphones', 'Headphones') }, { key: 'travel', label: $t(K + 'travel', 'Travel') }]} /> : null}
    {c.calls ? <Choice title={$t(K + 'clean', 'Clean my voice')} note={live && !web ? $t(K + 'next_call', 'A change here starts with your next call.') : $t(K + 'clean_note', 'Less background noise for the other person.')} value={p.clean} onChange={v => setSound({ ...p, clean: v })}
      options={[{ key: 'off', label: $t(K + 'off', 'Off') }, { key: 'normal', label: $t(K + 'normal', 'Normal') }, { key: 'strong', label: $t(K + 'strong', 'Strong') }]} /> : null}
    {c.boost && !web ? <View style={{ gap: S.xs }}><Text style={T.h3}>{$t(K + 'volume', 'Call volume')}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
        <Step sign="−" label={$t(K + 'softer', 'Softer')} disabled={now <= MIN_VOLUME} onPress={() => setSound({ ...p, volume: stepVolume(c, p, speaker, -1) })} />
        <Text accessibilityLiveRegion="polite" style={[T.h2, { minWidth: 76, textAlign: 'center' }]}>{now}%</Text>
        <Step sign="+" label={$t(K + 'louder', 'Louder')} disabled={now >= top} onPress={() => setSound({ ...p, volume: stepVolume(c, p, speaker, 1) })} /></View>
      {now > 150 ? <Text accessibilityRole="alert" style={T.small}>{$t(K + 'loud', 'Very loud sound can harm your hearing. Keep it short.')}</Text> : null}</View> : null}
    {c.picture && video ? <Choice title={$t(K + 'picture', 'Picture')} note={p.picture === 'clear' ? $t(K + 'more_data', 'Uses more data.') : undefined} value={p.picture} onChange={v => setSound({ ...p, picture: v })}
      options={[{ key: 'auto', label: $t(K + 'auto', 'Auto') }, { key: 'clear', label: $t(K + 'clearest', 'Clearest') }, { key: 'save', label: $t(K + 'save', 'Save data') }]} /> : null}
  </View>;
}
/** Is there anything to show? On the web a call's volume stays with the computer. */
export const hasControls = (c: SoundCfg | null, video: boolean) => !!c && (c.modes || c.calls || (c.boost && Platform.OS !== 'web') || (c.picture && video));

export function SoundSheet({ open, onClose, ...rest }: { open: boolean; onClose: () => void } & Parameters<typeof SoundControls>[0]) {
  return <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose}>
    <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close sound')} onPress={onClose} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.4)' }} />
    <View style={{ backgroundColor: C.bg, borderTopLeftRadius: R.lg, borderTopRightRadius: R.lg, padding: S.xl, gap: S.lg }}>
      <Text accessibilityRole="header" style={T.h2}>{$t(K + 'title', 'Sound')}</Text><SoundControls {...rest} /><Btn title={$t(K + 'done', 'Done')} onPress={onClose} />
    </View></MoModal>;
}

// Making a video: less noise, an equaliser and a clearer picture. Done on our server when the video is made (backend clear_sound.py).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { BASS, SPEECH, flat, nudge, pictureSteps, sameEq, type Noise } from '../lib/clearSound';
import { useSound } from '../lib/soundPrefs';
import { Chip } from './UI';
import { Choice, Step } from './SoundControls';
import { S, T } from '../theme/tokens';

const K = 'app.components.CleanVideo.';
export type CleanEdit = { noise?: Noise; eq?: number[]; picture?: number };
export function CleanVideo({ edit, onChange }: { edit: CleanEdit; onChange: (e: CleanEdit) => void }) {
  const [c] = useSound(); const [more, setMore] = useState(false); if (!c || (!c.edit && !c.picture)) return null;
  const names = [$t(K + 'deep', 'Deep bass'), $t(K + 'bass', 'Bass'), $t(K + 'middle', 'Middle'), $t(K + 'voice', 'Voice'), $t(K + 'treble', 'Treble')]; const eq = edit.eq ?? flat();
  return <View style={{ gap: S.md, marginTop: S.md }}>
    {c.edit ? <><Choice<Noise> title={$t(K + 'noise', 'Background noise')} value={edit.noise ?? 'off'} onChange={noise => onChange({ noise })}
      options={[{ key: 'off', label: $t(K + 'keep', 'Keep') }, { key: 'less', label: $t(K + 'less', 'Less') }, { key: 'least', label: $t(K + 'least', 'Least') }]} />
      <Text style={T.h3}>{$t(K + 'equaliser', 'Equaliser')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
        <Chip label={$t(K + 'as_is', 'As recorded')} active={sameEq(eq, flat())} onPress={() => onChange({ eq: undefined })} />
        <Chip label={$t(K + 'more_bass', 'More bass')} active={sameEq(eq, BASS)} onPress={() => onChange({ eq: BASS })} />
        <Chip label={$t(K + 'clear_speech', 'Clear speech')} active={sameEq(eq, SPEECH)} onPress={() => onChange({ eq: SPEECH })} />
        <Chip label={$t(K + 'own', 'My own')} active={more} onPress={() => setMore(!more)} /></View>
      {more ? names.map((n, i) => <View key={n} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{n}</Text>
        <Step sign="−" label={`${n}: ${$t(K + 'lower', 'lower')}`} disabled={eq[i] <= -8} onPress={() => onChange({ eq: nudge(eq, i, -1) })} /><Text style={[T.body, { width: 52, textAlign: 'center' }]}>{eq[i] > 0 ? '+' : ''}{eq[i]} dB</Text>
        <Step sign="+" label={`${n}: ${$t(K + 'higher', 'higher')}`} disabled={eq[i] >= 8} onPress={() => onChange({ eq: nudge(eq, i, 1) })} /></View>) : null}</> : null}
    {c.picture ? <><Text style={T.h3}>{$t(K + 'clear_picture', 'Clear picture')}</Text><Text style={T.small}>{$t(K + 'picture_note', 'Less grain, brighter and sharper. 100% suits most videos.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{pictureSteps(c.range).map(v => <Chip key={v} label={v ? `${v}%` : $t(K + 'picture_off', 'Off')} active={(edit.picture ?? 0) === v} onPress={() => onChange({ picture: v })} />)}</View></> : null}
    <Text style={T.small}>{$t(K + 'where', 'Done on our server when the video is made. Your own file stays as it is.')}</Text>
  </View>;
}

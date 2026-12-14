// Making a video: less noise, an equaliser and a clearer picture. Done on our server when the video is made (backend clear_sound.py).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { BASS, SPEECH, flat, pictureSteps, sameEq, type Noise } from '../lib/clearSound';
import { useSound } from '../lib/soundPrefs';
import { Chip } from './UI';
import { Bands, Choice } from './SoundControls';
import { HearBoth } from './HearBoth';
import { S, T } from '../theme/tokens';

const K = 'app.components.CleanVideo.';
export type CleanEdit = { noise?: Noise; eq?: number[]; picture?: number };
export function CleanVideo({ edit, onChange, file }: { edit: CleanEdit & { trimStart?: number }; file?: { uri: string; mime?: string; name?: string } | null; onChange: (e: CleanEdit) => void }) {
  const [c] = useSound(); const [more, setMore] = useState(false); if (!c || (!c.edit && !c.picture)) return null;
  const eq = edit.eq ?? flat();
  return <View style={{ gap: S.md, marginTop: S.md }}>
    {c.edit ? <><Choice<Noise> title={$t(K + 'noise', 'Background noise')} value={edit.noise ?? 'off'} onChange={noise => onChange({ noise })}
      options={[{ key: 'off', label: $t(K + 'keep', 'Keep') }, { key: 'less', label: $t(K + 'less', 'Less') }, { key: 'least', label: $t(K + 'least', 'Least') }]} />
      <Text style={T.h3}>{$t(K + 'equaliser', 'Equaliser')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
        <Chip label={$t(K + 'as_is', 'As recorded')} active={sameEq(eq, flat())} onPress={() => onChange({ eq: undefined })} />
        <Chip label={$t(K + 'more_bass', 'More bass')} active={sameEq(eq, BASS)} onPress={() => onChange({ eq: BASS })} />
        <Chip label={$t(K + 'clear_speech', 'Clear speech')} active={sameEq(eq, SPEECH)} onPress={() => onChange({ eq: SPEECH })} />
        <Chip label={$t(K + 'own', 'My own')} active={more} onPress={() => setMore(!more)} /></View>
      {more ? <Bands eq={eq} onChange={v => onChange({ eq: v })} /> : null}</> : null}
    {c.picture ? <><Text style={T.h3}>{$t(K + 'clear_picture', 'Clear picture')}</Text><Text style={T.small}>{$t(K + 'picture_note', 'Less grain, brighter and sharper. 100% suits most videos.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{pictureSteps(c.range).map(v => <Chip key={v} label={v ? `${v}%` : $t(K + 'picture_off', 'Off')} active={(edit.picture ?? 0) === v} onPress={() => onChange({ picture: v })} />)}</View></> : null}
    {c.compare && file ? <HearBoth key={file.uri} file={file} edit={edit} /> : null}
    <Text style={T.small}>{$t(K + 'where', 'Done on our server when the video is made. Your own file stays as it is.')}</Text>
  </View>;
}

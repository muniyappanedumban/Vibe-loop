// Item 30 Creator Bridge (features.creatorBridge, OFF): the creators of a Drop made together. Names show only after each said yes.
// The author asks people (up to 5) and can take them off; anyone named can take themselves off.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T, S } from '../theme/tokens';
import { Card, Btn, Chip, Field } from './UI';
import { call, useSession } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { bridgeHandles } from '../lib/bridgeHandles';

type P = { id: string; handle: string; name: string };
const at = (h: string) => '@' + String(h).replace(/^@/, '');

export function CreatorBridge({ postId, mine, navigation, show }: { postId: string; mine: boolean; navigation: any; show: (m: string, k?: any) => void }) {
  const on = useConfig(c => (c.cfg.features as any).creatorBridge === true); const me = useSession(s => s.activeId);
  const [d, setD] = useState<{ creators: P[]; asked?: P[]; max?: number } | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { setD(null); if (on) call<any>('GET', `/posts/${postId}/bridge`).then(setD).catch(() => {}); }, [postId, on]);
  if (!on || !d || (!mine && !d.creators.length)) return null;
  const all = [...d.creators, ...(d.asked ?? [])];
  const save = (handles: string[]) => { setBusy(true); call<any>('PUT', `/posts/${postId}/bridge`, { handles }).then(r => { setD(r); setText(''); show($t('app.components.CreatorBridge.saved', 'Saved. New names are asked first')); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const leave = () => call('DELETE', `/posts/${postId}/bridge/me`).then(() => { setD(x => x && { ...x, creators: x.creators.filter(c => c.id !== me) }); show($t('app.components.CreatorBridge.left', 'Your name is off this Drop')); }).catch(e => show(e.message, 'err'));
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={T.h3}>{$t('app.components.CreatorBridge.title', 'Made together')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>
        {d.creators.map(c => <Chip key={c.id} label={`${c.name} ${at(c.handle)}`} onPress={() => navigation.navigate('CreatorProfile', { id: c.id })} />)}
        {(d.asked ?? []).map(c => <Chip key={c.id} label={`${at(c.handle)} · ${$t('app.components.CreatorBridge.asked', 'asked')}`} />)}
      </View>
      {d.creators.some(c => c.id === me) && !mine ? <Btn small kind="ghost" title={$t('app.components.CreatorBridge.leave', 'Take my name off')} onPress={leave} style={{ marginTop: S.sm }} /> : null}
      {mine ? <>
        <Field label={$t('app.components.CreatorBridge.add', 'Add creators by @ID (up to 5)')} value={text} onChangeText={setText} autoCapitalize="none" />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          <Btn small disabled={busy || !text.trim()} title={$t('app.components.CreatorBridge.ask', 'Ask them')} onPress={() => save(bridgeHandles([...all.map(c => c.handle), text].join(' '), d.max ?? 5))} />
          {all.length ? <Btn small kind="ghost" disabled={busy} title={$t('app.components.CreatorBridge.clear', 'Remove everyone')} onPress={() => save([])} /> : null}
        </View>
      </> : null}
    </Card>
  );
}

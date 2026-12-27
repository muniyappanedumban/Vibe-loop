// A person's own looks (features.sfCustomTemplates, off): the words and drawings they placed, kept under a name and put back with one tap. Only they see them.
import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { T, vsp } from '../theme/tokens';
import { Btn, Chip, Field } from './UI';
import { call, online } from '../lib/api';
import { t as $t } from '../lib/config';
import { ownPieces } from '../lib/magicLooks';
import type { Layer } from '../lib/layers';

const K = 'app.components.OwnLooks.';
type Look = { id: string; name: string; layers: Layer[] };
type P = { list: Layer[]; active: string | null; put: (key: string, next: Layer[]) => void; onError: (m: string) => void; dark?: boolean };
export function OwnLooks({ list, active, put, onError, dark }: P) {
  const [d, setD] = useState<{ items: Look[]; max: number } | null>(null), [bad, setBad] = useState(false), [name, setName] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!online()) return; setBad(false); call<{ items: Look[]; max: number }>('GET', '/smart-filters/mine').then(setD).catch(() => setBad(true)); }, []);
  useEffect(load, [load]);
  const go = (m: 'POST' | 'DELETE', path: string, body?: object) => { setBusy(true); call<{ items: Look[]; max: number }>(m, path, body).then(r => { setD(r); setName(null); }).catch(e => onError(e?.message || $t(K + 'failed', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  if (bad) return <Btn small kind="ghost" title={$t(K + 'again', 'My looks did not load. Try again')} onPress={load} />;
  if (!d) return null;
  const pieces = ownPieces(list), chosen = d.items.find(x => x.id === active);
  if (!d.items.length && !pieces.length) return null;
  return <View style={{ marginTop: vsp(8), gap: 8 }}>
    <Text style={[T.tiny, dark && { color: '#FFFFFF' }]}>{$t(K + 'title', 'My looks')}</Text>
    {d.items.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{d.items.map(x => <Chip key={x.id} label={x.name} active={active === x.id} onPress={() => put(x.id, x.layers)} />)}</ScrollView> : null}
    {chosen ? <Btn small kind="ghost" disabled={busy} title={$t(K + 'remove', 'Remove this look from my looks')} onPress={() => go('DELETE', `/smart-filters/mine/${chosen.id}`)} />
      : pieces.length && d.items.length < d.max ? (name === null ? <Btn small kind="ghost" title={$t(K + 'keep', 'Keep this as my look')} onPress={() => setName('')} />
        : <View style={{ gap: 8 }}><Field label={$t(K + 'name', 'Name of the look')} value={name} onChangeText={setName} maxLength={40} />
          <Btn small disabled={busy || !name.trim()} title={$t(K + 'save', 'Save the look')} onPress={() => go('POST', '/smart-filters/mine', { name: name.trim(), layers: pieces })} /></View>) : null}
  </View>;
}

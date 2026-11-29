// Recall (EM-14-009): Drops you viewed recently, newest first. Only you see this list; clearing it doesn't change
// anyone's view counts. Posts that were removed, archived or made private disappear on their own.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { ago } from '../lib/util';
import { useRefreshable } from '../lib/refreshScope';

export function Recall({ navigation }: any) {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const fetchData = () => call<any[]>('GET', '/me/recently-viewed').then(setRows);
  useRefreshable(() => fetchData().then(() => setErr(null)), rows != null);
  const load = () => { if (!online()) return setErr('Sign in to see what you viewed.'); setErr(null); fetchData().catch(e => setErr(e.message)); };
  useEffect(load, []);
  const clear = () => call('DELETE', '/me/recently-viewed').then(() => { setRows([]); show('Cleared'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Recall" sub="Drops you viewed recently · only you see this" />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>Nothing yet. Drops you open show up here.</Text> : <>
        {rows.map(p => <Card key={p.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('PostDetail', { id: p.id })}>
          <Text style={T.body} numberOfLines={3}>{p.text}</Text>
          <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{p.viewedAt ? `Viewed ${ago(p.viewedAt)}` : ''}</Text>
        </Card>)}
        <Btn kind="ghost" title="Clear Recall" onPress={clear} />
      </>}
    </Screen>{toast}</View>
  );
}

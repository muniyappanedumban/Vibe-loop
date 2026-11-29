// Archived Drops (EM-13-022): your posts hidden from everyone else. Bring one back and it returns with its original date.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

export function PostArchive() {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const fetchData = () => call<any[]>('GET', '/me/archive').then(setRows);
  useRefreshable(() => fetchData().then(() => setErr(null)), rows != null);
  const load = () => { if (!online()) return setErr('Sign in to see your archive.'); setErr(null); fetchData().catch(e => setErr(e.message)); };
  useEffect(load, []);
  const back = (id: string) => call('POST', `/posts/${id}/unarchive`).then(() => { setRows(r => (r ?? []).filter(x => x.id !== id)); show('Back on your profile'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Archive" sub="Drops only you can see" />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <Text style={T.small}>Nothing archived. Use “Archive” in a Drop's menu to hide it without deleting.</Text> :
        rows.map(p => <Card key={p.id} style={{ marginBottom: 8 }}>
          <Text style={T.body} numberOfLines={3}>{p.text}</Text>
          <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{new Date(p.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })} · {p.kind}</Text>
          <Btn small kind="ghost" title="Show on profile again" style={{ marginTop: 8 }} onPress={() => back(p.id)} />
        </Card>)}
    </Screen>{toast}</View>
  );
}

// Safe search (EM-13-098): leave sensitive-labelled posts and people out of Glow search. Always on for teen accounts.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Toggle, LoadError, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useRefreshable } from '../lib/refreshScope';

export function SafeSearch() {
  const [s, setS] = useState<{ available: boolean; on: boolean; locked: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const fetchData = () => call<any>('GET', '/me/safe-search').then(setS);
  useRefreshable(() => fetchData().then(() => setErr(null)), s != null);
  const load = () => { setErr(null); fetchData().catch(e => setErr(e.message)); };
  useEffect(load, []);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Safe search" sub="Keep sensitive posts and profiles out of your search results" />
      {err ? <LoadError msg={err} onRetry={load} /> : !s ? null : !s.available ? <Text style={T.small}>Safe search isn't switched on yet.</Text> :
        <Card>
          <Toggle label="Safe search" value={s.on} onChange={v => { if (s.locked) return show('Safe search stays on for teen accounts', 'err'); call<any>('PUT', '/me/safe-search', { on: v }).then(setS).catch(e => show(e.message, 'err')); }} />
          <Text style={[T.small, { marginTop: 8 }]}>{s.locked ? 'Always on for teen accounts.' : 'Moderators label sensitive content; with this on, it stays out of search. Your own posts always show to you.'}</Text>
        </Card>}
    </Screen>{toast}</View>
  );
}

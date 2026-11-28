// V2 F021 Library (vlq #371, features.library OFF by default) — the signed-in "video site" parts, same screen in the app and
// on the web app (/app/?s=MyLibrary). Built only on existing data: Subscriptions = Drops from people you follow
// (/feed/v2?mode=circle), History = your watched Drops (/me/library/history, clear any time), Saved = your saves,
// Watch later = your Save Stack collections. Follow buttons on each Drop use the existing follow endpoint.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { PostCard } from './Social';

type Tab = 'subs' | 'history' | 'saved';
export const useLibraryOn = () => useConfig(s => s.cfg.features.library === true);

export function MyLibrary({ navigation }: any) {
  const on = useLibraryOn(); const [tab, setTab] = useState<Tab>('subs'); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const { toast, show } = useToast();
  const load = useCallback(() => {
    setItems(null); setErr(null);
    const req = tab === 'subs' ? call<any>('GET', '/feed/v2?mode=circle').then(r => r.items ?? r) : call<any>('GET', tab === 'history' ? '/me/library/history' : '/me/library/saved').then(r => r.items);
    req.then(setItems).catch(e => { setErr(e.message); setItems([]); });
  }, [tab]);
  useEffect(() => { if (on) load(); }, [load, on]);
  if (!on) return <Screen><Header title="Library" /><Card><Text style={T.body}>Library isn't switched on right now.</Text></Card></Screen>;
  return (
    <Screen>
      <Header title="Library" sub="Subscriptions, history and saved Drops" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        <Chip label="Subscriptions" active={tab === 'subs'} onPress={() => setTab('subs')} />
        <Chip label="History" active={tab === 'history'} onPress={() => setTab('history')} />
        <Chip label="Saved" active={tab === 'saved'} onPress={() => setTab('saved')} />
        <Chip label="Watch later" onPress={() => navigation.navigate('SaveStack')} />
      </View>
      {tab === 'history' && items?.length ? <Btn small kind="ghost" title="Clear watch history" onPress={() => call('DELETE', '/me/library/history').then(() => { show('History cleared'); load(); }).catch(e => show(e.message, 'err'))} style={{ marginBottom: S.md }} /> : null}
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : items === null ? <Text style={T.small}>Loading…</Text>
        : !items.length ? <Card><Text style={T.body}>{tab === 'subs' ? 'Follow creators to see their new Drops here.' : tab === 'history' ? 'Drops you watch will show here. Only you can see this.' : 'Tap the bookmark on a Drop to save it.'}</Text></Card>
        : items.map(p => <PostCard key={p.id} p={p} navigation={navigation} />)}
      {toast}
    </Screen>
  );
}

// Topics tab header: follow a #topic, see and drop the ones you follow. Server is the truth (GET /me/topics).
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { call } from '../lib/api';
import { normTopic, withTopic } from '../lib/topics';
import { Chip, Field, Btn } from './UI';
import { T } from '../theme/tokens';
export function TopicsBar({ onChange, onError }: { onChange: () => void; onError: (m: string) => void }) {
  const [list, setList] = useState<string[] | null>(null); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { call<any>('GET', '/me/topics').then(r => setList(r.topics ?? [])).catch(e => { setList([]); onError(e.message); }); }, []);
  const add = async () => {
    const t = normTopic(txt); if (!t) return onError('Use a topic of 1-30 letters or numbers'); if (busy) return;
    setBusy(true); try { await call('POST', `/topics/${encodeURIComponent(t)}/follow`); setList(l => withTopic(l ?? [], t, true)); setTxt(''); onChange(); } catch (e: any) { onError(e.message); } finally { setBusy(false); }
  };
  const drop = async (t: string) => { if (busy) return; setBusy(true); try { await call('DELETE', `/topics/${encodeURIComponent(t)}/follow`); setList(l => withTopic(l ?? [], t, false)); onChange(); } catch (e: any) { onError(e.message); } finally { setBusy(false); } };
  return <View style={{ marginTop: 8 }}>
    <View style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-end' }}>
      <View style={{ flex: 1 }}><Field label={$t("app.components.TopicsBar.follow_a_topic", "Follow a topic")} value={txt} onChangeText={setTxt} placeholder="#coffee" autoCapitalize="none" autoCorrect={false} maxLength={31} onSubmitEditing={add} /></View>
      <Btn small title={$t("app.components.TopicsBar.follow", "Follow")} icon="plus" disabled={busy || !txt.trim()} onPress={add} style={{ marginBottom: 12 }} />
    </View>
    {list && list.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
      {list.map(t => <Chip key={t} label={`#${t}  ✕`} icon="hash" onPress={() => drop(t)} />)}</ScrollView>
      : list ? <Text style={T.small}>{$t("app.components.TopicsBar.follow_a_topic_to_see_drops_tagged_with_", "Follow a topic to see Drops tagged with it here, from everyone you're allowed to see.")}</Text> : null}
  </View>;
}

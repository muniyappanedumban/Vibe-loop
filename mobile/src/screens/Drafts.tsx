// Draftbox list: drafts saved from the composer on any of your devices. Tap to keep writing; delete what you don't need.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Tag, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { listDrafts, deleteDraft, Draft } from '../lib/drafts';
import { online } from '../lib/api';
import { useFeature } from '../lib/config';
import { ago } from '../lib/util';

const KIND: Record<string, string> = { post: 'Drop', thought: 'Thought', story: 'Blink' };

export function Drafts({ navigation }: any) {
  const on = useFeature('drafts'); const [d, setD] = useState<{ items: Draft[]; max: number } | null>(null); const [err, setErr] = useState(''); const { toast, show } = useToast();
  const load = () => listDrafts().then(setD).catch(e => setErr(e.message));
  useEffect(() => { if (on && online()) { const unsub = navigation.addListener?.('focus', load); load(); return unsub; } }, [on]);
  if (!on) return <Screen><Header title="Drafts" /><Text style={T.small}>Draft sync is switched off.</Text></Screen>;
  if (!online()) return <Screen><Header title="Drafts" /><Text style={T.small}>Go online to see drafts from all your devices.</Text></Screen>;
  const pull = () => listDrafts().then(r => { setD(r); setErr(""); });
  return (
    <View style={{ flex: 1 }}><Screen onRefresh={pull}>
      <Header title="Drafts" sub={d ? `${d.items.length} of ${d.max} · synced across your devices` : 'Loading…'} />
      {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      {d?.items.map(x => (
        <Card key={x.id} onPress={() => navigation.navigate('NewPost', { draftId: x.id, mode: x.kind })} style={{ marginBottom: S.md, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={{ flex: 1 }}>
            <View style={{ flexDirection: 'row', gap: 6, marginBottom: 6 }}><Tag label={KIND[x.kind] ?? x.kind} />{x.body?.pollQ ? <Tag label="POLL" color={C.ink} bg={C.line} /> : null}</View>
            <Text style={T.h3} numberOfLines={2}>{x.title || x.body?.pollQ || 'Untitled draft'}</Text>
            <Text style={[T.small, { marginTop: 4 }]}>Edited {ago(x.updatedAt)}{x.device ? ` · on ${x.device}` : ''}</Text>
          </View>
          <Pressable onPress={() => deleteDraft(x.id).then(() => { show('Draft deleted'); load(); }).catch(e => show(e.message, 'err'))} hitSlop={10} accessibilityRole="button" accessibilityLabel="Delete draft"><Icon name="trash" size={20} color={C.inkSoft} /></Pressable>
        </Card>))}
      {d && !d.items.length ? <Card style={{ alignItems: 'center', gap: 8 }}><Icon name="archive" size={28} color={C.inkSoft} /><Text style={T.h3}>No drafts</Text><Text style={[T.small, { textAlign: 'center' }]}>Start writing in Make — it saves here automatically.</Text></Card> : null}
    </Screen>{toast}</View>
  );
}

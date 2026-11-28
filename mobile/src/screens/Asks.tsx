// V2 F008 Community Questions + F012 Creator Requests (vlq #349). Both OFF until features.communityQuestions /
// features.creatorRequests are on. Ask (optionally a creator) → people vote → the creator answers with one of their Drops.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Segmented, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { useSocial } from '../store/useSocial';

type Ask = { id: string; kind: 'question' | 'request'; text: string; status: string; votes: number; voted: boolean; mine: boolean; answerPostId: string | null;
  author: { handle: string; name: string } | null; creator: { id: string; handle: string; name: string } | null };
export const useAsksOn = () => { const question = useConfig(s => s.cfg.features.communityQuestions === true); const request = useConfig(s => s.cfg.features.creatorRequests === true); return { question, request }; };

export function Asks({ navigation, route }: any) {
  const on = useAsksOn(); const creatorId: string | undefined = route?.params?.creatorId; const creatorName: string | undefined = route?.params?.creatorName;
  const [kind, setKind] = useState<'question' | 'request'>(route?.params?.kind ?? (on.question ? 'question' : 'request'));
  const [items, setItems] = useState<Ask[] | null>(null); const [text, setText] = useState(''); const [answering, setAnswering] = useState<string | null>(null);
  const { toast, show } = useToast(); const posts = useSocial(s => s.posts); const me = React.useMemo(() => posts.filter(p => p.by === 'me').slice(0, 12), [posts]);
  const load = useCallback(() => { setItems(null); call<Ask[]>('GET', `/asks?kind=${kind}${creatorId ? `&creatorId=${creatorId}` : ''}`).then(setItems).catch(e => { setItems([]); show(e.message, 'err'); }); }, [kind, creatorId]);
  useEffect(load, [load]);
  const submit = () => call<Ask>('POST', '/asks', { kind, creatorId, text }).then(() => { setText(''); show(kind === 'question' ? 'Question posted' : 'Request sent'); load(); }).catch(e => show(e.message, 'err'));
  const vote = (a: Ask) => call<Ask>(a.voted ? 'DELETE' : 'POST', `/asks/${a.id}/vote`).then(x => setItems(xs => xs?.map(y => y.id === x.id ? x : y) ?? null)).catch(e => show(e.message, 'err'));
  const answer = (a: Ask, postId: string) => call<Ask>('POST', `/asks/${a.id}/answer`, { postId }).then(x => { setAnswering(null); setItems(xs => xs?.map(y => y.id === x.id ? x : y) ?? null); show('Answer linked'); }).catch(e => show(e.message, 'err'));
  const allowed = on[kind];
  return (
    <Screen>
      <Header title={kind === 'question' ? 'Questions' : 'Requests'} sub={creatorName ? `For ${creatorName}` : 'Ask the community · answers are videos'} />
      {on.question && on.request ? <Segmented options={[{ key: 'question', label: 'Questions' }, { key: 'request', label: 'Requests' }]} value={kind} onChange={(k: any) => setKind(k)} /> : null}
      {!allowed ? <Card><Text style={T.body}>This isn't switched on right now.</Text></Card> : (kind === 'request' && !creatorId ? <Card style={{ marginTop: S.md }}><Text style={T.small}>To request content, open a creator's profile and tap Request.</Text></Card> :
        <Card style={{ marginTop: S.md }}>
          <Field label={kind === 'question' ? 'Your question' : 'What would you like them to make?'} value={text} onChangeText={setText} multiline maxLength={500} />
          <Btn small title={kind === 'question' ? 'Post question' : 'Send request'} disabled={text.trim().length < 10} onPress={submit} />
        </Card>)}
      {items === null ? <Text style={T.small}>Loading…</Text> : !items.length ? <Card style={{ marginTop: S.md }}><Text style={T.body}>Nothing here yet.</Text></Card> : items.map(a => (
        <Card key={a.id} style={{ marginTop: 10 }}>
          <Text style={{ fontWeight: '700' }}>{a.text}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>@{a.author?.handle?.replace(/^@/, '')}{a.creator ? ` → ${a.creator.name}` : ''} · {a.status === 'answered' ? 'answered ✓' : 'open'}</Text>
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
            <Chip label={`▲ ${a.votes}`} active={a.voted} onPress={() => vote(a)} />
            {a.answerPostId ? <Chip label="Watch answer" onPress={() => navigation.navigate('PostDetail', { id: a.answerPostId })} /> : null}
            {!a.answerPostId && !a.mine && me.length ? <Chip label="Answer with my Drop" active={answering === a.id} onPress={() => setAnswering(answering === a.id ? null : a.id)} /> : null}
          </View>
          {answering === a.id ? <View style={{ marginTop: 8 }}>{me.map(p => <Pressable key={p.id} onPress={() => answer(a, p.id)} style={{ paddingVertical: 8 }}><Text style={{ color: C.violet, fontWeight: '700' }} numberOfLines={1}>{p.text || p.id}</Text></Pressable>)}</View> : null}
        </Card>))}
      {toast}
    </Screen>
  );
}

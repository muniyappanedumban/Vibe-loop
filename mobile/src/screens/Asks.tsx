// Community Questions and Creator Requests (audit B/59; server: glow_asks.py). Ask, others vote, the answer is a public Drop.
// Switches: features.communityQuestions / features.creatorRequests (off).
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, Segmented, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { askPath, mayAnswer } from '../lib/glowFinds';
import { useGet } from '../lib/useGet';
import type { Post } from '../store/useSocial';
import { count } from '../lib/plural';

type Kind = 'question' | 'request'; type Who = { id: string; handle: string; name: string };
type Ask = { id: string; kind: Kind; text: string; status: string; votes: number; voted: boolean; mine: boolean; answerPostId: string | null; author: Who | null; creator: Who | null };

export function Asks({ navigation, route }: any) {
  const f = useConfig(s => s.cfg.features as any); const on = { question: f.communityQuestions === true, request: f.creatorRequests === true };
  const creatorId: string | undefined = route?.params?.creatorId; const name: string | undefined = route?.params?.creatorName; const me = useSession(s => s.activeId);
  const [kind, setKind] = useState<Kind>(route?.params?.kind ?? (on.question ? 'question' : 'request')); const { toast, show } = useToast();
  const { d, setD, err, load } = useGet<Ask[]>(askPath(kind, creatorId, me));
  const [text, setText] = useState(''); const [answering, setAnswering] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const own = useGet<{ items: Post[] }>(answering && me ? `/users/${me}/posts` : null); const drops = (own.d?.items ?? []).filter(p => (p.audience ?? 'public') === 'public').slice(0, 20);
  const run = async (go: () => Promise<any>, then: (r: any) => void) => { if (busy) return; setBusy(true); try { then(await go()); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const put = (x: Ask) => setD(xs => xs?.map(y => (y.id === x.id ? x : y)) ?? null);
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={kind === 'question' ? 'Questions' : creatorId ? 'Requests' : 'Requests for you'} sub={name ? `For ${name}` : 'Answers are posts'} />
    {on.question && on.request ? <Segmented options={[{ key: 'question', label: 'Questions' }, { key: 'request', label: 'Requests' }]} value={kind} onChange={k => { setKind(k); setAnswering(null); }} /> : null}
    {!on[kind] ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t("app.screens.Asks.this_isn_t_switched_on_right_now", "This isn't switched on right now.")}</Text></Card>
      : kind === 'request' && !creatorId ? <Card style={{ marginTop: S.md }}><Text style={T.small}>{$t("app.screens.Asks.to_ask_for_a_drop_open_a_creator_s_profi", "To ask for a Drop, open a creator's profile and tap Request a Drop.")}</Text></Card>
      : <Card style={{ marginTop: S.md }}>
        <Field label={kind === 'question' ? 'Your question' : 'What would you like them to make?'} value={text} onChangeText={setText} multiline maxLength={500} />
        <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.screens.Asks.everyone_can_see_this", "Everyone can see this.")}</Text>
        <Btn small title={kind === 'question' ? 'Post question' : 'Send request'} disabled={busy || !text.trim()} onPress={() => run(() => call('POST', '/asks', { kind, creatorId, text }), () => { setText(''); show(kind === 'question' ? 'Question posted' : 'Request sent'); load(); })} /></Card>}
    {d?.map(a => <Card key={a.id} style={{ marginTop: S.md }}>
      <Text style={T.h3}>{a.text}</Text>
      <Text style={[T.small, { marginVertical: S.sm }]}>{[a.author?.handle, a.creator ? `to ${a.creator.name}` : '', a.status === 'answered' ? 'answered' : 'open'].filter(Boolean).join(' · ')}</Text>
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>
        <Chip icon="heart" label={count(a.votes, $t("app.screens.Asks.vote_one", "vote"), $t("app.screens.Asks.vote_other", "votes"))} active={a.voted} onPress={() => run(() => call<Ask>(a.voted ? 'DELETE' : 'POST', `/asks/${a.id}/vote`), put)} />
        {a.answerPostId ? <Chip icon="play" label={$t("app.screens.Asks.see_the_answer", "See the answer")} onPress={() => navigation.navigate('PostDetail', { id: a.answerPostId })} /> : null}
        {on[a.kind] && mayAnswer(a, me) ? <Chip label={$t("app.screens.Asks.answer_with_my_drop", "Answer with my Drop")} active={answering === a.id} onPress={() => setAnswering(answering === a.id ? null : a.id)} /> : null}
        {a.mine ? <Chip icon="trash" label={$t("app.screens.Asks.take_back", "Take back")} onPress={() => run(() => call('DELETE', `/asks/${a.id}`), () => setD(xs => xs?.filter(y => y.id !== a.id) ?? null))} />
          : a.author ? <Chip icon="flag" label={$t("app.screens.Asks.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'user', id: a.author!.id } })} /> : null}
      </View>
      {answering === a.id ? drops.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>{drops.map(p => <Chip key={p.id} label={(p.text || 'Post').slice(0, 40)} onPress={() => run(() => call<Ask>('POST', `/asks/${a.id}/answer`, { postId: p.id }), x => { put(x); setAnswering(null); show('Answer added'); })} />)}</View>
        : <Text style={[T.small, { marginTop: S.md }]}>{own.err ?? (own.d ? 'You have no public posts yet.' : 'Loading…')}</Text> : null}
    </Card>)}
    {!d?.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? 'Nothing here yet.' : null} /> : null}
  </Screen>{toast}</View>;
}

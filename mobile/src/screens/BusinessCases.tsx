// A complaint about a business without an order (server business_cases.py; switch bizCases, OFF, under the Business master): the person's page and the business's page.
// Private: apart from the public reviews, and the business sees the name only when the person chose so. Only the person says that it is solved.
import { withParams } from '../components/RouteGuard';
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Field, LoadState, Segmented, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { ago } from '../lib/businessMore';
import { t as $t, useConfig } from '../lib/config';

const e = encodeURIComponent;
type Case = { id: string; code: string; text: string; at: number; open: boolean; asked: boolean; canAsk?: boolean; name?: string | null; talk: { at: number; from: string; text: string }[] };
const useOn = () => useConfig(x => (x.cfg.features as any).loopvibBusiness === true && (x.cfg.features as any).bizCases === true);
/** A way on when the page can't be used: our own team reads a report about the business too. */
const TellUs = ({ id }: { id: string }) => { const navigation = useNavigation<any>(); return <Btn small kind="ghost" title={$t('app.screens.BusinessCases.tell_us', 'Tell the LoopVib team')} onPress={() => navigation.navigate('SpeakUp', id ? { target: { type: 'biz_prof', id } } : undefined)} style={{ marginTop: S.md, alignSelf: 'center' }} />; };
const Off = ({ title, of, id }: { title: string; of?: string[]; id?: string }) => <Screen><Header title={title} /><OffNote text={$t('app.screens.BusinessCases.off', "This isn't available right now.")} of={of} />{id === undefined ? null : <TellUs id={id} />}</Screen>;

function useWork(load: () => void) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = (path: string, body?: object, after?: () => void) => { if (busy) return; setBusy(true); call('POST', path, body).then(() => { after?.(); load(); }).catch(x => show(x?.message ?? $t('app.screens.BusinessCases.not_sent', 'Not sent'), 'err')).finally(() => setBusy(false)); };
  return { toast, busy, run };
}
function Talk({ c, mine }: { c: Case; mine: boolean }) {
  const who = (f: string) => f === 'user' ? (mine ? $t('app.screens.BusinessCases.you', 'You') : c.name || $t('app.screens.BusinessCases.customer', 'A customer')) : f === 'business' ? (mine ? $t('app.screens.BusinessCases.business', 'The business') : $t('app.screens.BusinessCases.you', 'You')) : 'LoopVib';
  return <><Text style={[T.body, { marginTop: S.xs }]}>{c.text}</Text>
    {c.talk.map((x, i) => <View key={i} style={{ marginTop: S.sm, paddingLeft: S.sm, borderLeftWidth: 2, borderLeftColor: x.from === 'business' ? C.violet : C.line }}><Text style={[T.small, { color: C.inkSoft }]}>{who(x.from)} · {ago(x.at, Date.now())}</Text><Text style={T.body}>{x.text}</Text></View>)}</>;
}
function Say({ label, busy, onSend }: { label: string; busy: boolean; onSend: (text: string, done: () => void) => void }) {
  const [text, setText] = useState('');
  return <View style={{ marginTop: S.md }}><Field label={label} value={text} onChangeText={setText} multiline maxLength={2000} />
    <Btn small title={$t('app.screens.BusinessCases.send', 'Send')} disabled={busy || !text.trim()} onPress={() => onSend(text.trim(), () => setText(''))} style={{ alignSelf: 'flex-start' }} /></View>;
}
const State = ({ c }: { c: Case }) => <Text style={[T.small, { color: C.inkSoft }]}>{c.code} · {ago(c.at, Date.now())} · {!c.open ? $t('app.screens.BusinessCases.solved', 'Solved') : c.asked ? $t('app.screens.BusinessCases.with_us', 'LoopVib is looking at it') : c.talk.some(x => x.from === 'business') ? $t('app.screens.BusinessCases.answered', 'Answered') : $t('app.screens.BusinessCases.waiting', 'Waiting for an answer')}</Text>;

/** The person's side: {id} = the business. */
function BusinessComplainPage({ route }: any) {
  const on = useOn(); const id = String(route?.params?.id ?? ''); const [d, setD] = useState<{ business: string; items: Case[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [named, setNamed] = useState(false);
  const load = useCallback(() => { if (!on || !id) return; setErr(null); call<{ business: string; items: Case[] }>('GET', `/companies/${e(id)}/cases`).then(setD).catch(x => setErr(x?.message ?? $t('app.screens.BusinessCases.not_loaded', 'Not loaded'))); }, [on, id]);
  useEffect(load, [load]); const { toast, busy, run } = useWork(load); const title = $t('app.screens.BusinessCases.about', 'Complain to a business'); if (!on || !id) return <Off title={title} of={['loopvibBusiness', 'bizCases']} id={id} />;
  const url = `/companies/${e(id)}/cases`;
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={d?.business ?? route?.params?.name} />
    {!d ? <><LoadState loading={!err} err={err} onRetry={load} />{err ? <TellUs id={id} /> : null}</> : <>
      {d.items.map(c => <Card key={c.id}><State c={c} /><Talk c={c} mine />
        {c.open ? <><Say label={$t('app.screens.BusinessCases.more', 'Write more')} busy={busy} onSend={(text, done) => run(`${url}/${e(c.id)}/say`, { text }, done)} />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" title={$t('app.screens.BusinessCases.is_solved', 'It is solved')} disabled={busy} onPress={() => run(`${url}/${e(c.id)}/solved`)} />
            {c.canAsk ? <Btn small kind="ghost" title={$t('app.screens.BusinessCases.ask_us', 'Ask LoopVib to help')} disabled={busy} onPress={() => run(`/support/tickets/${e(c.id)}/escalate`)} /> : null}</View></> : null}</Card>)}
      {d.items.some(c => c.open) ? null : <Card><Text style={T.h3}>{$t('app.screens.BusinessCases.tell', 'Tell the business')}</Text><Text style={[T.small, { color: C.inkSoft }]}>{$t('app.screens.BusinessCases.private', 'Only the business and our team can read it. It is not a review.')}</Text>
        <ToggleRow label={$t('app.screens.BusinessCases.show_name', 'Show them my name')} value={named} onChange={setNamed} /><Say label={$t('app.screens.BusinessCases.what', 'What happened?')} busy={busy} onSend={(text, done) => run(url, { text, showName: named }, done)} /></Card>}</>}
  </Screen>{toast}</View>;
}

/** The business's side: every complaint, with its answer. */
export function BusinessCases() {
  const on = useOn(); const navigation = useNavigation<any>(); const [state, setState] = useState<'open' | 'solved'>('open'); const [d, setD] = useState<Case[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const ask = useNewest(); const load = useCallback(() => { if (!on) return; setErr(null); ask(call<{ items: Case[] }>('GET', `/org/cases?state=${state}`), x => setD(x.items), x => setErr(x?.message ?? $t('app.screens.BusinessCases.not_loaded', 'Not loaded'))); }, [on, state]);
  useEffect(() => { setD(null); load(); }, [load]); const { toast, busy, run } = useWork(load); const title = $t('app.screens.BusinessCases.complaints', 'Complaints'); if (!on) return <Off title={title} of={['loopvibBusiness', 'bizCases']} />;
  return <View style={{ flex: 1 }}><Screen><Header title={title} onBack={() => navigation.goBack()} />
    <Segmented options={[{ key: 'open', label: $t('app.screens.BusinessCases.open', 'Open') }, { key: 'solved', label: $t('app.screens.BusinessCases.solved', 'Solved') }]} value={state} onChange={setState} style={{ marginBottom: S.sm }} />
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : d.length ? d.map(c => <Card key={c.id}><Text style={T.h3}>{c.name || $t('app.screens.BusinessCases.customer', 'A customer')}</Text><State c={c} /><Talk c={c} mine={false} />
      {c.open ? <Say label={$t('app.screens.BusinessCases.answer', 'Your answer')} busy={busy} onSend={(text, done) => run(`/org/cases/${e(c.id)}/answer`, { text }, done)} /> : null}</Card>) : <Text style={[T.small, { color: C.inkSoft }]}>{state === 'open' ? $t('app.screens.BusinessCases.none', 'No open complaints.') : $t('app.screens.BusinessCases.none_solved', 'Nothing solved yet.')}</Text>}
    {d?.length ? <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{$t('app.screens.BusinessCases.who_ends', 'Only the customer can say that it is solved.')}</Text> : null}
  </Screen>{toast}</View>;
}
export const BusinessComplain = withParams(BusinessComplainPage, ['id'], 'Something went wrong');

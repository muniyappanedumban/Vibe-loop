// My family (backend/app/family_people.py, features.familyPeople, OFF). Each one says yes first, shares only what they choose and leaves when they want. Never messages.
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Avatar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { dayText } from '../ads/readModel';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { useGet } from '../lib/useGet';
import { ReportFlag } from '../components/ReportFlag';
import { rupees } from '../lib/earnTools';
import { K, mayAsk, relName, shareable, shareName, toggled, type FamilyDoc, type Person } from '../lib/family';
import { bold, failed, gap, wrap } from './shop/bits';

const e = encodeURIComponent;
export function FamilyPeople({ navigation }: any) {
  const on = useSwitch('familyPeople'), money = useSwitch('money'), frame = useSwitch('familyFrame'); const { d, setD, err, load } = useGet<FamilyDoc>(on ? '/family' : null); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [who, setWho] = useState(''); const [rel, setRel] = useState('other'); const [open, setOpen] = useState('');
  const run = async (fn: () => Promise<FamilyDoc | unknown>, done?: string) => { if (busy) return; setBusy(true); try { const r: any = await fn(); if (r && Array.isArray(r.asks)) setD(r); else await load(); if (done) show(done); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const off = async (p: Person, mine: boolean) => { if (await confirm({ title: mine ? $t(K + 'take_off', 'Take {n} off?').replace('{n}', p.name) : $t(K + 'leave_q', 'Leave this family?'), message: $t(K + 'gone', 'What was shared is gone at once.'), ok: mine ? $t(K + 'off', 'Take off') : $t(K + 'leave', 'Leave'), destructive: true })) await run(() => call('DELETE', `/family/${e(p.id)}`)); };
  const rels = (now: string | null, pick: (r: string) => void) => <View style={[wrap, { marginVertical: S.sm }]}>{(d?.rels ?? []).map(r => <Chip key={r} label={relName(r, $t)} active={now === r} onPress={() => pick(r)} />)}</View>;
  const f = d?.family ?? null, me = f?.members.find(m => m.me), main = f?.members.find(m => m.main);
  const body = !on ? <LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /> : !d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
    {d.asks.map(a => <Card key={a.id} style={{ marginBottom: S.md }}><Text style={bold()}>{$t(K + 'asks_you', '{n} asks you into their family').replace('{n}', a.name)}</Text><Text style={T.small}>{[a.handle, relName(a.rel, $t)].filter(Boolean).join(', ')}</Text>
      <Text style={[T.small, gap]}>{$t(K + 'asks_sub', 'They see nothing of you unless you share it. You can leave any time.')}</Text><View style={[wrap, gap]}><Btn small title={$t(K + 'yes', 'Yes')} disabled={busy || !!f} onPress={() => run(() => call('POST', `/family/${e(a.id)}/answer`, { yes: true }))} /><Btn small kind="ghost" title={$t(K + 'no', 'No')} disabled={busy} onPress={() => run(() => call('POST', `/family/${e(a.id)}/answer`, { yes: false }))} /></View>
      {f ? <Text style={[T.small, gap]}>{$t(K + 'one', 'You can be in one family at a time.')}</Text> : null}</Card>)}
    {f?.hold ? <Card style={{ marginBottom: S.md }}><Text style={bold()}>{$t(K + 'hold', 'This family is on hold')}</Text><Text style={T.small}>{$t(K + 'hold_sub', 'Nothing is shown to anybody until our team opens it again.')}</Text><Btn small kind="ghost" style={gap} title={$t(K + 'help', 'Ask for help')} onPress={() => navigation.navigate('ContactSupport', { module: 'hush', category: 'account', subject: $t(K + 'hold', 'This family is on hold') })} /></Card> : null}
    {f ? <Card style={{ paddingVertical: vsp(4) }}>{f.members.map(m => <View key={m.id}><Row title={m.me ? $t(K + 'you', '{n} (you)').replace('{n}', m.name) : m.name} sub={[m.main ? $t(K + 'main', 'Main person') : relName(m.rel, $t), m.state === 'asked' ? $t(K + 'waits', 'Hasn’t answered yet') : ''].filter(Boolean).join(', ')} onPress={m.me && !m.main ? undefined : () => setOpen(open === m.id ? '' : m.id)} right={<Avatar name={m.name} size={36} />} />
      {open === m.id ? <View style={{ paddingBottom: S.md }}>{Object.entries(m.shows).map(([k, v]) => <Text key={k} style={T.body}>{shareName(k, $t)?.title}: {shows(k, v)}</Text>)}{m.shows.photo && frame ? <Btn small kind="ghost" title={$t(K + 'see_photo', 'See it in the frame')} onPress={() => navigation.navigate('Engines', { kind: 'familyFrame' })} /> : null}{m.shows.photo ? <ReportFlag type="famphoto" id={m.id} /> : null}{!m.me && m.state === 'yes' && !Object.keys(m.shows).length ? <Text style={T.small}>{$t(K + 'shares_none', 'Shares nothing with you.')}</Text> : null}
        {f.mine && !m.main ? <>{rels(m.rel, r => run(() => call('PUT', `/family/${e(m.id)}/rel`, { rel: r })))}<Btn small kind="ghost" title={$t(K + 'off', 'Take off')} disabled={busy} onPress={() => off(m, true)} /></> : null}</View> : null}</View>)}</Card> : <Text style={[T.body, { marginBottom: S.md }]}>{$t(K + 'empty', 'Nobody is in your family yet. Ask a friend; they say yes first.')}</Text>}
    {f && me && me.state === 'yes' ? <Card style={gap}><Text style={bold()}>{$t(K + 'i_share', 'What I share with my family')}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'i_share_sub', 'All of it is off until you turn it on. Your chats and calls are never shared.')}</Text>
      {shareable(d, $t).filter(x => x.k !== 'photo' || frame || me.share.includes('photo')).map(x => <View key={x.k}><ToggleRow label={x.words.title} value={me.share.includes(x.k)} onChange={v => run(() => call('PUT', '/family/share', { share: toggled(me.share, x.k, v) }))} /><Text style={T.small}>{x.words.sub}</Text></View>)}</Card> : null}
    {mayAsk(d) ? <Card style={gap}><Field label={$t(K + 'add', 'Ask a friend')} placeholder="@name" value={who} onChangeText={setWho} autoCapitalize="none" autoCorrect={false} maxLength={60} /><Text style={T.small}>{$t(K + 'they_are', 'They are my')}</Text>{rels(rel, setRel)}
      <Btn small title={$t(K + 'ask', 'Ask')} disabled={busy || who.trim().replace(/^@/, '').length < 2} onPress={() => run(async () => { const r = await call('PUT', '/family/asks', { handle: who.trim(), rel }); setWho(''); return r; }, $t(K + 'asked', 'Asked. They answer.'))} /></Card> : null}
    {f?.mine && money ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="user" title={$t(K + 'plan', 'Share places in my plan')} sub={$t(K + 'plan_sub', 'Only if your plan has places')} onPress={() => navigation.navigate('Subscription')} /></Card> : null}
    {f && !f.mine && main ? <Btn kind="ghost" style={gap} title={$t(K + 'leave', 'Leave')} disabled={busy} onPress={() => off(main, false)} /> : null}</>;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={$t(K + 'title', 'My family')} sub={f ? undefined : $t(K + 'sub', 'Everyone keeps an account of their own')} />{body}</Screen>{toast}</View>;
}
/** What a member shares, as words. An amount is what the server sent, never worked out here. */
function shows(k: string, v: any): string {
  if (k === 'plan') return v.until ? $t(K + 'until', '{n}, until {d}').replace('{n}', String(v.name)).replace('{d}', dayText(v.until)) : String(v.name);
  if (k === 'photo') return String(v?.words || $t(K + 'photo_hangs', 'One photo hangs'));
  if (typeof v?.paise === 'number') return rupees(v.paise);
  return typeof v?.text === 'string' ? v.text : '';
}

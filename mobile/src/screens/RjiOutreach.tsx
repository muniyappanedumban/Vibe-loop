// RAJI Outreach (features.rjiOutreach, OFF). Drafts for businesses on LoopVib with a gap on their page; nothing is sent without a tap.
import { t as $t } from '../lib/config';
import { plainState } from '../lib/plainState';
import React, { useCallback, useEffect, useState } from 'react';
import { Screen, Header, Btn, Field, LoadState, Row, Section, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { C, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';

type Item = { id: string; name: string; handle: string; gaps: string[]; draft: string; source: string; status: string; why?: string };
type Mine = { me: { on: boolean; offer: string; autoScan: boolean }; items: Item[]; gapWords: Record<string, string>; note: string;
  limits: { draftsPerDay: number; sendsPerDay: number; draftsToday: number; sendsToday: number }; myBusiness: { name: string; accepts: boolean } | null };
type Lead = { id: string; name: string; handle: string; convId: string | null; stage: 'replied' | 'waiting' | 'stopped'; followed: boolean; canFollowUp: boolean };

export function RjiOutreach({ navigation }: any) {
  const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft;      // Skyline light / dark / glass text colours
  const on = useConfig(x => (x.cfg.features as any).rjiOutreach === true); const { toast, show } = useToast();
  const [d, setD] = useState<Mine | null>(null); const [offer, setOffer] = useState(''); const [edit, setEdit] = useState<{ id: string; text: string } | null>(null); const [busy, setBusy] = useState(false); const [leads, setLeads] = useState<Lead[]>([]);
  const [no, setNo] = useState<string | null>(null), [read, setRead] = useState(false);
  const load = useCallback(() => { setNo(null); call<{ items: Lead[] }>('GET', '/rji/outreach/leads').then(r => setLeads(r.items)).catch(() => setLeads([])); return call<Mine>('GET', '/rji/outreach').then(r => { setD(r); setOffer(r.me.offer); }).catch(e => { setD(null); if (e?.status !== 404 && e?.status !== 403) setNo(e?.message ?? $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }).finally(() => setRead(true)); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const title = $t('app.screens.RjiOutreach.title', 'Outreach');
  if (on && !d && (no || !read)) return <Screen><Header title={title} /><LoadState loading={!no} err={no} onRetry={() => { void load(); }} /></Screen>;
  if (!on || !d) return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiOutreach.off', 'Outreach is not available right now.')} of={['rjiOutreach']} /></Screen>;
  const fail = (e: any) => show(e?.message ?? $t('app.screens.RjiOutreach.not_done', 'Not done'));
  const run = (p: Promise<any>) => { setBusy(true); return p.then(load).catch(fail).finally(() => setBusy(false)); };
  const saveMe = (v: Partial<Mine['me']>) => run(call('PUT', '/rji/outreach', { ...d.me, offer, ...v }));
  const drafts = d.items.filter(i => i.status === 'draft'); const rest = d.items.filter(i => i.status !== 'draft' && i.status !== 'sent');
  const stage = (s: Lead['stage']) => s === 'replied' ? $t('app.screens.RjiOutreach.replied', 'They wrote back') : s === 'stopped' ? $t('app.screens.RjiOutreach.stopped', 'Stopped offers: RAJI will not write again') : $t('app.screens.RjiOutreach.waiting', 'Sent, no reply yet');
  const approve = (body: { ids?: string[]; all?: boolean }) => run(call<{ sent: number; failed: number; overLimit: number }>('POST', '/rji/outreach/approve', body)
    .then(r => show(`${r.sent} ${$t('app.screens.RjiOutreach.sent', 'sent')}${r.failed ? ` · ${r.failed} ${$t('app.screens.RjiOutreach.failed', 'not sent')}` : ''}${r.overLimit ? ` · ${r.overLimit} ${$t('app.screens.RjiOutreach.over', 'over today\'s limit')}` : ''}`)));
  return <Screen>
    <Header title={title} sub={d.note} />
    <Card>
      <ToggleRow label={$t('app.screens.RjiOutreach.on', 'Use Outreach')} value={d.me.on} onChange={v => saveMe({ on: v })} />
      <Field placeholder={$t('app.screens.RjiOutreach.offer', 'What you offer, in a sentence or two')} value={offer} onChangeText={setOffer} multiline maxLength={300} />
      <Btn small kind="ghost" title={$t('app.screens.RjiOutreach.save', 'Save what I offer')} disabled={busy || offer.trim().length < 10} onPress={() => saveMe({})} />
      {d.me.on ? <ToggleRow label={$t('app.screens.RjiOutreach.auto', 'Look for new businesses every hour (drafts only)')} value={d.me.autoScan} onChange={v => saveMe({ autoScan: v })} /> : null}
    </Card>
    {d.me.on ? <Section title={`${$t('app.screens.RjiOutreach.drafts', 'Drafts waiting for you')} · ${d.limits.sendsToday}/${d.limits.sendsPerDay} ${$t('app.screens.RjiOutreach.today', 'sent today')}`}>
      <Btn small title={$t('app.screens.RjiOutreach.find', 'Find businesses and write drafts')} disabled={busy || d.me.offer.length < 10} onPress={() => run(call('POST', '/rji/outreach/scan'))} />
      {drafts.length ? <Btn small title={`${$t('app.screens.RjiOutreach.all', 'Approve and send all')} (${drafts.length})`} disabled={busy} onPress={() => approve({ all: true })} /> : <Text style={[T.small, { color: soft }]}>{$t('app.screens.RjiOutreach.none', 'No drafts waiting.')}</Text>}
      {drafts.map(i => <Card key={i.id}>
        <Row icon="link" title={`${i.name} · ${i.handle}`} sub={i.gaps.map(g => d.gapWords[g] ?? g).join(', ')} />
        {edit?.id === i.id ? <Field value={edit.text} onChangeText={x => setEdit({ id: i.id, text: x })} multiline maxLength={900} /> : <Text style={[T.body, { color: ink }]}>{i.draft}</Text>}
        <Text style={[T.small, { color: soft }]}>{i.source === 'model' ? $t('app.screens.RjiOutreach.by_model', 'Written by RAJI') : i.source === 'edited' ? $t('app.screens.RjiOutreach.by_you', 'Edited by you') : $t('app.screens.RjiOutreach.by_plain', 'A plain template')}</Text>
        {edit?.id === i.id
          ? <Btn small title={$t('app.screens.RjiOutreach.keep', 'Keep my wording')} disabled={busy || edit.text.trim().length < 10} onPress={() => run(call('PUT', `/rji/outreach/items/${i.id}`, { draft: edit.text })).then(() => setEdit(null))} />
          : <Btn small kind="ghost" title={$t('app.screens.RjiOutreach.edit', 'Edit')} onPress={() => setEdit({ id: i.id, text: i.draft })} />}
        <Btn small title={$t('app.screens.RjiOutreach.send', 'Approve and send')} disabled={busy} onPress={() => approve({ ids: [i.id] })} />
        <Btn small kind="ghost" title={$t('app.screens.RjiOutreach.skip', 'Skip')} disabled={busy} onPress={() => run(call('POST', `/rji/outreach/items/${i.id}/skip`))} />
      </Card>)}
    </Section> : null}
    {leads.length ? <Section title={$t('app.screens.RjiOutreach.leads', 'My leads')}>{leads.map(l => <Card key={l.id}>
      <Row icon="link" title={`${l.name} · ${l.handle}`} sub={stage(l.stage)} onPress={l.convId ? () => navigation.navigate('ChatRoom', { id: l.convId }) : undefined} />
      {l.canFollowUp ? <Btn small kind="ghost" title={$t('app.screens.RjiOutreach.follow', 'Write one follow-up draft')} disabled={busy} onPress={() => run(call('POST', `/rji/outreach/items/${l.id}/followup`, {}))} /> : null}
    </Card>)}</Section> : null}
    {rest.length ? <Section title={$t('app.screens.RjiOutreach.done', 'Earlier')}><Card>{rest.slice(0, 30).map(i => <Row key={i.id} icon="link" title={`${i.name} · ${plainState(i.status, $t)}`} sub={i.why ?? i.handle} />)}</Card></Section> : null}
    {d.myBusiness ? <Section title={d.myBusiness.name}><Card>
      <ToggleRow label={$t('app.screens.RjiOutreach.accept', 'Accept business offers for my business')} value={d.myBusiness.accepts} onChange={v => run(call('POST', '/rji/outreach/accept', { on: v }))} />
      <Text style={[T.small, { color: soft }]}>{$t('app.screens.RjiOutreach.accept_note', 'Off unless you switch it on. Off stops every offer and follow-up.')}</Text></Card></Section> : null}
    {toast}
  </Screen>;
}

/** The way in, shown in RAJI settings only while the switch is on. */
export function RjiOutreachEntry({ navigation }: { navigation: any }) {
  const on = useConfig(x => (x.cfg.features as any).rjiOutreach === true);
  return on ? <Row title={$t('app.screens.RjiOutreach.title', 'Outreach')} sub={$t('app.screens.RjiOutreach.entry', 'Offers to businesses, sent only when you approve')} onPress={() => navigation.navigate('RjiOutreach')} /> : null;
}

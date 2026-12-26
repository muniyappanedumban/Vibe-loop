// A Hood's sponsor (features.hoodSponsor, OFF): who sponsors it, the owner's yes or no, and a checked business's own ask. Nothing is paid here. Server: hood_sponsor.py.
import React, { useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { CBtn, CCard, CInput, CRow, ct } from './ui';
import { CC } from './theme';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { t as $t, useSwitch } from '../lib/config';
import { S } from '../theme/tokens';
import { date } from '../lib/locale';

type Page = { owner: boolean; running?: boolean; sponsor: { name: string; words: string; url?: string | null; until: number } | null; asks: { id: string; at: number; name: string; words: string; url?: string | null; days: number; state: string }[] };
type Mine = { may: boolean; maxDays: number; again?: number | null; mine: { words: string; url?: string | null; days: number; state: string; why?: string } | null };
const host = (u: string) => u.replace(/^https:\/\//, '').split('/')[0];
export function HoodSponsor({ tid, show }: { tid: string; show: (m: string, err?: boolean) => void }) {
  const on = useSwitch('hoodSponsor'); const [d, setD] = useState<Page | null>(null); const [biz, setBiz] = useState<Mine | null>(null); const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false);
  const [words, setWords] = useState(''), [url, setUrl] = useState(''), [days, setDays] = useState('30'); const t = encodeURIComponent(tid);
  useEffect(() => { if (!on) return; let live = true; setD(null); setBiz(null);
    call<Page>('GET', `/towns/${t}/sponsor`).then(r => { if (live) setD(r); }).catch(() => {}); call<Mine>('GET', `/business/hood-sponsor/${t}`).then(r => { if (live) setBiz(r); }).catch(() => {}); return () => { live = false; }; }, [on, tid]);
  if (!on || !d) return null;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  const link = async (u: string) => { if (await confirm({ title: $t('app.hoodSponsor.open', 'Open {host}?').replace('{host}', host(u)), ok: $t('app.hoodSponsor.open_ok', 'Open') })) Linking.openURL(u).catch(() => show($t('app.hoodSponsor.no_open', 'It can’t be opened here.'), true)); };
  const end = () => run(async () => { if (await confirm({ title: $t('app.hoodSponsor.end_q', 'End this sponsorship?'), ok: $t('app.hoodSponsor.end', 'End it'), destructive: true })) setD(await call<Page>('DELETE', `/towns/${t}/sponsor/now`)); });
  // an ask that changed meanwhile is shown again, so the next press is about the words on the screen
  const answer = (a: Page['asks'][number], accept: boolean) => run(async () => { try { setD(await call<Page>('POST', `/towns/${t}/sponsor/${a.id}`, { accept, at: a.at })); } catch (e) { setD(await call<Page>('GET', `/towns/${t}/sponsor`)); throw e; } });
  const again = biz?.again ? $t('app.hoodSponsor.again', 'You can ask again from {date}').replace('{date}', date(new Date(biz.again), { timeZone: 'Asia/Kolkata' })) : '';
  const m = biz?.mine, going = !!m && ['asked', 'accepted', 'live'].includes(m.state); const n = Number(days);
  const state = (x: string) => ({ asked: $t('app.hoodSponsor.s_asked', 'Waiting for the owner'), accepted: $t('app.hoodSponsor.s_accepted', 'Our team looks at it'), live: $t('app.hoodSponsor.s_live', 'Running'), no: $t('app.hoodSponsor.s_no', 'Not approved'), ended: $t('app.hoodSponsor.s_ended', 'Ended') } as Record<string, string>)[x] ?? x;
  return <>
    {d.sponsor ? <CCard style={{ marginBottom: S.md }}><Text style={ct.small}>{$t('app.hoodSponsor.by', 'Sponsored by {name}').replace('{name}', d.sponsor.name)}</Text><Text style={{ color: CC.ink, marginTop: 4 }}>{d.sponsor.words}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{d.sponsor.url ? <CBtn small title={host(d.sponsor.url)} onPress={() => link(d.sponsor!.url!)} /> : null}
        {d.owner ? <CBtn small kind="ghost" title={$t('app.hoodSponsor.end', 'End it')} disabled={busy} onPress={end} /> : null}</View></CCard> : null}
    {d.owner && d.running && !d.sponsor ? <CCard style={{ marginBottom: S.md }}><Text style={ct.small}>{$t('app.hoodSponsor.runs', 'A sponsorship is running here')}</Text><CBtn small kind="ghost" title={$t('app.hoodSponsor.end', 'End it')} disabled={busy} onPress={end} /></CCard> : null}
    {d.asks.map(a => <CCard key={a.id} style={{ marginBottom: S.md }}><Text style={ct.h3}>{$t('app.hoodSponsor.wants', '{name} wants to sponsor this Hood').replace('{name}', a.name)}</Text><Text style={{ color: CC.ink, marginTop: 4 }}>{a.words}</Text>
      <Text style={ct.small}>{[a.url ? host(a.url) : '', $t('app.hoodSponsor.days', '{n} days').replace('{n}', String(a.days)), a.state === 'accepted' ? state('accepted') : ''].filter(Boolean).join(', ')}</Text>
      {a.state === 'asked' ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}>{([true, false] as const).map(y => <CBtn key={String(y)} small kind={y ? undefined : 'ghost'} title={y ? $t('app.hoodSponsor.yes', 'Yes') : $t('app.hoodSponsor.no', 'No')} disabled={busy} onPress={() => answer(a, y)} />)}</View> : null}</CCard>)}
    {biz?.may ? <CCard style={{ marginBottom: S.md }}><CRow icon="star" title={$t('app.hoodSponsor.title', 'Sponsor this Hood')} sub={m ? [state(m.state), m.state === 'no' || m.state === 'ended' ? m.why : '', again].filter(Boolean).join('. ') : again || $t('app.hoodSponsor.sub', 'Your business name and a line on this page')} onPress={going || again ? undefined : () => setOpen(!open)} />
      {going ? <CBtn small kind="ghost" title={$t('app.hoodSponsor.back', 'Take it back')} disabled={busy} onPress={() => run(async () => { if (await confirm({ title: $t('app.hoodSponsor.back_q', 'Take it back?'), ok: $t('app.hoodSponsor.back', 'Take it back') })) { setBiz(await call<Mine>('DELETE', `/business/hood-sponsor/${t}`)); setD(await call<Page>('GET', `/towns/${t}/sponsor`)); } })} /> : null}
      {open && !going && !again ? <View style={{ gap: S.sm }}><CInput label={$t('app.hoodSponsor.words', 'Your line')} value={words} onChangeText={setWords} maxLength={120} /><CInput label={$t('app.hoodSponsor.link', 'Link (https://, if you want)')} value={url} onChangeText={x => setUrl(x.trim())} maxLength={300} autoCapitalize="none" />
        <CInput label={$t('app.hoodSponsor.how_long', 'Days, at most {n}').replace('{n}', String(biz.maxDays))} value={days} onChangeText={x => setDays(x.replace(/\D/g, ''))} maxLength={4} keyboardType="number-pad" /><Text style={ct.small}>{$t('app.hoodSponsor.note', 'The Hood’s owner says yes first, then our team. Nothing is paid here.')}</Text>
        <CBtn small title={$t('app.hoodSponsor.ask', 'Ask the owner')} disabled={busy || words.trim().length < 3 || !(n >= 1 && n <= biz.maxDays) || (!!url && !/^https:\/\/\S+$/.test(url))} onPress={() => run(async () => { setBiz(await call<Mine>('POST', `/business/hood-sponsor/${t}`, { words: words.trim(), url: url || null, days: n })); setOpen(false); show($t('app.hoodSponsor.sent', 'Sent to the owner')); })} /></View> : null}</CCard> : null}</>;
}

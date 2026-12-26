// The Ads Manager's pages that only the website had (features.adsSamePages, OFF), opened from its More list: saved audiences, packages, A/B tests, app installs, website tracking, check my website, what to fix, archived campaigns. Each keeps the website's own switch and role.
import { vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen } from '../components/UI';
import { Card } from '../components/CompactCard';
import { ApiError, moduleCall, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';
import { rupees } from '../lib/billPreview';
import { audienceWords, canStart, few, result, siteCode, testable, toFix, type Pack, type Site, type Test } from '../lib/adSame';
import { sayText } from './adExtras';
import { sayOf } from './adWords';
import type { Campaign } from './api';
import { num } from '../lib/locale';

const call = moduleCall('ads'); const K = 'app.ads.same.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
const said = (e: unknown) => e instanceof ApiError ? e.message : $t(K + 'net', 'That didn’t go through. Check your connection and try again.');
function useGet<X>(url: string) {
  const [d, setD] = useState<X | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [bad, setBad] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); return call<X>('GET', url).then(setD, e => setErr(said(e))); }, [url]); useEffect(() => { void load(); }, [load]);
  const act = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); setBad(null); try { await f(); await load(); } catch (e) { setBad(said(e)); } finally { setBusy(false); } };
  return { d, err, load, busy, bad, act };
}
type Q = { d: unknown; err: string | null; load: () => void; bad?: string | null };
/** The frame of every page: its name, the wait, what went wrong. */
function Frame({ title, sub, q, children }: { title: string; sub?: string; q: Q; children: React.ReactNode }) {
  return <Screen><Header title={title} sub={sub} />{q.bad ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{q.bad}</Text> : null}{q.d ? children : <LoadState loading={!q.err} err={q.err} onRetry={q.load} />}</Screen>;
}
const None = ({ text }: { text: string }) => <Card><Text style={T.body}>{text}</Text></Card>;
const gap = { marginBottom: S.md } as const;
type Nav = { navigation: any };

function Audiences() {
  const q = useGet<{ id: string; name: string; targeting: Record<string, any> }[]>('/business/audiences');
  return <Frame title={$t(K + 'audiences', 'Saved audiences')} sub={$t(K + 'audiences_sub', 'Choose one while you make an ad')} q={q}>{q.d?.length ? q.d.map(a => <Card key={a.id} style={gap}><Text style={T.h3}>{a.name}</Text>
    <Text style={T.small}>{audienceWords(a.targeting).join('. ') || $t(K + 'all_india', 'All of India')}</Text>
    <Btn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={q.busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={async () => { if (await confirm({ title: $t(K + 'delete_ask', 'Delete “{x}”?').replace('{x}', a.name), ok: $t(K + 'delete', 'Delete'), cancel: $t(K + 'keep', 'Keep') })) void q.act(() => call('DELETE', `/business/audiences/${encodeURIComponent(a.id)}`)); }} /></Card>)
    : <None text={$t(K + 'no_audiences', 'Nothing saved yet. While you make an ad, choose the people and press Save these people.')} />}</Frame>;
}
function Packages({ navigation }: Nav) {
  const q = useGet<{ items: Pack[] }>('/business/packages'), mine = useGet<{ items: { id: string; text?: string; hidden?: boolean }[] }>('/users/me/posts'); const [pick, setPick] = useState<Pack | null>(null), [post, setPost] = useState<string | null>(null);
  const make = () => q.act(async () => { const c = await call<{ id: string }>('POST', '/business/campaigns/from-package', { packageId: pick!.id, postId: post, name: pick!.name.length >= 2 ? pick!.name : 'Package', startAt: Date.now() + 3_600_000 }); navigation.navigate('BusinessCampaign', { id: c.id }); });
  const posts = (mine.d?.items ?? []).filter(p => !p.hidden).slice(0, 12);
  return <Frame title={$t(K + 'packages', 'Ready-made packages')} sub={$t(K + 'packages_sub', 'One price for a set number of days')} q={q}>{q.d?.items.length ? <>{q.d.items.map(p => <Card key={p.id} style={{ marginBottom: 8, borderColor: pick?.id === p.id ? C.violet : C.line }} onPress={() => setPick(p)}>
      <Row icon={pick?.id === p.id ? 'check' : 'layers'} title={`${p.name}, ${rupees(p.price)}`} sub={$t(K + 'for_days', 'Days: {n}').replace('{n}', String(p.days))} /></Card>)}
    {pick ? <><Text style={[T.h3, { marginTop: S.md, marginBottom: 8 }]}>{$t(K + 'which_post', 'Which post?')}</Text>{posts.length ? posts.map(p => <Card key={p.id} style={{ marginBottom: 6, borderColor: post === p.id ? C.violet : C.line }} onPress={() => setPost(p.id)}><Row icon={post === p.id ? 'check' : 'image'} title={(p.text || $t(K + 'photo', 'Photo post')).slice(0, 60)} /></Card>)
      : !mine.d ? <LoadState loading={!mine.err} err={mine.err} onRetry={mine.load} /> : <Text style={T.small}>{$t(K + 'no_posts', 'Post something on Glow first.')}</Text>}
      <Text style={[T.small, { marginVertical: S.sm }]}>{$t(K + 'package_note', 'It starts as a draft. Nothing is charged until our team said yes and it starts to show.')}</Text><Btn title={$t(K + 'make_draft', 'Make the draft')} disabled={q.busy || !post} onPress={make} /></> : null}</>
    : <None text={$t(K + 'no_packages', 'There are no packages now.')} />}</Frame>;
}
function Tests() {
  const q = useGet<{ experiments: Test[] }>('/business/experiments'), cs = useGet<Campaign[]>('/business/campaigns'); const [name, setName] = useState(''), [ids, setIds] = useState<string[]>([]);
  const called = (id: string) => cs.d?.find(c => c.id === id)?.name ?? id, open = (cs.d ?? []).filter(c => testable(c.status));
  const word = (t: Test) => { const r = result(t); return r.say === 'early' ? $t(K + 'early', 'Too early to say.') : r.say === 'none' ? $t(K + 'no_winner', 'No clear winner yet.') : $t(K + 'winner', '{x} is doing better ({n}% sure).').replace('{x}', called(r.id!)).replace('{n}', String(r.sure)); };
  const start = () => q.act(async () => { await call('POST', '/business/experiments', { name: name.trim(), campaignIds: ids, metric: 'click' }); setName(''); setIds([]); });
  return <Frame title={$t(K + 'tests', 'Compare campaigns')} sub={$t(K + 'tests_sub', 'Each person sees only one of them')} q={q}><Card style={gap}><Text style={T.h3}>{$t(K + 'new_test', 'Start a test')}</Text>
      {!cs.d ? <LoadState loading={!cs.err} err={cs.err} onRetry={cs.load} /> : open.length < 2 ? <Text style={T.small}>{$t(K + 'need_two', 'You need two approved campaigns to compare.')}</Text> : <><Field label={$t(K + 'test_name', 'Name')} value={name} onChangeText={setName} maxLength={80} />
        <Text style={[T.small, { marginBottom: 8 }]}>{$t(K + 'pick_two', 'Choose 2 to 4 campaigns')}</Text><View style={wrap}>{open.map(c => <Chip key={c.id} label={c.name} active={ids.includes(c.id)} onPress={() => setIds(x => x.includes(c.id) ? x.filter(i => i !== c.id) : x.length < 4 ? [...x, c.id] : x)} />)}</View>
        <Btn small title={$t(K + 'start', 'Start test')} disabled={q.busy || !canStart(name, ids)} style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={start} /></>}</Card>
    {q.d?.experiments.map(t => <Card key={t.id} style={gap}><Text style={T.h3}>{t.name}</Text><Text style={T.body}>{word(t)}</Text>
      {t.arms.map(a => <Text key={a.campaignId} style={[T.small, { marginTop: 4 }]}>{called(a.campaignId)}: {few(a) ? $t(K + 'few', 'fewer than 50 people so far') : $t(K + 'arm', '{n} people, {p}% tapped').replace('{n}', num(a.reach!, 3)).replace('{p}', (a.rate * 100).toFixed(1))}</Text>)}
      {t.status === 'running' ? <Btn small kind="ghost" title={$t(K + 'end', 'End test')} disabled={q.busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={async () => { if (await confirm({ title: $t(K + 'end_ask', 'End this test?'), message: $t(K + 'end_why', 'It can’t be started again.'), ok: $t(K + 'end', 'End test'), cancel: $t(K + 'keep', 'Keep') })) void q.act(() => call('POST', `/business/experiments/${encodeURIComponent(t.id)}/end`)); }} /> : <Text style={T.small}>{$t(K + 'ended', 'Ended')}</Text>}</Card>)}</Frame>;
}
type Funnel = { impressions: number | null; storeVisits: number | null; installs: number | null; firstOpens: number | null };
function InstallRow({ c }: { c: Campaign }) {
  const q = useGet<{ spent: number; appInstalls?: Funnel }>(`/business/campaigns/${encodeURIComponent(c.id)}/report`), f = q.d?.appInstalls, n = (x?: number | null) => x == null ? '—' : num(x, 3);
  return <Card style={gap}><Text style={T.h3}>{c.name}</Text>{!q.d ? <LoadState loading={!q.err} err={q.err} onRetry={q.load} /> : [[$t(K + 'seen', 'Shown'), n(f?.impressions)], [$t(K + 'store', 'Store visits'), n(f?.storeVisits)], [$t(K + 'installs_n', 'Installs'), n(f?.installs)], [$t(K + 'opens', 'First opens'), n(f?.firstOpens)], [$t(K + 'spent', 'Spent'), rupees(q.d.spent)]]
    .map(([a, b]) => <View key={a} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: vsp(3) }}><Text style={T.small}>{a}</Text><Text style={T.body}>{b}</Text></View>)}</Card>;
}
function Installs() {
  const q = useGet<Campaign[]>('/business/campaigns'), apps = (q.d ?? []).filter(c => c.objective === 'app_installs');
  return <Frame title={$t(K + 'installs', 'App installs')} sub={$t(K + 'installs_sub', 'Counted only when your app reports them')} q={q}>{apps.length ? apps.map(c => <InstallRow key={c.id} c={c} />) : <None text={$t(K + 'no_installs', 'No ads for an app yet.')} />}</Frame>;
}
function Tracking() {
  const q = useGet<{ hasKey: boolean; pixelId?: string | null; events: string[] }>('/business/measure'), api = useSession(x => x.apiUrl), code = q.d?.pixelId ? siteCode(api, q.d.pixelId) : '';
  return <Frame title={$t(K + 'tracking', 'Website tracking')} sub={$t(K + 'tracking_sub', 'How many people bought on your website after an ad')} q={q}><Card style={gap}>{code ? <><Text style={T.h3}>{$t(K + 'code', 'Code for your website')}</Text>
      <Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'code_sub', 'Give it to the person who makes your website. It may run only after a visitor agreed. No names, phone numbers or e-mails go into it.')}</Text>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'events', 'It can report: {x}').replace('{x}', (q.d?.events ?? []).join(', ').replace(/_/g, ' '))}</Text>
      <Btn small title={$t(K + 'share', 'Share the code')} icon="send" style={{ alignSelf: 'flex-start', marginTop: S.md }} onPress={() => { Share.share({ message: code }).catch(() => {}); }} /></>
    : <Text style={T.body}>{$t(K + 'on_web', 'It isn’t set up yet. The secret key is made on the Ads Manager website, so it is never shown on a phone. Afterwards the code is here.')}</Text>}</Card></Frame>;
}
function SiteCheck() {
  const q = useGet<{ items: Site[]; most: number; left: number }>('/business/sites'); const [url, setUrl] = useState(''); const go = (path: string, m: 'POST' | 'DELETE', body?: object) => q.act(() => call(m, `/business/sites${path}`, body));
  const word = { good: $t(K + 'good', 'Good'), fix: $t(K + 'better', 'Can be better'), unknown: $t(K + 'unknown', 'Not known') };
  return <Frame title={$t(K + 'site', 'Check my website')} sub={$t(K + 'site_sub', 'First you show us that it is yours')} q={q}>{q.d?.items.map(s => <Card key={s.host} style={gap}><Text style={T.h3}>{s.host}</Text>
      {s.proved ? <Btn small title={q.busy ? '…' : $t(K + 'check_now', 'Check now')} disabled={q.busy || !q.d!.left} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => go(`/${s.host}/check`, 'POST')} /> : <>
        <Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'prove', 'Do one of these two, then press the button.')}</Text><Text selectable style={[T.small, { marginTop: S.sm }]}>1. {$t(K + 'prove_tag', 'Put this line into the head of your first page:')} {s.tag}</Text>
        <Text selectable style={[T.small, { marginTop: S.sm }]}>2. {$t(K + 'prove_file', 'Or make the text file {x} with only these words in it:').replace('{x}', s.file)} {s.token}</Text>
        <View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'done', 'I have done it')} disabled={q.busy} onPress={() => go(`/${s.host}/prove`, 'POST')} /><Btn small kind="ghost" title={$t(K + 'share_it', 'Share this')} onPress={() => { Share.share({ message: `${s.tag}\n\n${s.file}\n${s.token}` }).catch(() => {}); }} /></View></>}
      {s.report?.map(x => <Row key={x.key} icon={x.state === 'good' ? 'check' : 'flag'} title={`${x.name}: ${word[x.state]}`} sub={x.say} />)}
      <Btn small kind="ghost" title={$t(K + 'take_away', 'Take away')} disabled={q.busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={async () => { if (await confirm({ title: $t(K + 'take_ask', 'Take {x} away?').replace('{x}', s.host), message: $t(K + 'take_why', 'Its last report goes too.'), ok: $t(K + 'take_away', 'Take away'), cancel: $t(K + 'keep', 'Keep') })) void go(`/${s.host}`, 'DELETE'); }} /></Card>)}
    {q.d && q.d.items.length < q.d.most ? <Card><Field label={$t(K + 'address', 'Address of your website')} value={url} onChangeText={setUrl} autoCapitalize="none" keyboardType="url" maxLength={300} placeholder={$t("app.ads.samePages.www_mystore_in", "www.mystore.in")} /><Btn small title={$t(K + 'add', 'Add')} disabled={q.busy || url.trim().length < 4} onPress={() => { void go('', 'POST', { url: url.trim() }); setUrl(''); }} /></Card> : null}</Frame>;
}
function Policy({ navigation }: Nav) {
  const q = useGet<Campaign[]>('/business/campaigns'), bad = toFix(q.d ?? []);
  return <Frame title={$t(K + 'policy', 'Ad rules and what to fix')} q={q}><Card style={gap}><Text style={T.h3}>{$t(K + 'not_ok', 'What isn’t allowed')}</Text>{[$t(K + 'p1', 'Nudity and sexual content are never allowed.'), $t(K + 'p2', 'Betting, gambling and online money games are never allowed.'), $t(K + 'p3', 'Ads for alcohol, dating and risky finance are shown to adults only, and our team decides on each one.')].map(x => <Text key={x} style={[T.body, { marginTop: 4 }]}>{x}</Text>)}</Card>
    {bad.length ? bad.map(c => <Card key={c.id} style={gap} onPress={() => navigation.navigate('BusinessCampaign', { id: c.id })}><Row icon="flag" title={c.name} sub={`${sayText(sayOf(c as any))}. ${c.reviewNote || $t(K + 'no_reason', 'Open it to see why.')}`} /></Card>) : <None text={$t(K + 'nothing_to_fix', 'No campaign needs a change.')} />}</Frame>;
}
function Archived({ navigation }: Nav) {
  const q = useGet<Campaign[]>('/business/campaigns/archived');
  return <Frame title={$t(K + 'archived', 'Archived campaigns')} sub={$t(K + 'archived_sub', 'Kept for reports and invoices')} q={q}>{q.d?.length ? q.d.map(c => <Card key={c.id} style={gap}><Row icon="archive" title={c.name} sub={$t(K + 'spent_x', 'Spent {x}').replace('{x}', rupees(c.spent))} onPress={() => navigation.navigate('BusinessCampaign', { id: c.id })} />
    <Btn small kind="ghost" title={$t(K + 'back', 'Bring back')} disabled={q.busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => q.act(() => call('POST', `/business/campaigns/${encodeURIComponent(c.id)}/unarchive`, {}))} /></Card>) : <None text={$t(K + 'no_archived', 'Nothing is archived.')} />}</Frame>;
}
export const sameTitle = (page: string): string => ({ audiences: $t(K + 'audiences', 'Saved audiences'), packages: $t(K + 'packages', 'Ready-made packages'), 'ab-tests': $t(K + 'tests', 'Compare campaigns'), installs: $t(K + 'installs', 'App installs'), measure: $t(K + 'tracking', 'Website tracking'),
  'website-check': $t(K + 'site', 'Check my website'), policy: $t(K + 'policy', 'Ad rules and what to fix'), archived: $t(K + 'archived', 'Archived campaigns') } as Record<string, string>)[page] ?? page;
export const SAME_VIEWS: Record<string, (p: Nav) => React.JSX.Element> = { audiences: Audiences, packages: Packages, 'ab-tests': Tests, installs: Installs, measure: Tracking, 'website-check': SiteCheck, policy: Policy, archived: Archived };

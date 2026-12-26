// LoopVib for Enterprise on the phone (features.enterprise, OFF; owner 13 Dec): the company's numbers, approvals, branches, campaigns and budgets, for what this person may see.
// Files, people, prices and new campaigns are made on the Ads Manager website. Server: backend/app/enterprise*.py, GET /ent/me says who sees what.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { Bar, Btn, Card, Field, Header, LoadError, Row, Screen, Section, Segmented, StatStrip, Tag, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { confirm } from '../lib/dialog';
import { rupees } from '../lib/billPreview';
import { actions, askable, canAsk, changes, level, meters, onlyOnYes, order, pagesOf, tabsOf, used, type Answer, type Ask, type AskInfo, type Bud, type Tab } from '../lib/company';
import { date } from '../lib/locale';

type Me = { company: { name: string; status: string }; scope: unknown; can: string[]; sections: string[] };
type Part = { id: string; name: string; status: string; budget: number; spent: number };
type Camp = { id: string; name: string; status: string; budget: number; parts: number | Part[] };
type Items<X> = { items: X[]; next?: string | null };
const day = (ms: number) => date(new Date(ms), { day: 'numeric', month: 'short', timeZone: 'Asia/Kolkata' });
const STATUS: Record<string, () => string> = { draft: () => $t("app.screens.CompanyPanel.draft", "Draft"), waiting: () => $t("app.screens.CompanyPanel.waiting", "Waiting for approval"), sent: () => $t("app.screens.CompanyPanel.sent", "Sent for review"), stopped: () => $t("app.screens.CompanyPanel.stopped", "Stopped"),
  approved: () => $t("app.screens.CompanyPanel.approved", "Approved"), refused: () => $t("app.screens.CompanyPanel.refused", "Refused"), void: () => $t("app.screens.CompanyPanel.void", "No longer valid"), open: () => $t("app.screens.CompanyPanel.open", "Open"), closed: () => $t("app.screens.CompanyPanel.closed", "Closed"),
  pending: () => $t("app.screens.CompanyPanel.review", "In review"), paused: () => $t("app.screens.CompanyPanel.paused", "Paused"), active: () => $t("app.screens.CompanyPanel.active", "Running"), cancelled: () => $t("app.screens.CompanyPanel.cancelled", "Cancelled"), rejected: () => $t("app.screens.CompanyPanel.rejected", "Not approved"), completed: () => $t("app.screens.CompanyPanel.completed", "Finished"), changes: () => $t("app.screens.CompanyPanel.changes", "Needs a change") };
const Mark = ({ s }: { s: string }) => <Tag label={STATUS[s]?.() ?? s} color={['refused', 'void', 'rejected'].includes(s) ? C.danger : ['waiting', 'changes'].includes(s) ? C.warn : C.violet} bg={['refused', 'void', 'rejected'].includes(s) ? C.dangerSoft : ['waiting', 'changes'].includes(s) ? C.warnSoft : C.violetSoft} />;
const KIND: Record<string, () => string> = { campaign: () => $t("app.screens.CompanyPanel.k_campaign", "Campaign"), budget: () => $t("app.screens.CompanyPanel.k_budget", "Budget change"), payment: () => $t("app.screens.CompanyPanel.k_payment", "Payment"), deal: () => $t("app.screens.CompanyPanel.k_deal", "Deal") };

function useGet<X>(path: string | null) {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0);
  useEffect(() => { if (!path) return; let live = true; setErr(null); call<X>('GET', path).then(x => { if (live) setD(x); }).catch(e => { if (live) setErr(e.message); }); return () => { live = false; }; }, [path, n]);
  return { d, err, again: () => setN(x => x + 1) };
}
const Wait = ({ q }: { q: { err: string | null; again: () => void } }) => q.err ? <LoadError msg={q.err} onRetry={q.again} /> : <SkeletonCard media={false} />;

/** The door to this page, for somebody who is in a company; nothing for everyone else. */
export function CompanyRow({ navigation }: any) {
  const on = useSwitch('enterprise'); const [me, setMe] = useState<Me | null>(null);
  useEffect(() => { if (on && online()) call<Me>('GET', '/ent/me').then(setMe).catch(() => setMe(null)); }, [on]);
  return on && me ? <Card style={{ marginBottom: S.md }}><Row icon="shop" title={$t("app.screens.CompanyPanel.row", "Your company")} sub={$t("app.screens.CompanyPanel.row_sub2", "Branches, campaigns and approvals")} onPress={() => navigation.navigate('CompanyPanel')} /></Card> : null;
}

export function CompanyPanel() {
  const { toast, show } = useToast(); const q = useGet<Me>(online() ? '/ent/me' : null); const [tab, setTab] = useState<Tab>('home'); const me = q.d;
  const tabs = me ? tabsOf(me.sections) : []; const at = tabs.includes(tab) ? tab : tabs[0];
  const names: Record<Tab, string> = { home: $t("app.screens.CompanyPanel.home", "Company"), branches: $t("app.screens.CompanyPanel.branches", "Branches"), ads: $t("app.screens.CompanyPanel.ads", "Campaigns"), budgets: $t("app.screens.CompanyPanel.budgets", "Budgets") };
  const p = { me: me as Me, show };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={me?.company.name ?? $t("app.screens.CompanyPanel.home", "Company")} sub={me ? (me.scope ? $t("app.screens.CompanyPanel.part", "Your part of the company") : $t("app.screens.CompanyPanel.whole", "Whole company")) : undefined} />
      {!online() ? <Card><Text style={T.small}>{$t("app.screens.CompanyPanel.sign_in", "Sign in to see your company.")}</Text></Card> : !me ? <Wait q={q} />
        : me.company.status === 'frozen' ? <Card><Text style={T.body}>{$t("app.screens.CompanyPanel.frozen", "This company panel is frozen. Nothing runs and nothing is charged. Write to support.")}</Text></Card>
        : !at ? <Card><Text style={T.body}>{$t("app.screens.CompanyPanel.nothing", "Nothing to show yet. Ask the company owner which brands or branches you work on.")}</Text></Card> : <>
          {tabs.length > 1 ? <Segmented options={tabs.map(k => ({ key: k, label: names[k] }))} value={at} onChange={setTab} style={{ marginBottom: S.md }} /> : null}
          {at === 'home' ? <Home {...p} /> : at === 'branches' ? <Branches /> : at === 'ads' ? <Ads {...p} /> : <Budgets />}
          <Text style={[T.small, { marginTop: S.lg, color: C.inkSoft }]}>{$t("app.screens.CompanyPanel.web", "New campaigns, files, people and payments: open the Ads Manager website.")}</Text></>}
    </Screen>{toast}</View>
  );
}
type P = { me: Me; show: (m: string, k?: 'ok' | 'err') => void };

function Home({ me, show }: P) {
  const [ask, setAsk] = useState(false);
  const q = useGet<{ brands: number; branches: number; spendMonth: number | null; waiting: number; alerts: { name: string; level: string; percent: number }[] }>('/ent/dashboard'); const d = q.d;
  if (ask) return <AskPage back={() => setAsk(false)} />;
  return <>{!d ? <Wait q={q} /> : <><StatStrip wrap items={[{ label: $t("app.screens.CompanyPanel.brands", "Brands"), value: String(d.brands) }, { label: $t("app.screens.CompanyPanel.branches", "Branches"), value: String(d.branches) }, ...(d.spendMonth != null ? [{ label: $t("app.screens.CompanyPanel.month", "This month"), value: rupees(d.spendMonth), money: true }] : [])]} />
    {d.alerts.length ? <Section title={$t("app.screens.CompanyPanel.look", "Budgets to look at")}><Card>{d.alerts.map(a => <Meter key={a.level + a.name} label={a.name} pct={a.percent} note={`${a.percent}%`} />)}</Card></Section> : null}</>}
    <Approvals show={show} done={q.again} />
    {canAsk(me.sections) ? <Card style={{ marginTop: S.md }}><Row icon="spark" title={$t("app.screens.CompanyPanel.ask", "Ask about your company")} sub={$t("app.screens.CompanyPanel.ask_sub", "Branches, limits and how things work")} onPress={() => setAsk(true)} /></Card> : null}</>;
}
const ASKS: Record<string, () => string> = { branches: () => $t("app.screens.CompanyPanel.ask_branches", "How many branches do we have?"), brands: () => $t("app.screens.CompanyPanel.ask_brands", "How many brands do we have?"), limits: () => $t("app.screens.CompanyPanel.ask_limits", "What are our limits?"), role: () => $t("app.screens.CompanyPanel.ask_role", "What is my role?") };
/** One question at a time. The server answers from the company's own figures or the help pages; nothing here is written by a model. */
function AskPage({ back }: { back: () => void }) {
  const q = useGet<AskInfo>('/ent/rji'); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState(''); const [got, setGot] = useState<{ q: string; a: Answer } | null>(null);
  const send = async (t: string) => { if (busy || !askable(t)) return; setBusy(true); setErr(''); try { setGot({ q: t.trim(), a: await call<Answer>('POST', '/ent/rji/ask', { question: t.trim() }) }); setText(''); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const from = (a: Answer) => [$t("app.screens.CompanyPanel.auto", "Automated answer"), a.kind === 'data' ? $t("app.screens.CompanyPanel.from_figures", "from your company's own figures") : pagesOf(a).join(', ')].filter(Boolean).join(' · ');
  return <><Btn small kind="ghost" icon="back" title={$t("app.screens.CompanyPanel.home", "Company")} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={back} />
    {!q.d ? <Wait q={q} /> : <><Card><Field label={$t("app.screens.CompanyPanel.question", "Your question")} value={text} onChangeText={setText} maxLength={500} returnKeyType="send" onSubmitEditing={() => { void send(text); }} />
      <Btn title={$t("app.screens.CompanyPanel.ask_btn", "Ask")} disabled={busy || !askable(text)} onPress={() => { void send(text); }} />{err ? <Text style={[T.small, { color: C.danger, marginTop: S.sm }]} accessibilityLiveRegion="polite">{err}</Text> : null}</Card>
      {got ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{got.q}</Text><Text style={[T.body, { marginVertical: S.sm }]} accessibilityLiveRegion="polite">{got.a.answer ?? got.a.say ?? $t("app.screens.CompanyPanel.no_answer", "There is no answer for this yet.")}</Text><Text style={T.small}>{from(got.a)}</Text></Card>
        : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{q.d.topics.filter(t => ASKS[t]).slice(0, 3).map(t => <Btn key={t} small kind="ghost" title={ASKS[t]()} disabled={busy} onPress={() => { void send(ASKS[t]()); }} />)}</View>}</>}</>;
}
function Approvals({ show, done }: { show: P['show']; done: () => void }) {
  const q = useGet<Items<Ask>>('/ent/approvals'); const [no, setNo] = useState(''); const [why, setWhy] = useState(''); const [busy, setBusy] = useState(false);
  const send = async (path: string, body?: any) => { if (busy) return; setBusy(true); try { const r = await call<{ status: string; note?: string }>('POST', path, body); if (r.status === 'void') show(r.note || STATUS.void(), 'err'); setNo(''); setWhy(''); q.again(); done(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const br = useGet<Items<{ id: string; name: string }>>('/ent/brands'); const w = { total: $t("app.screens.CompanyPanel.in_all", "In all"), monthly: $t("app.screens.CompanyPanel.each_month", "Each month"), daily: $t("app.screens.CompanyPanel.each_day", "Each day") }; const lim = (n: number | null) => n == null ? $t("app.screens.CompanyPanel.no_limit", "no limit") : rupees(n);
  const whose = (l: string, ref: string) => l === 'company' ? $t("app.screens.CompanyPanel.whole", "Whole company") : l === 'zone' ? ref : l === 'brand' ? br.d?.items.find(b => b.id === ref)?.name ?? $t("app.screens.CompanyPanel.one_brand", "One brand") : $t("app.screens.CompanyPanel.one_branch", "One branch");
  const lines = (a: Ask) => changes(a).map(c => `${whose(c.level, c.ref)}: ${c.parts.map(p => `${w[p.key]} ${lim(p.from)} → ${lim(p.to)}`).join(', ')}`);
  const gate = useRef({ open: false }).current;
  const yes = (a: Ask) => onlyOnYes(gate, () => confirm({ title: $t("app.screens.CompanyPanel.yes_q", "Approve this?"), message: [KIND[a.kind]?.() ?? a.kind, a.data?.name ?? a.data?.title, a.amount ? rupees(a.amount) : ''].filter(Boolean).join(' · ') + lines(a).map(l => `\n${l}`).join(''), ok: $t("app.screens.CompanyPanel.approve", "Approve") }), () => send(`/ent/approvals/${a.id}`, { approve: true }));
  return <Section title={$t("app.screens.CompanyPanel.approvals", "Approvals")}>{!q.d ? <Wait q={q} /> : <Card>{q.d.items.length ? order(q.d.items).map(a => <View key={a.id} style={{ paddingVertical: S.sm }}>
    <Text style={T.h3}>{KIND[a.kind]?.() ?? a.kind}{a.amount ? `  ${rupees(a.amount)}` : ''}</Text><Text style={T.small}>{[a.data?.name ?? a.data?.title, a.by, day(a.at)].filter(Boolean).join(' · ')}</Text>{lines(a).map((l, i) => <Text key={i} style={T.small}>{l}</Text>)}
    {no === a.id ? <View style={{ marginTop: S.sm }}><Field label={$t("app.screens.CompanyPanel.why", "Why not?")} value={why} onChangeText={setWhy} maxLength={300} /><Btn small title={$t("app.screens.CompanyPanel.refuse", "Refuse")} disabled={busy || why.trim().length < 3} onPress={() => send(`/ent/approvals/${a.id}`, { approve: false, note: why.trim() })} /></View>
      : a.canDecide ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={$t("app.screens.CompanyPanel.approve", "Approve")} disabled={busy} onPress={() => { void yes(a); }} /><Btn small kind="ghost" title={$t("app.screens.CompanyPanel.refuse", "Refuse")} disabled={busy} onPress={() => { setWhy(''); setNo(a.id); }} /></View>
      : a.mine ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t("app.screens.CompanyPanel.back", "Take back")} disabled={busy} onPress={() => { void send(`/ent/approvals/${a.id}/withdraw`); }} /> : null}</View>)
    : <Text style={T.small}>{$t("app.screens.CompanyPanel.none_wait", "Nothing is waiting.")}</Text>}</Card>}</Section>;
}
function Branches() {
  const [text, setText] = useState(''); const [s, setS] = useState(''); const [more, setMore] = useState<any[]>([]); const [next, setNext] = useState<string | null>(null);
  useEffect(() => { const h = setTimeout(() => setS(text.trim()), 350); return () => clearTimeout(h); }, [text]);
  const path = `/ent/branches?limit=50&q=${encodeURIComponent(s)}`; const q = useGet<Items<any>>(path); useEffect(() => { setMore([]); setNext(q.d?.next ?? null); }, [q.d]);
  const rows = [...(q.d?.items ?? []), ...more];
  return <><Field value={text} onChangeText={setText} placeholder={$t("app.screens.CompanyPanel.find", "Search branches")} accessibilityLabel={$t("app.screens.CompanyPanel.find", "Search branches")} maxLength={60} />
    {!q.d ? <Wait q={q} /> : <Card>{rows.length ? rows.map(b => <Row key={b.id} icon="pin" title={b.name} sub={[b.brand, b.zone, b.city].filter(Boolean).join(' · ')} right={<Mark s={b.status} />} />) : <Text style={T.small}>{$t("app.screens.CompanyPanel.no_branches", "No branches here.")}</Text>}</Card>}
    {next ? <Btn small kind="ghost" title={$t("app.screens.CompanyPanel.more", "Show more")} onPress={() => { const c = next; setNext(null); call<Items<any>>('GET', `${path}&cursor=${c}`).then(r => { setMore(m => [...m, ...r.items]); setNext(r.next ?? null); }).catch(() => setNext(c)); }} /> : null}</>;
}
function Ads({ me, show }: P) {
  const q = useGet<Items<Camp>>('/ent/campaigns'); const [id, setId] = useState<string | null>(null);
  if (id) return <CampView id={id} me={me} show={show} back={() => { setId(null); q.again(); }} />;
  return !q.d ? <Wait q={q} /> : <Card>{q.d.items.length ? q.d.items.map(c => <Row key={c.id} icon="bolt" title={c.name} sub={rupees(c.budget)} right={<Mark s={c.status} />} onPress={() => setId(c.id)} />) : <Text style={T.small}>{$t("app.screens.CompanyPanel.no_ads", "No company campaigns yet.")}</Text>}</Card>;
}
function CampView({ id, me, show, back }: P & { id: string; back: () => void }) {
  const q = useGet<Camp>(`/ent/campaigns/${id}`); const [busy, setBusy] = useState(false); const c = q.d; const parts = (c?.parts ?? []) as Part[]; const can = actions(c?.status ?? '', parts); const write = me.can.includes('campaigns.write');
  const act = async (w: string) => { if (busy) return; if (w === 'stop' && !await confirm({ title: $t("app.screens.CompanyPanel.stop_q", "Stop every part?"), message: $t("app.screens.CompanyPanel.stop_note", "Running parts pause. Parts still in review are cancelled."), ok: $t("app.screens.CompanyPanel.stop", "Stop all parts"), destructive: true })) return;
    setBusy(true); try { const r = await call<{ status: string }>('POST', `/ent/campaigns/${id}/${w}`); if (r.status === 'waiting') show($t("app.screens.CompanyPanel.asked", "Sent to somebody else in the company to approve.")); q.again(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <><Btn small kind="ghost" icon="back" title={$t("app.screens.CompanyPanel.all_ads", "All campaigns")} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={back} />
    {!c ? <Wait q={q} /> : <><Card><Row icon="bolt" title={c.name} sub={`${rupees(c.budget)} · ${rupees(parts.reduce((s, p) => s + (p.spent || 0), 0))} ${$t("app.screens.CompanyPanel.spent", "spent")}`} right={<Mark s={c.status} />} />
      {write ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{can.send ? <Btn small title={$t("app.screens.CompanyPanel.send", "Send for review")} disabled={busy} onPress={() => { void act('send'); }} /> : null}{can.stop ? <Btn small kind="ghost" title={$t("app.screens.CompanyPanel.stop", "Stop all parts")} disabled={busy} onPress={() => { void act('stop'); }} /> : null}{can.resume ? <Btn small kind="ghost" title={$t("app.screens.CompanyPanel.resume", "Start paused parts")} disabled={busy} onPress={() => { void act('resume'); }} /> : null}</View> : null}</Card>
      {parts.length ? <Section title={$t("app.screens.CompanyPanel.parts", "Parts")}><Card>{parts.map(p => <Row key={p.id} icon="shop" title={p.name} sub={`${rupees(p.spent || 0)} / ${rupees(p.budget)}`} right={<Mark s={p.status} />} />)}</Card></Section> : null}</>}</>;
}
const Meter = ({ label, pct, note }: { label: string; pct: number; note: string }) => <View style={{ marginVertical: 6 }} accessible accessibilityLabel={`${label}, ${note}`}><View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', marginBottom: 4 }}><Text style={T.small}>{label}</Text><Text style={T.small}>{note}</Text></View><Bar pct={pct} color={level(pct) === 'full' ? C.danger : level(pct) === 'near' ? C.warn : C.violet} /></View>;
function Budgets() {
  const q = useGet<{ items: Bud[]; company: { monthlySpend: number; spentMonth: number } | null }>('/ent/budgets'); const d = q.d; const w = { total: $t("app.screens.CompanyPanel.in_all", "In all"), monthly: $t("app.screens.CompanyPanel.month", "This month"), daily: $t("app.screens.CompanyPanel.today", "Today") };
  if (!d) return <Wait q={q} />; const say = (s: number, l: number) => `${rupees(s)} / ${rupees(l)}`;
  return <>{d.company ? <Section title={$t("app.screens.CompanyPanel.by_us", "Set by LoopVib")}><Card><Meter label={w.monthly} pct={used(d.company.spentMonth, d.company.monthlySpend) ?? 0} note={say(d.company.spentMonth, d.company.monthlySpend)} /></Card></Section> : null}
    <Section title={$t("app.screens.CompanyPanel.yours", "Your budgets")}>{d.items.length ? d.items.map(b => <Card key={b.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{b.level === 'company' ? $t("app.screens.CompanyPanel.whole", "Whole company") : b.name}</Text>{meters(b).map(m => <Meter key={m.key} label={w[m.key]} pct={used(m.spent, m.limit) ?? 0} note={say(m.spent, m.limit)} />)}</Card>) : <Card><Text style={T.small}>{$t("app.screens.CompanyPanel.no_budgets", "No budgets of your own yet.")}</Text></Card>}</Section></>;
}

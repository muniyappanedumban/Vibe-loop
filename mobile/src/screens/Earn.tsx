import { MoneyTop } from '../components/MoneyTop';
import { WaysToEarn } from '../components/WaysToEarn';
import { plainState } from '../lib/plainState';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { useSwitch } from '../lib/config';
import { Mo } from '../lib/motionKit';
import Svg, { Circle } from 'react-native-svg';
// LoopVib Earn — creator dashboard on the real ledger (vlq #37). Replaces the demo-store "Bag Check" on route 'Earnings'.
// Reads: GET /me/earnings (balances), /me/earnings/ledger (paged entries), /me/earn/status (monetization approval),
//        /me/earnings/statement?month=YYYY-MM (monthly statement). Money from the API is in paise (minor units).
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, ActivityIndicator, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, LoadError, Row, Section, Segmented, StatStrip, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { ago } from '../lib/util';
import { useMoney } from './Money2';
import { useSkyline } from '../theme/skylineHooks';
import { SkylinePills } from '../components/SkylinePills';
import { useAdsEntry } from '../ads/section';
import { IncomeSources, useIncome } from '../components/IncomeSources';
import { MonthButtons, monthName } from '../components/MonthFiles';
import { skyHero } from '../theme/skylineTheme';
// R190 Skyline ON: the cash-out card takes the Skyline hero colour (white text keeps 4.5:1); OFF ('' back) = the dark card as before.
const skyFill = () => skyHero(['', ''])[0] || null;
import type { IconName } from '../components/Icon';
import { date, rupees } from '../lib/locale';
import { count } from '../lib/plural';

type Balances = { currency: string; available: number; pending: number; held: number; payoutRequested: number; paid: number; gross: number; commission: number;
  byKind: Record<string, number>; onHold: boolean; minPayout: number; holdDays: number; canRequestPayout: boolean };
type Entry = { id: string; kind: string; orderId: string | null; gross: number; commission: number; tax: number; net: number; status: string; note: string; at: number; availableAt: number | null; payoutId: string | null };
type Status = { status: string; features: Record<string, boolean>; note: string; requireApproval: boolean; checks: Record<string, boolean>; explain: string };
type Statement = { month: string; opening: number; closing: number; gross: number; commission: number; totalsByKind: Record<string, number>; lines: any[]; note: string };

export const paise = (n: number) => rupees(n);
const KIND_LABEL: Record<string, string> = { tip: 'Props', membership: 'Memberships', gift: 'Gifts', digital: 'Shop', subscription: 'Backstage Pass', campaign: 'Campaigns', refund: 'Refunds', adjustment: 'Adjustments', payout: 'Payouts' };
const KIND_ICON: Record<string, IconName> = { tip: 'spark', membership: 'user', gift: 'gift', digital: 'download', subscription: 'star', campaign: 'chart', refund: 'undo', adjustment: 'gear', payout: 'send' };
const STATUS_TONE: Record<string, string> = { pending: C.inkSoft, available: C.money, held: C.warn, paid: C.violet, requested: C.violet, reversed: C.danger };
const thisMonth = () => new Date().toISOString().slice(0, 7);
const shiftMonth = (m: string, d: number) => { const [y, mo] = m.split('-').map(Number); const t = new Date(Date.UTC(y, mo - 1 + d, 1)); return t.toISOString().slice(0, 7); };

/** Starts again for another account: one person's earnings never stay on the screen for the next, and a late answer has nowhere to land. */
export function EarnDashboard(p: any) { const account = useSession(s => s.activeId); return <Dashboard key={account} {...p} />; }
function Dashboard({ navigation }: any) {
  const [tab, setTab] = useState<'overview' | 'activity' | 'statement'>('overview');
  const ads = useAdsEntry();      // Ads Manager entry (adsManagerApp ON): sign-up for a new person, the Ads pages for an advertiser
  const sky = useSkyline('glow');      // R190 Skyline: the three tabs as pills; null (switch OFF) = today's segmented control
  const [bal, setBal] = useState<Balances | null>(null); const [st, setSt] = useState<Status | null>(null);
  const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const { toast, show } = useToast();
  const load = useCallback(async () => {
    setBusy(true); setErr(null);
    try { const [b, s] = await Promise.all([call<Balances>('GET', '/me/earnings'), call<Status>('GET', '/me/earn/status').catch(() => null)]); setBal(b); setSt(s); }
    catch (e: any) { setErr(/switched off/i.test(e?.message ?? '') ? 'Earn is switched off right now. Money features open when LoopVib turns them on in your region.' : (e?.message ?? 'Could not load your earnings')); }
    finally { setBusy(false); }
  }, []);
  usePulled(() => load());
  useEffect(() => { load(); }, [load]);
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Earn.earn", "Earn")} sub={$t("app.screens.Earn.real_money_only_every_fee_shown", "Real money only — every fee shown")} />
        {ads.show ? <Card style={{ marginBottom: S.md }}><Row icon="chart" title={$t("app.screens.Earn.ads_manager", "Ads Manager")} sub={$t("app.screens.Earn.promote_your_business", "Promote your business")} onPress={() => navigation.navigate(ads.route)} /></Card> : null}
        {sky ? <SkylinePills sky={sky} options={[{ key: 'overview', label: 'Overview' }, { key: 'activity', label: 'Activity' }, { key: 'statement', label: 'Statement' }]} value={tab} onChange={k => setTab(k as typeof tab)} />
          : <Segmented options={[{ key: 'overview', label: 'Overview' }, { key: 'activity', label: 'Activity' }, { key: 'statement', label: 'Statement' }]} value={tab} onChange={setTab} />}
        {err ? <Card style={{ marginTop: S.md }}><Text style={{ color: sky ? sky.c.danger : C.danger, fontWeight: '700' }}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Earn.try_again", "Try again")} onPress={load} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></Card> : null}
        {!bal && busy ? <ListLoading style={{ marginTop: 30 }} /> : null}
        {bal && tab === 'overview' ? <Overview bal={bal} st={st} navigation={navigation} reload={load} show={show} /> : null}
        {tab === 'overview' ? <View style={{ marginTop: S.md }}><WaysToEarn navigation={navigation} not={['creator']} /></View> : null}
        {tab === 'activity' ? <Activity /> : null}
        {tab === 'statement' ? <StatementView /> : null}
      </Screen>
      {toast}
    </View>
  );
}

function Overview({ bal, st, navigation, reload, show }: { bal: Balances; st: Status | null; navigation: any; reload: () => void; show: (m: string, k?: 'ok' | 'err') => void }) {
  const kinds = Object.entries(bal.byKind || {}).filter(([k]) => k !== 'payout').sort((a, b) => b[1] - a[1]);
  const donutOn = useSwitch('earnDonut'), countOn = useSwitch('earnPayoutCountdown'), sky = useSwitch('skyline');   // R72 slice 3 (OFF = as before); R190: under Skyline money is blue, so a gain also says '+'
  const [nextAt, setNextAt] = useState<{ at: number; net: number } | null>(null);
  useEffect(() => { if (!countOn || !bal.pending) return;
    call<{ items: Entry[] }>('GET', '/me/earnings/ledger?limit=100').then(r => { const now = Date.now(); const due = r.items.filter(e => e.status === 'pending' && e.availableAt && e.availableAt > now).sort((a, b) => a.availableAt! - b.availableAt!);
      if (!due.length) return setNextAt(null); const at = due[0].availableAt!; setNextAt({ at, net: due.filter(e => e.availableAt! - at < 86400000).reduce((a, e) => a + e.net, 0) }); }).catch(() => setNextAt(null)); }, [countOn, bal.pending]);
  const income = useIncome();      // income by source (OFF) takes the place of "By stream": one list, not two
  const [applying, setApplying] = useState(false); const flow = useMoney(undefined, null); const books = useMoney('creatorBooks', null), sales = useMoney('creatorSales', null); const ads = useConfig(x => x.cfg.features.adsManager === true && x.cfg.features.partnerships === true);
  const apply = async () => {
    setApplying(true);
    try { await call('POST', '/me/earn/apply', { features: ['tips', 'gifts', 'memberships'] }); show('Application sent — the team will review it'); reload(); }
    catch (e: any) { show(e?.message ?? 'Could not apply', 'err'); } finally { setApplying(false); }
  };
  return (
    <View style={{ marginTop: S.md }}>
      <MoneyTop who="earn" label={$t("app.screens.Earn.available_to_cash_out", "Available to cash out")} amount={paise(bal.available)} note={`${$t("app.screens.Earn.lifetime_gross", "Lifetime gross")} ${paise(bal.gross)} · platform fees ${paise(bal.commission)}`}
        warn={bal.onHold ? $t("app.screens.Earn.payouts_are_on_hold_for_your_account_con", "Payouts are on hold for your account — contact support.") : undefined}><Card dark style={skyFill() ? { backgroundColor: skyFill()!, borderWidth: 0 } : undefined}>
        <Text style={{ color: '#FFFFFF', fontWeight: '700' }}>{$t("app.screens.Earn.available_to_cash_out", "Available to cash out")}</Text>
        <Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(38), letterSpacing: -1.2 }} accessibilityLabel={`Available ${paise(bal.available)}`}>{paise(bal.available)}</Text>
        <Text style={{ color: '#FFFFFF', marginTop: 4 }}>{$t("app.screens.Earn.lifetime_gross", "Lifetime gross")} {paise(bal.gross)} · platform fees {paise(bal.commission)}</Text>
        {bal.onHold ? <Text style={{ color: '#FFD27A', fontWeight: '700', marginTop: 8 }}>{$t("app.screens.Earn.payouts_are_on_hold_for_your_account_con", "Payouts are on hold for your account — contact support.")}</Text> : null}
      </Card></MoneyTop>
      <StatStrip wrap style={{ marginTop: S.md }} items={[
        { label: 'Pending', value: paise(bal.pending), money: true }, { label: 'Held', value: paise(bal.held), money: true },
        { label: 'Requested', value: paise(bal.payoutRequested), money: true }, { label: 'Paid out', value: paise(bal.paid), money: true }]} />
      <Text style={[T.small, { marginTop: 8 }]}>{sayWith($t('app.screens.Earn.new_earnings_stay_pending_for_x', "New earnings stay pending for {x} days (refund window), then become available. Minimum cash-out"), bal.holdDays)} {paise(bal.minPayout)}.</Text>
      {countOn && nextAt ? <Mo motionKey="glow.r72_profile_creator_payout_day_countdown" style={{ marginTop: 8 }}><Card><Text style={T.h3}>{(() => { const d = Math.max(1, Math.ceil((nextAt.at - Date.now()) / 86400000)); return (d === 1 ? $t("app.screens.Earn.available_in_1_day", "{amt} becomes available tomorrow") : $t("app.screens.Earn.available_in_n_days", "{amt} becomes available in {n} days")).replace('{amt}', paise(nextAt.net)).replace('{n}', String(d)); })()}</Text>
        <Text style={T.small}>{date(new Date(nextAt.at), { day: 'numeric', month: 'numeric', year: 'numeric' })}</Text></Card></Mo> : null}
      <Btn title={bal.canRequestPayout ? 'Request payout' : `Cash-out opens at ${paise(bal.minPayout)}`} icon="cash" kind="ink" disabled={!bal.canRequestPayout}
        style={{ marginTop: S.md }} onPress={() => navigation.navigate('Payout')} />
      <Row icon="user" title={$t("app.screens.Earn.memberships", "Memberships")} sub={$t("app.screens.Earn.your_tiers_and_members", "Your tiers and members")} onPress={() => navigation.navigate('Memberships', { tab: 'tiers' })} />
      <Row icon="gift" title={$t("app.screens.Earn.support", "Support")} sub={$t("app.screens.Earn.tip_jar_pausing_tips_refund_policy_gifts", "Tip jar, pausing tips, refund policy, gifts")} onPress={() => navigation.navigate('EarnTools')} />
      {books ? <Row icon="chart" title={$t("app.screens.Earn.costs_and_profit", "Costs and profit")} sub={$t("app.screens.Earn.costs_and_profit_sub", "Your costs, supporters and an estimate")} onPress={() => navigation.navigate('CreatorBooks')} /> : null}
      {sales ? <Row icon="shop" title={$t("app.screens.Earn.shop_links_sessions", "Shop links and sessions")} sub={$t("app.screens.Earn.shop_links_sessions_sub", "Links, booked sessions, shared sales")} onPress={() => navigation.navigate('CreatorSales')} /> : null}
      {ads ? <Row icon="shop" title={$t("app.screens.Earn.partnerships", "Partnerships")} sub={$t("app.screens.Earn.paid_work_with_businesses", "Paid work with businesses")} onPress={() => navigation.navigate('Marketplace')} /> : null}
      {flow ? <Row icon="wallet" title={$t("app.screens.Earn.by_kind", "Income by kind")} sub={$t("app.screens.Earn.by_kind_sub", "Shop, plans and tips, after fees")} onPress={() => navigation.navigate('CashFlow')} /> : null}
      {sales ? <Row icon="calendar" title={$t("app.screens.Earn.my_sessions", "My sessions")} sub={$t("app.screens.Earn.one_to_one", "1:1 time you booked")} onPress={() => navigation.navigate('Coaching')} /> : null}
      <LoopMetrics />
      <FeesCard navigation={navigation} />
      {income ? <IncomeSources navigation={navigation} show={show} /> : <Section title={$t("app.screens.Earn.by_stream", "By stream")}>
        <Card>{donutOn && kinds.filter(([, v]) => v > 0).length ? <StreamDonut kinds={kinds.filter(([, v]) => v > 0)} /> : null}{kinds.length ? kinds.map(([k, v]) => <Row key={k} icon={KIND_ICON[k] ?? 'cash'} title={KIND_LABEL[k] ?? k} right={<Text style={{ fontWeight: '700', color: v < 0 ? C.danger : C.money }}>{sky && v > 0 ? '+' : ''}{paise(v)}</Text>} />)
          : <Text style={T.small}>{$t("app.screens.Earn.no_earnings_yet_props_gifts_memberships_", "No earnings yet. Props, gifts, memberships and Kiosk sales show up here once someone pays.")}</Text>}</Card>
      </Section>}
      {st ? (
        <Section title={$t("app.screens.Earn.monetization", "Monetization")}>
          <Card>
            <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.Earn.status", "Status:")} {st.status === 'none' ? 'not applied' : st.status}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
              {Object.entries(st.checks || {}).map(([k, ok]) => <Chip key={k} icon={ok ? 'check' : 'close'} label={{ adult: '18+ with birth date', notSuspended: 'Good standing', twoFactor: 'Two-factor on' }[k] ?? k} active={ok} />)}
            </View>
            {st.note ? <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Earn.note_from_the_team", "Note from the team:")} {st.note}</Text> : null}
            <Text style={[T.small, { marginTop: 8 }]}>{st.explain}</Text>
            {(st.status === 'none' || st.status === 'rejected') ? <Btn small title={applying ? 'Sending…' : 'Apply for tips, gifts and memberships'} disabled={applying} onPress={apply} style={{ marginTop: 10, alignSelf: 'flex-start' }} /> : null}
          </Card>
        </Section>
      ) : null}
    </View>
  );
}

function Activity() {
  const [items, setItems] = useState<Entry[]>([]); const [next, setNext] = useState<number | null>(null);
  const [kind, setKind] = useState<string>(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const load = async (before?: number | null) => {
    setBusy(true); setErr(null);
    try {
      const q = new URLSearchParams(); if (kind) q.set('kind', kind); if (before) q.set('before', String(before));
      const r = await call<{ items: Entry[]; next: number | null }>('GET', `/me/earnings/ledger?${q.toString()}`);
      setItems(before ? x => [...x, ...r.items] : r.items); setNext(r.next);
    } catch (e: any) { setErr(e?.message ?? 'Could not load activity'); } finally { setBusy(false); }
  };
  usePulled(() => load());
  useEffect(() => { load(); }, [kind]);
  return (
    <View style={{ marginTop: S.md }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingBottom: vsp(8) }}>
        {['', 'tip', 'gift', 'membership', 'digital', 'refund', 'payout', 'adjustment'].map(k => <Chip key={k || 'all'} label={k ? KIND_LABEL[k] : 'All'} active={kind === k} onPress={() => setKind(k)} />)}
      </ScrollView>
      {err ? <LoadError msg={err} onRetry={() => load(items.length ? next : null)} /> : null}
      {items.map(e => (
        <Card key={e.id} style={{ marginBottom: 8 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
            <View style={{ flex: 1 }}>
              <Text style={{ fontWeight: '700', color: C.ink }}>{KIND_LABEL[e.kind] ?? e.kind}</Text>
              <Text style={T.small}>{ago(e.at)} · <Text style={{ color: STATUS_TONE[e.status] ?? C.inkSoft, fontWeight: '700' }}>{plainState(e.status, $t)}</Text>{e.status === 'pending' && e.availableAt ? ` · ${sayWith($t('app.screens.Earn.ready_on', 'ready on {x}'), date(new Date(e.availableAt)))}` : ''}</Text>
              {e.gross ? <Text style={T.small}>{$t("app.screens.Earn.gross", "Gross")} {paise(e.gross)} · fee {paise(e.commission)}{e.tax ? ` · tax ${paise(e.tax)}` : ''}</Text> : null}
              {e.note ? <Text style={T.small} numberOfLines={2}>{e.note}</Text> : null}
            </View>
            <Text style={{ fontWeight: '800', color: e.net < 0 ? C.danger : C.money }}>{e.net > 0 ? '+' : ''}{paise(e.net)}</Text>
          </View>
        </Card>
      ))}
      {!busy && !items.length && !err ? <Text style={T.small}>{$t("app.screens.Earn.nothing_here_yet", "Nothing here yet.")}</Text> : null}
      {busy ? <ActivityIndicator color={C.violet} style={{ marginTop: 10 }} /> : next ? <Btn small kind="ghost" title={$t("app.screens.Earn.load_more", "Load more")} onPress={() => load(next)} style={{ alignSelf: 'center' }} /> : null}
    </View>
  );
}

function StatementView() {
  const [month, setMonth] = useState(thisMonth()); const [s, setS] = useState<Statement | null>(null);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0); const { toast, show } = useToast(); const papers = useSwitch('invoicePdf');
  useEffect(() => {
    let live = true; setBusy(true); setErr(null); setS(null);      // never last month's numbers under this month's name
    call<Statement>('GET', `/me/earnings/statement?month=${month}`).then(r => live && setS(r)).catch(e => live && setErr(e?.message ?? $t('app.screens.Earn.no_statement', 'Could not load the statement'))).finally(() => live && setBusy(false));
    return () => { live = false; };
  }, [month, n]);
  return (
    <View style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Btn small kind="ghost" title={$t('app.screens.Earn.prev', '‹ Prev')} onPress={() => setMonth(shiftMonth(month, -1))} />
        <Text style={{ flexShrink: 1, textAlign: 'center', fontWeight: '800', color: C.ink, fontSize: vfs(16) }}>{monthName(month)}</Text>
        <Btn small kind="ghost" title={$t("app.screens.Earn.next", "Next ›")} disabled={month >= thisMonth()} onPress={() => setMonth(shiftMonth(month, 1))} />
      </View>
      {err ? <LoadError msg={err} onRetry={() => setN(n + 1)} style={{ marginTop: 8 }} /> : null}
      {busy && !s ? <ListLoading style={{ marginTop: 20 }} /> : null}
      {s ? (<>
        <StatStrip style={{ marginTop: S.md }} items={[{ label: 'Opening', value: paise(s.opening), money: true }, { label: 'Gross', value: paise(s.gross), money: true },
          { label: 'Fees', value: paise(s.commission), money: true }, { label: 'Closing', value: paise(s.closing), money: true }]} />
        <Card style={{ marginTop: S.md }}>{Object.keys(s.totalsByKind).length ? Object.entries(s.totalsByKind).map(([k, v]) => <Row key={k} icon={KIND_ICON[k] ?? 'cash'} title={KIND_LABEL[k] ?? k} right={<Text style={{ fontWeight: '700', color: C.ink }}>{paise(v)}</Text>} />)
          : <Text style={T.small}>{$t("app.screens.Earn.no_activity_this_month", "No activity this month.")}</Text>}</Card>
        <Text style={[T.small, { marginTop: 8 }]}>{count(s.lines.length, $t("app.screens.Earn.line", "line"), $t("app.screens.Earn.line_other", "lines"))} · {s.note}</Text>
        {papers ? <MonthButtons key={month} month={month} path={(m, end) => `/me/earnings/statement?month=${m}&format=${end}`} name="loopvib-earnings" show={show} /> : null}
      </>) : null}{toast}
    </View>
  );
}

type Fees = { fees: { kind: string; feePct: number; youKeepPct: number }[]; month: { label: string; earned: number; fee: number; sales: number; refunds: number } };
/** R137: what LoopVib keeps of each kind of sale, before anyone pays. Every number is the server's. OFF: features.creatorFees. */
function FeesCard({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).creatorFees === true); const [f, setF] = useState<Fees | null>(null); const [err, setErr] = useState(false);
  const load = () => { setErr(false); call<Fees>('GET', '/me/earnings/fees').then(setF).catch(() => setErr(true)); };
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return null;
  return (
    <Section title={$t("app.screens.Earn.fees_and_this_month", "Fees and this month")}>
      <Card>
        {err ? <Btn small kind="ghost" title={$t("app.screens.Earn.try_again", "Try again")} onPress={load} style={{ alignSelf: 'flex-start' }} /> : !f ? <ListLoading /> : <>
          <Row icon="cash" title={$t("app.screens.Earn.earned_this_month", "Earned this month")} sub={`${$t("app.screens.Earn.sales", "Sales")}: ${f.month.sales} · ${$t("app.screens.Earn.refunds", "Refunds")}: ${f.month.refunds} · ${$t("app.screens.Earn.platform_fee", "Platform fee")}: ${paise(f.month.fee)}`} right={<Text style={{ fontWeight: '700', color: f.month.earned < 0 ? C.danger : C.money }}>{paise(f.month.earned)}</Text>} />
          {f.fees.map(x => <Row key={x.kind} icon={KIND_ICON[x.kind] ?? 'cash'} title={KIND_LABEL[x.kind] ?? x.kind} sub={`${$t("app.screens.Earn.you_keep", "You keep")} ${x.youKeepPct}%`} right={<Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.Earn.fee", "Fee")} {x.feePct}%</Text>} />)}
          <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Earn.fees_note", "The fee comes out of each sale. The buyer pays nothing extra for it.")}</Text>
        </>}
        <Row icon="star" title={$t("app.screens.Earn.my_plan", "My plan")} sub={$t("app.screens.Earn.my_plan_sub", "What you pay LoopVib and when it renews")} onPress={() => navigation.navigate('Subscription')} />
      </Card>
    </Section>
  );
}

/** PRD-187/189: real Loop numbers from GET /me/earn/loop-metrics. "—" means not enough data yet; nothing is estimated. */
function LoopMetrics() {
  const [m, setM] = useState<any>(null);
  useEffect(() => { call<any>('GET', '/me/earn/loop-metrics').then(setM).catch(() => setM(null)); }, []);
  if (!m) return null;
  const pct = (x: number | null) => (x == null ? '—' : `${Math.round(x * 100)}%`);
  return (
    <Section title={$t("app.screens.Earn.loops_supporters", "Posts and supporters")}>
      <StatStrip wrap items={[{ label: 'Testing', value: String(m.loops.testing) }, { label: 'Finished', value: String(m.loops.finished) }, { label: 'Released', value: String(m.loops.released) }, { label: 'Release rate', value: pct(m.conversionRate) }]} />
      <Card style={{ marginTop: 8 }}>
        <Row icon="users" title={$t("app.screens.Earn.paying_supporters", "Paying supporters")} sub={$t("app.screens.Earn.people_who_have_paid_you_at_least_once", "People who have paid you at least once")} right={<Text style={{ fontWeight: '700', color: C.ink }}>{m.verifiedRelationships}</Text>} />
        <Row icon="cash" title={$t("app.screens.Earn.cost_per_paying_supporter", "Cost per paying supporter")} sub={m.costLogged ? 'From the costs you logged' : 'Log your costs to see this'} right={<Text style={{ fontWeight: '700', color: C.ink }}>{m.costPerVerifiedRelationship == null ? '—' : rupees(m.costPerVerifiedRelationship)}</Text>} />
        <Text style={[T.small, { marginTop: 6 }]}>“—” means not enough data yet. Nothing here is estimated.</Text>
      </Card>
    </Section>
  );
}

// R72 slice 3 (features.earnDonut): the same "By stream" numbers as a ring, each stream's share of the positive total.
const RING = ['#7B3FE4', '#2FB67C', '#FF8A3D', '#FF3D9A', '#3D8BFF', '#F5C542', '#8A8FA3'];
function StreamDonut({ kinds }: { kinds: [string, number][] }) {
  const total = kinds.reduce((a, [, v]) => a + v, 0); const r = 44, c = 2 * Math.PI * r; let off = 0;
  return <Mo motionKey="glow.r72_profile_creator_earning_source_donut" style={{ flexDirection: 'row', alignItems: 'center', gap: 16, marginBottom: 8 }}>
    <Svg width={110} height={110} viewBox="0 0 110 110" accessibilityLabel={kinds.map(([k, v]) => `${KIND_LABEL[k] ?? k} ${Math.round((v / total) * 100)}%`).join(', ')}>
      {kinds.map(([k, v], i) => { const len = (v / total) * c; const el = <Circle key={k} cx={55} cy={55} r={r} stroke={RING[i % RING.length]} strokeWidth={14} fill="none" strokeDasharray={`${len} ${c - len}`} strokeDashoffset={-off} transform="rotate(-90 55 55)" />; off += len; return el; })}
    </Svg>
    <View style={{ flex: 1, gap: 4 }}>{kinds.map(([k, v], i) => <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: RING[i % RING.length] }} /><Text style={T.small}>{KIND_LABEL[k] ?? k} · {Math.round((v / total) * 100)}%</Text></View>)}</View>
  </Mo>;
}

// Ads Manager app screens (read only in this version: nothing here saves, charges or sends).
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Header, Screen, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { useSkyline } from '../theme/skylineHooks';
import { LinearGradient } from 'expo-linear-gradient';
import { SkylinePills } from '../components/SkylinePills';
import { ApiError } from '../lib/api';
import { Advertiser, Campaign, Invoice, loadAccount, loadCampaigns, loadInvoices } from './api';
import { Tone, rupees, statusOf, summarize, toneOf } from './model';
import { KindTag, SayTag, statusText } from './adExtras';
import { isFreeAd } from './adWords';
import { CampaignDetail } from './readScreens';
import { Fx, useMotion } from '../lib/motion';
import { t as $t, useSwitch } from '../lib/config';
import { RoundPart } from '../components/MoneyTop';
import { num } from '../lib/locale';

const TONE_COLOR: Record<Tone, string> = { ok: C.violet, warn: C.pink, bad: C.pink, muted: C.inkSoft };
const TONE_BG: Record<Tone, string> = { ok: C.violetSoft, warn: C.pinkSoft, bad: C.pinkSoft, muted: C.track };

function StatusTag({ status }: { status: string }) {
  const t = toneOf(status);
  return <Tag label={statusText(status).toUpperCase()} color={TONE_COLOR[t]} bg={TONE_BG[t]} />;   // ads 26 Dec G10: one plain word on every list
}

function useLoad<T>(fn: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(true);
  const run = useCallback(() => { setBusy(true); setErr(null); fn().then(setData).catch((e: unknown) => setErr(e instanceof ApiError ? e.message : 'Could not load. Check your connection.')).finally(() => setBusy(false)); }, [fn]);
  useEffect(() => { run(); }, [run]);
  return { data, err, busy, run };
}

// R190 Skyline (owner 12 Dec, preview "Ads Manager"): KPI tiles two to a row, campaigns as cards with a spend bar and status
// filter pills, the wallet as the hero. Switch OFF (sky null): the screens below are unchanged.
type Sky = NonNullable<ReturnType<typeof useSkyline>>;
function Kpi({ sky, label, value, sub }: { sky: Sky; label: string; value: string; sub?: string }) {
  return <View style={{ flexBasis: '47%', flexGrow: 1, minWidth: 140, alignSelf: 'stretch', backgroundColor: sky.c.surface, borderRadius: sky.radius.card, borderWidth: 1, borderColor: sky.c.line, padding: sky.space.l, gap: 2 }}>
    <Text style={[sky.type.small, { color: sky.c.inkSoft }]} numberOfLines={1}>{label}</Text>
    <Text style={[sky.type.title, { color: sky.c.ink }]} numberOfLines={1} adjustsFontSizeToFit>{value}</Text>
    {sub ? <Text style={[sky.type.small, { color: sky.c.inkSoft }]} numberOfLines={2}>{sub}</Text> : null}</View>;
}
const C_HERO = ['#1a1470', '#2f6bff', '#ff6a4d'];      // the approved C look (owner 19 Dec): ink blue to a warm corner, same in light, dark and glass
function Hero({ sky, label, value, sub }: { sky: Sky; label: string; value: string; sub?: string }) {
  return <LinearGradient colors={C_HERO as any} locations={[0, 0.55, 1]} start={{ x: 0, y: 1 }} end={{ x: 1, y: 0 }} style={{ borderRadius: 28, padding: sky.space.l, paddingVertical: vsp(22), gap: 2, marginBottom: sky.space.md }}>
    <Text style={[sky.type.small, { color: sky.c.onAccent, opacity: 0.85 }]}>{label}</Text>
    <Text style={[sky.type.title, { color: '#fff', fontSize: vfs(40), letterSpacing: -1 }]} numberOfLines={1} adjustsFontSizeToFit>{value}</Text>
    {sub ? <Text style={[sky.type.small, { color: sky.c.onAccent, opacity: 0.85 }]}>{sub}</Text> : null}</LinearGradient>;
}
function SpendBar({ sky, spent, budget }: { sky: Sky; spent: number; budget: number }) {
  const f = budget > 0 ? Math.min(1, Math.max(0, spent / budget)) : 0;
  return <View accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(f * 100) }} style={{ height: 6, borderRadius: 3, backgroundColor: sky.c.surface2, overflow: 'hidden', marginTop: 8 }}>
    <View style={{ width: `${f * 100}%`, height: 6, borderRadius: 3, backgroundColor: sky.c.accent }} /></View>;
}
/** The LoopVib look (features.loopLook): how much of the budget is used, as our ring with the number in it. Nothing for a free ad. */
function BudgetRing({ spent, budget }: { spent: number; budget: number }) {
  const on = useSwitch('loopLook'); if (!on || !(budget > 0)) return null; const f = Math.min(1, Math.max(0, spent / budget)), p = Math.round(f * 100);
  return <View accessible accessibilityRole="progressbar" accessibilityLabel={$t('app.ads.screens.budget_used', 'Budget used')} accessibilityValue={{ min: 0, max: 100, now: p, text: `${p}%` }} style={{ width: 64, height: 64, alignItems: 'center', justifyContent: 'center' }}><RoundPart part={f} size={64} />
    <Text style={[T.small, { position: 'absolute', color: C.ink, fontWeight: '800' }]}>{p}%</Text></View>;
}
const FILTERS = [['all', 'All'], ['active', 'Running'], ['review', 'In review'], ['paused', 'Paused']] as const;
const inFilter = (k: string, st: string) => k === 'all' || (k === 'review' ? st === 'pending' || st === 'changes' : st === k);

function Notice({ text }: { text: string }) {
  return <Card><Text style={T.body}>{text}</Text></Card>;
}

export function DashboardScreen() {
  const account = useLoad<Advertiser>(loadAccount);
  const campaigns = useLoad<Campaign[]>(loadCampaigns);
  const s = campaigns.data ? summarize(campaigns.data) : null;
  const sky = useSkyline('glow'); const moKpi = useMotion('glow.ads_manager_kpis'); const moWallet = useMotion('glow.wallet_top_up');
  if (sky) return (
    <Screen>
      <Header title={$t('app.ads.screens.title', 'Ads Manager')} sub={account.data?.businessName} back={false} />
      {account.err ? <Notice text={account.err} /> : null}
      {account.data ? <Fx on={moWallet} kind="pop" trigger={account.data.wallet} changesOnly><Hero sky={sky} label={$t('app.ads.screens.wallet', 'Wallet balance')} value={rupees(account.data.wallet)} sub={$t('app.ads.screens.prepaid', 'Prepaid. It pays for ads only.')} /></Fx> : null}
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {s ? <Fx on={moKpi} kind="rise" trigger={s.spent}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: sky.space.md }}>
        <Kpi sky={sky} label={$t('app.ads.screens.running', 'Running')} value={String(s.active)} sub={$t('app.ads.screens.of_n', 'of {n} campaigns').replace('{n}', String(s.total))} />
        <Kpi sky={sky} label={$t('app.ads.screens.look', 'Needs a look')} value={String(s.needsAttention)} sub={$t('app.ads.screens.look_sub', 'in review or to change')} />
        <Kpi sky={sky} label={$t('app.ads.screens.spent', 'Spent')} value={rupees(s.spent)} sub={$t('app.ads.screens.left', '{a} left in budgets').replace('{a}', rupees(s.remaining))} />
        <Kpi sky={sky} label={$t('app.ads.screens.down', 'Turned down')} value={String(s.rejected)} sub={$t('app.ads.screens.down_sub', 'see each note')} />
      </View></Fx> : null}
      {s && s.total === 0 ? <Notice text={$t('app.ads.screens.dash_empty', 'No campaigns yet. Your numbers show here once your first campaign is sent.')} /> : null}
    </Screen>
  );
  return (
    <Screen>
      <Header title={$t('app.ads.screens.title', 'Ads Manager')} sub={account.data?.businessName} back={false} />
      {account.err ? <Notice text={account.err} /> : null}
      {account.data ? <Card><Text style={T.tiny}>{$t('app.ads.screens.wallet', 'Wallet balance').toUpperCase()}</Text><Text style={T.h2}>{rupees(account.data.wallet)}</Text></Card> : null}
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {s ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {([[$t('app.ads.screens.running', 'Running'), String(s.active), $t('app.ads.screens.of_n', 'of {n} campaigns').replace('{n}', String(s.total))], [$t('app.ads.screens.look', 'Needs a look'), String(s.needsAttention), $t('app.ads.screens.look_sub', 'in review or to change')], [$t('app.ads.screens.spent', 'Spent'), rupees(s.spent), $t('app.ads.screens.left', '{a} left in budgets').replace('{a}', rupees(s.remaining))], [$t('app.ads.screens.down', 'Turned down'), String(s.rejected), $t('app.ads.screens.down_sub', 'see each note')]] as const).map(([a, b, c]) =>
          <Card key={a} style={{ flexBasis: '47%', flexGrow: 1 }}><Text style={T.tiny}>{a.toUpperCase()}</Text><Text style={T.h2}>{b}</Text><Text style={T.small}>{c}</Text></Card>)}
      </View> : null}
      {s && s.total === 0 ? <Notice text={$t('app.ads.screens.dash_empty', 'No campaigns yet. Your numbers show here once your first campaign is sent.')} /> : null}
    </Screen>
  );
}

export function CampaignsScreen() {
  const campaigns = useLoad<Campaign[]>(loadCampaigns);
  const [open, setOpen] = useState<string | null>(null);   // R176 row 3 (bg vibeloop4): a campaign opens its detail, read only
  const pick = open ? campaigns.data?.find(c => c.id === open) : null;
  const sky = useSkyline('glow'); const [f, setF] = useState<string>('all'); const ring = useSwitch('loopLook');
  if (pick) return <CampaignDetail campaign={pick} onBack={() => setOpen(null)} />;
  if (sky) { const rows = campaigns.data ?? []; return (
    <Screen>
      <Header title={$t('app.ads.screens.campaigns', 'Campaigns')} back={false} />
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {rows.length ? <SkylinePills sky={sky} value={f} onChange={setF} options={FILTERS.map(([k, l]) => ({ key: k, label: `${l} ${rows.filter(c => inFilter(k, c.status)).length}` }))} /> : null}
      {campaigns.data && rows.length === 0 ? <Notice text={$t('app.ads.screens.none', 'No campaigns yet. Start one in the web Ads Manager. It shows here once it is sent for review.')} /> : null}
      {rows.filter(c => inFilter(f, c.status)).map(c => (
        <Card key={c.id} onPress={() => setOpen(c.id)}>
          <View style={{ flexDirection: 'row', flexWrap: ring ? 'wrap' : 'nowrap', justifyContent: 'space-between', alignItems: 'center', gap: sky.space.md }}>
            <BudgetRing spent={c.spent} budget={c.budget} />
            <Text style={[sky.type.label, { color: sky.c.ink, flex: 1, minWidth: ring ? 120 : undefined, fontWeight: '700', fontSize: vfs(16) }]} numberOfLines={ring ? 2 : 1}>{c.name}</Text>
            <KindTag c={c as any} />{(c as any).say ? <SayTag c={c as any} upper /> : <StatusTag status={statusOf(c)} />}
          </View>
          <Text style={[sky.type.small, { color: sky.c.inkSoft, marginTop: 2 }]} numberOfLines={1}>{c.objective}</Text>
          {ring ? null : <SpendBar sky={sky} spent={c.spent} budget={c.budget} />}
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginTop: 6 }}>
            <Text style={[sky.type.small, { color: sky.c.ink }]}>{isFreeAd(c as any) ? $t('app.ads.plain.free_short', 'Free ad, no money taken') : `${rupees(c.spent)} of ${rupees(c.budget)}`}</Text>
            {c.impressions != null ? <Text style={[sky.type.small, { color: sky.c.inkSoft }]}>{$t("app.ads.screens.n_seen", "{n} seen").replace('{n}', () => num(c.impressions!))}</Text> : null}
          </View>
          {c.reviewNote ? <Text style={[sky.type.small, { color: sky.c.inkSoft, marginTop: 4 }]}>{c.reviewNote}</Text> : null}
        </Card>
      ))}
    </Screen>
  ); }
  return (
    <Screen>
      <Header title={$t('app.ads.screens.campaigns', 'Campaigns')} back={false} />
      {campaigns.err ? <Notice text={campaigns.err} /> : null}
      {campaigns.data && campaigns.data.length === 0 ? <Notice text={$t('app.ads.screens.none', 'No campaigns yet. Start one in the web Ads Manager. It shows here once it is sent for review.')} /> : null}
      {campaigns.data?.map(c => (
        <Pressable key={c.id} onPress={() => setOpen(c.id)} accessibilityRole="button" accessibilityLabel={`${c.name}, open`}><Card>
          <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
            <Text style={[T.h3, { flex: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}</Text>
            <KindTag c={c as any} />{(c as any).say ? <SayTag c={c as any} upper /> : <StatusTag status={statusOf(c)} />}
          </View>
          <Text style={T.small}>{isFreeAd(c as any) ? $t('app.ads.plain.free_short', 'Free ad, no money taken') : `Budget ${rupees(c.budget)} · Spent ${rupees(c.spent)}`}</Text>
          {c.reviewNote ? <Text style={T.small}>{c.reviewNote}</Text> : null}
        </Card></Pressable>
      ))}
    </Screen>
  );
}

export function BillingScreen() {
  const account = useLoad<Advertiser>(loadAccount);
  const invoices = useLoad<Invoice[]>(loadInvoices);
  const sky = useSkyline('glow');
  if (sky) return (
    <Screen>
      <Header title={$t('app.ads.screens.billing', 'Billing')} back={false} />
      {account.data ? <Hero sky={sky} label={$t("app.ads.screens.available", "Available")} value={rupees(account.data.wallet)} sub={$t('app.ads.screens.prepaid', 'Prepaid. It pays for ads only.')} /> : null}
      {account.err ? <Notice text={account.err} /> : null}
      {invoices.err ? <Notice text={invoices.err} /> : null}
      {invoices.data && invoices.data.length === 0 ? <Notice text={$t('app.ads.screens.no_invoices', 'No invoices yet. They appear after your first payment.')} /> : null}
      {invoices.data?.length ? <Card>{invoices.data.map((i, n) => (
        <View key={i.id} style={{ flexDirection: 'row', alignItems: 'center', gap: sky.space.md, paddingVertical: vsp(10), borderTopWidth: n ? 1 : 0, borderTopColor: sky.c.line }}>
          <View style={{ flex: 1 }}><Text style={[sky.type.label, { color: sky.c.ink, fontWeight: '700' }]} numberOfLines={1}>{$t("app.ads.screens.invoice_n", "Invoice {n}").replace('{n}', () => String(i.number))}</Text>
            <Text style={[sky.type.small, { color: sky.c.inkSoft }]}>{i.month} · GST included</Text></View>
          <Text style={[sky.type.label, { color: sky.c.ink, fontWeight: '700' }]}>{rupees(i.gross)}</Text>
        </View>))}</Card> : null}
    </Screen>
  );
  return (
    <Screen>
      <Header title={$t('app.ads.screens.billing', 'Billing')} back={false} />
      {account.data ? <Card><Text style={T.tiny}>{$t('app.ads.screens.wallet', 'Wallet balance').toUpperCase()}</Text><Text style={T.h2}>{rupees(account.data.wallet)}</Text><Text style={T.small}>{$t("app.ads.screens.prepaid_it_pays_for_ads_only", "Prepaid. It pays for ads only.")}</Text></Card> : null}
      {account.err ? <Notice text={account.err} /> : null}
      {invoices.err ? <Notice text={invoices.err} /> : null}
      {invoices.data && invoices.data.length === 0 ? <Notice text={$t('app.ads.screens.no_invoices', 'No invoices yet. They appear after your first payment.')} /> : null}
      {invoices.data?.map(i => (
        <Card key={i.id}>
          <Text style={T.h3}>{i.number}</Text>
          <Text style={T.small}>{i.month} · {rupees(i.gross)} (GST {rupees(i.tax)})</Text>
        </Card>
      ))}
    </Screen>
  );
}

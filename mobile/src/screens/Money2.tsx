import { cards, longsOf, type Long } from '../lib/planLengths';
import { LongPick } from '../components/PlanLong';
import { AlsoHere } from '../components/AlsoHere';
import { MoneyTop, PrintBand, StateRing, useMoneyTop } from '../components/MoneyTop';
import { stateOf } from '../lib/moneyRing';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { plainState } from '../lib/plainState';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { payTitle, payShown, usePayShown, type PayKind } from '../lib/payShown';
import { FeeLine } from '../components/FeeLine';
import { appOf, appsOf, every, type App } from '../lib/myPlan';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { PlanTrial } from '../components/PlanTrial';
import { PlayPlans } from '../components/PlayPlans';
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { usePulled } from '../lib/usePulled';
import { date } from '../lib/locale';
import { tall, twoLines } from '../lib/tall';
import { rupees } from '../lib/billPreview';
// Admin-switchable money features. Each screen renders only when the server config enables it (money && feature).
// Payments use the payment provider's hosted checkout (one checkout: the server picks the gateway) — no card data touches the app.
import { Shine, Steps, Mo } from '../lib/motionKit';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking, StyleSheet, ActivityIndicator } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, PRISM, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Tag, NotReady, useToast, Section, Remark, Toggle, LoadState } from '../components/UI';
import { Icon } from '../components/Icon';
import * as DocumentPicker from 'expo-document-picker';
import { uploadMedia } from '../lib/uploads';
import { Media } from '../components/Lens';
import { mediaUri } from '../lib/mediaUri';
import { call, online, useSession } from '../lib/api';
import { useConfig, useSwitch, useT } from '../lib/config';
import { creator } from '../store/useSocial';
import { openPaymentResult } from './Payments';
import { useFiles } from '../components/useFiles';
import { askedAmount, askedSay } from '../lib/paySay';
import { RefundRule } from '../components/RefundRule';
import { PlanBuy } from '../components/PlanBuy';
import { MorePeople } from '../components/MorePeople';
import { PartsOffer } from '../components/PayParts';

/** Money parts: the switch, the part's own flag, and (Z2) the kind of payment the admin has to have opened for this person. null = nothing is paid here (ads shown, own income). */
export const useMoney = (flag: string | undefined, kind: PayKind | null) => useConfig(s => s.cfg.features.money === true && (!flag || s.cfg.features[flag] === true) && (kind === null || payShown(s.cfg, kind)));
type Price = { amount: number; currency: string; display: string };
type Product = { id: string; creatorId: string; title: string; desc: string; price: Price; mediaUrl?: string | null; locked?: boolean; owned?: boolean; kind: string; stock?: number | null; active: boolean };
type Plan = { of?: string; perMonth?: string; less?: number; module?: string; trialDays?: number; id: string; name: string; perks: string[]; period: string; price: Price };

function Off({ what }: { what: string }) {   // R114 remark: the money switch's note
  return <Screen><Header title={what} /><Card style={{ alignItems: 'center', gap: 8, paddingVertical: vsp(30) }}><Icon name="lock" size={40} color={C.inkSoft} /><Text style={T.h3}>{$t("app.screens.Money2.not_switched_on", "Not switched on")}</Text><Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Money2.vibeloop_hasn_t_enabled", "LoopVib hasn't enabled")} {what} {$t("app.screens.Money2.in_your_region_yet", "in your region yet.")}</Text><Remark feature="money" /></Card></Screen>;
}
/** head: 'X-Pay-Parts' when the person chose to pay in parts (components/PayParts.tsx). */
export async function checkout(path: string, body: any, show: (m: string, k?: 'ok' | 'err') => void, head?: Record<string, string>) {
  try {
    const r = await call<any>('POST', path, body, undefined, undefined, false, head);
    if (r.payUrl) { show(r.testMode ? $t('app.Money2.opening_test_checkout', 'Opening TEST checkout…') : $t('app.Money2.opening_secure_checkout', 'Opening secure checkout…')); Linking.openURL(r.payUrl); if (r.orderId) openPaymentResult(r.orderId); } else if (r.orderId) openPaymentResult(r.orderId); else show(r.message ?? 'Order created', 'ok');
  } catch (e: any) { show(e.message, 'err'); }
}
/** Which ways to pay are switched on (Mission Control → payment methods, /app-config payments.methods). The hosted
 *  checkout shows exactly these; this line just tells people before they tap Buy. Older servers: nothing shown. */
export function PayMethods({ kind }: { kind?: PayKind } = {}) {
  const m = useConfig(st => (st.cfg as any).payments?.methods), own = useConfig(st => { const l = (st.cfg as any).pay?.own; return !!kind && Array.isArray(l) && l.includes(kind); });
  if (own) return <Text style={[T.small, { marginBottom: 8 }]}>{$t('app.screens.Money2.pay_own_upi', 'Pay with any UPI app or by scanning a QR code.')}</Text>;
  if (!m) return null;
  const upi = m.upi?.enabled ? `UPI${[m.upi.intent && 'app', m.upi.collect && 'UPI ID', m.upi.qr && 'QR'].filter(Boolean).length ? ` (${[m.upi.intent && 'app', m.upi.collect && 'UPI ID', m.upi.qr && 'QR'].filter(Boolean).join(' · ')})` : ''}` : null;
  const ways = [upi, m.card && 'cards', m.netbanking && 'netbanking', m.wallet && 'wallets'].filter(Boolean);
  const onlyUpi = m.upi?.enabled && !m.card && !m.netbanking && !m.wallet;
  return <Text style={[T.small, { marginBottom: 8 }]}>{ways.length ? `Pay by ${ways.join(', ')}.` : 'Payments are paused right now.'}{m.minOrder ? ` Minimum ${rupees(m.minOrder)}.` : ''}{onlyUpi && m.upi?.maxPerTxn ? ` UPI limit ${rupees(m.upi.maxPerTxn)} per payment.` : ''}</Text>;
}

/** #259: paid files are only for buyers — GET /store/products/{id}/access returns a short-lived signed link. */
export async function openPurchase(id: string, show: (m: string, k?: 'ok' | 'err') => void) {
  try { const r = await call<{ url: string }>('GET', `/store/products/${id}/access`); const u = r.url.startsWith('/') ? useSession.getState().apiUrl + r.url : r.url; Linking.openURL(u); }
  catch (e: any) { show(e?.status === 403 ? $t('app.Money2.not_confirmed', "Your payment isn't confirmed yet. Try again in a minute.") : e.message, 'err'); }
}

/** What you bought or claimed (GET /me/purchases). */
export function Purchases({ navigation }: any) {
  const walletOn = useWalletOn();
  const [xs, setXs] = useState<(Product & { paidAt?: number | null })[] | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<any[]>('GET', '/me/purchases').then(setXs).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Money2.my_purchases", "My purchases")} sub={$t("app.screens.Money2.files_you_bought_or_claimed_in_the_kiosk", "Files you bought or claimed in the Kiosk")} />
      {err ? <View><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Money2.try_again", "Try again")} onPress={load} /></View>
        : !xs ? <ListLoading style={{ marginTop: 24 }} />
        : !xs.length ? <LoadState empty={$t("app.screens.Money2.nothing_yet_items_you_buy_in_the_kiosk_s", "Nothing yet. Items you buy in the Kiosk show up here.")} {...nextStep({ route: 'Stash', title: $t('app.next.kiosk', 'Look in the Kiosk') })} />
        : xs.map(p => <Card key={p.id} style={{ marginBottom: 8 }}><Text style={T.h3}>{p.title}</Text><Text style={T.small}>{p.price.amount === 0 ? 'Free' : p.price.display}{p.paidAt ? ` · paid ${date(new Date(p.paidAt), { day: 'numeric', month: 'numeric', year: 'numeric' })}` : ''}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="ghost" title={$t("app.screens.Money2.open", "Open")} onPress={() => openPurchase(p.id, show)} />
              {(p as any).orderId ? <Btn small kind="ghost" title={$t("app.screens.Money2.request_a_refund", "Request a refund")} onPress={() => navigation.navigate('RefundRequests', { orderId: (p as any).orderId, title: p.title })} /> : null}</View></Card>)}
      <Btn kind="ghost" title={$t("app.screens.Money2.my_refund_requests", "My refund requests")} style={{ marginTop: 8 }} onPress={() => navigation.navigate('RefundRequests')} />
      {walletOn ? <Btn kind="ghost" icon="book" title={$t("app.screens.Money2.money_tools", "My money tools")} style={{ marginTop: 8 }} onPress={() => navigation.navigate('MyWallet')} /> : null}
    </Screen>{toast}</View>
  );
}

const pickFile = async () => {
  const r = await require('expo-document-picker').getDocumentAsync({ copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0];
  return a ? { uri: a.uri as string, mime: (a.mimeType ?? 'application/octet-stream') as string, name: a.name as string } : null;
};
/** A new Kiosk item. A paid one needs the file its buyers get; the server may ask to look at the price again (R71 priceCheck): then the item stays listed and the form stays open. */
function SellForm({ show, reload, onDone }: { show: (m: string, k?: any) => void; reload: () => void; onDone: () => void }) {
  const [title, setTitle] = useState(''); const [price, setPrice] = useState(''); const [desc, setDesc] = useState('');
  const [file, setFile] = useState<{ url: string; name: string } | null>(null); const [rights, setRights] = useState(false); const [busy, setBusy] = useState(''); const [made, setMade] = useState<{ id: string; note: string } | null>(null);
  const pick = async () => {
    try {
      const a = await pickFile(); if (!a) return;
      setBusy($t("app.screens.Money2.uploading", "Uploading…")); const up = await uploadMedia(a.uri, a.mime, a.name, p => setBusy(`${$t("app.screens.Money2.uploading", "Uploading…")} ${Math.round(p * 100)}%`)); setFile({ url: up.url, name: a.name }); setRights(false);
    }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); }
  };
  const save = async () => {
    const paise = Number(price) * 100; setBusy($t("app.screens.Money2.saving", "Saving…"));
    try {
      const r = made ? await call<any>('PATCH', `/store/products/${made.id}`, { price: paise })
        : await call<any>('POST', '/store/products', { title: title.trim(), desc, price: paise, currency: 'INR', kind: 'digital', mediaUrl: file?.url ?? null, rightsDeclared: !!file && rights });
      reload(); if (r.priceNote) setMade({ id: r.id, note: r.priceNote }); else { show('Listed in your shop'); onDone(); }
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); }
  };
  return <Card style={{ marginBottom: 12 }}>
    {made ? null : <Field label={$t("app.screens.Money2.product_name", "Product name")} value={title} onChangeText={setTitle} placeholder={$t("app.screens.Money2.chai_core_preset_pack", "Chai-core preset pack")} />}
    <Field label={$t("app.screens.Money2.price_in", "Price in ₹")} value={price} onChangeText={t => setPrice(t.replace(/[^\d]/g, ''))} keyboardType="numeric" placeholder="149" />
    {made ? <><Text accessibilityLiveRegion="polite" style={[T.body, { marginBottom: 8 }]}>{made.note}</Text>
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small title={$t("app.screens.Money2.save_this_price", "Save this price")} disabled={!!busy} onPress={save} /><Btn small kind="ghost" title={$t("app.screens.Money2.price_is_right", "The price is right")} disabled={!!busy} onPress={onDone} /></View></>
    : <><Field label={$t("app.screens.Money2.what_s_inside", "What's inside")} value={desc} onChangeText={setDesc} multiline />
      <Btn kind="ghost" icon="plus" title={file ? file.name : $t("app.screens.Money2.add_the_file", "Add the file buyers get")} disabled={!!busy} onPress={pick} style={{ marginBottom: 8 }} />
      {file ? <Row title={$t("app.screens.Money2.rights", "I own this file or may sell it")} right={<Toggle label={$t("app.screens.Money2.rights", "I own this file or may sell it")} value={rights} onChange={setRights} />} /> : null}
      <Btn title={busy || $t("app.screens.Money2.list_it", "List it")} icon="shop" disabled={!!busy || !title.trim() || (file ? !rights : Number(price) > 0)} onPress={save} />
      <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Money2.platform_fee_is_shown_to_buyers_before_t", "Platform fee is shown to buyers before they pay.")}</Text></>}
  </Card>;
}

export function Stash({ navigation }: any) {
  const on = useMoney('store', 'product'); const tr = useT(); const [items, setItems] = useState<Product[]>([]); const [err, setErr] = useState<string | null>(null); const [loading, setLoading] = useState(true); const { toast, show } = useToast();
  const [adding, setAdding] = useState(false);
  const load = () => { if (!online()) { setErr('Sign in to see the shop.'); setLoading(false); return; } setErr(null); setLoading(true); call<Product[]>('GET', '/store').then(setItems).catch(e => setErr(e.message)).finally(() => setLoading(false)); };
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off what={tr('name.store', 'Shop')} />;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={tr('name.store', 'Shop')} sub={$t("app.screens.Money2.creator_drops_presets_zines_guides", "Creator drops: presets, zines, guides")} right={<Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => setAdding(!adding)} accessibilityRole="button"><Text style={{ color: linkInk(), fontWeight: '700' }}>{adding ? 'Close' : '+ Sell'}</Text></Pressable>} />
      {adding ? <SellForm show={show} reload={load} onDone={() => setAdding(false)} /> : null}
      <Btn small kind="ghost" title={$t("app.screens.Money2.my_purchases", "My purchases")} icon="download" style={{ alignSelf: 'flex-start', marginBottom: 8 }} onPress={() => navigation.navigate('Purchases')} />
      <AlsoHere routes={['VibeMarket']} navigation={navigation} />
      <PayLabel /><PayMethods />
      {err ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Money2.try_again", "Try again")} onPress={load} /></View> : null}
      {loading && !items.length ? <ListLoading style={{ marginTop: 24 }} /> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12 }}>
        {items.filter(p => p.active).map(p => { const c = creator(p.creatorId); return (
          <Card key={p.id} style={{ width: '47.5%', padding: 0, overflow: 'hidden' }}>
            <Pressable onPress={() => navigation.navigate('ProductView', { id: p.id, product: p })} accessibilityRole="button" accessibilityLabel={`${p.title} by ${c.name}, ${p.price.amount === 0 ? 'free' : p.price.display}. Open details`}>
              <Media uri={mediaUri(p.mediaUrl)} hue={(p.title.length * 37) % 360} h={120} />
              <View style={{ paddingHorizontal: vsp(10), paddingTop: vsp(10) }}><Text style={[T.h3, twoLines(T.h3.fontSize)]} numberOfLines={2}>{p.title}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{sayWith($t('app.screens.Money2.by', "by {x}"), c.name)}</Text></View>
            </Pressable>
            <View style={{ paddingHorizontal: vsp(10), paddingBottom: vsp(10) }}>
              <Text style={{ fontWeight: '700', fontSize: vfs(18), marginVertical: 6, color: C.ink }}>{p.price.amount === 0 ? 'Free' : p.price.display}</Text>
              <Mo motionKey="glow.r72_kiosk_shop_paid_files_stash_item_tuck" trigger={!!p.owned}>{p.owned ? <Btn small kind="ghost" title={$t("app.screens.Money2.open", "Open")} icon="download" onPress={() => openPurchase(p.id, show)} />
                : <Btn small title={p.price.amount === 0 ? 'Get' : payTitle(p.price.display)} onPress={() => checkout('/store/orders', { productId: p.id }, show)} />}</Mo>
            </View>
          </Card>); })}
      </View>
      {!items.length && !err && !loading ? <Text style={T.small}>{$t("app.screens.Money2.nothing_in_the_kiosk_yet", "Nothing in the Kiosk yet.")}</Text> : null}
    </Screen>{toast}</View>
  );
}

// R44 #1: the person's own subscription — cancel at period end, resume, change plan from the next renewal (routes_subs).
// R44 #1: the person's own subscription history (vibeloop2 bcb67e4c): newest first, own only, no staff names.
type SubHist = { id: string; planName: string; status: string; startedAt: number; renewsAt?: number | null; events: { kind: string; detail: string; at: number }[] };
function SubHistory() {
  const [rows, setRows] = useState<SubHist[] | null>(null); const [open, setOpen] = useState<string | null>(null);
  useEffect(() => { if (online()) call<SubHist[]>('GET', '/me/subscriptions/history').then(setRows).catch(() => setRows([])); }, []);
  if (!rows?.length) return null;
  return <Card style={{ marginBottom: 12 }}><Text style={T.tiny}>{$t("app.screens.Money2.your_subscription_history", "YOUR SUBSCRIPTION HISTORY")}</Text>
    {rows.map(r => <View key={r.id}><Row icon="clock" title={`${r.planName} · ${plainState(r.status, $t)}`} sub={`Started ${date(r.startedAt)}${r.renewsAt ? ` · ${r.status === 'active' ? 'renews' : 'ended'} ${date(r.renewsAt)}` : ''}`} onPress={() => setOpen(open === r.id ? null : r.id)} />
      {open === r.id ? r.events.map((e, i) => <Text key={i} style={[T.small, { marginLeft: 12 }]}>{date(e.at)} · {e.kind.replace('_', ' ')}{e.detail ? ` · ${e.detail}` : ''}</Text>) : null}</View>)}
  </Card>;
}

// R67 no duplicates: the plan itself (see, cancel, resume, change) lives on one screen, My plan (MyPlan.tsx, vibeloop5 7d679c7f).

/** What a plan opens and what stays locked, in the server's own words (plan_slots.py). Older servers send neither: nothing is shown. */
function PlanHas({ p }: { p: { included?: string[]; locked?: string[] } }) {
  const [open, setOpen] = useState(false); const has = p.included ?? [], not = p.locked ?? []; if (!has.length) return null;
  const line = (x: string, ok: boolean) => <View key={x} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><Icon name={ok ? 'check' : 'lock'} size={16} color={ok ? '#fff' : 'rgba(255,255,255,.7)'} /><Text style={{ flexShrink: 1, color: ok ? '#fff' : 'rgba(255,255,255,.8)', fontWeight: ok ? '700' : '400' }}>{x}</Text></View>;
  return <View style={{ marginTop: 8 }}>
    <Text style={{ color: '#fff', fontWeight: '700' }}>{not.length ? $t('app.screens.Money2.plan_has', 'In this plan') : $t('app.screens.Money2.plan_all', 'Everything is in this plan')}</Text>
    {has.map(x => line(x, true))}
    {not.length ? <Pressable onPress={() => setOpen(!open)} accessibilityRole="button" accessibilityState={{ expanded: open }} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', textDecorationLine: 'underline' }}>{open ? $t('app.screens.Money2.plan_less', 'Hide what is not in it') : $t('app.screens.Money2.plan_not', 'See what is not in it')}</Text></Pressable> : null}
    {open ? not.map(x => line(x, false)) : null}
  </View>;
}

export function BackstagePass({ navigation, route }: any) {
  const skyOn = useSwitch('skyline');      // R190: no green under Skyline (money is the module's blue); OFF = today's green
  const forBiz = route?.params?.type === 'business';
  const on = useMoney('subscriptions', 'subscription'); const tr = useT(); const [plans, setPlans] = useState<Plan[]>([]); const [loading, setLoading] = useState(true); const [me, setMe] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const apps = appsOf(plans); const [app, setApp] = useState<App | null>(null); const pick = apps.length > 1 ? (app && apps.includes(app) ? app : apps.includes('both') ? 'both' : apps[0]) : null; const shown = pick ? plans.filter(p => appOf(p) === pick) : plans;
  const longs = longsOf(shown), [long, setLong] = useState<Long>('month'), now: Long | null = longs.length ? (longs.includes(long) ? long : longs[0]) : null;      // planLengths (OFF): one card a plan, in the length chosen above
  const names: Record<App, string> = { glow: $t('app.screens.Money2.app_glow', 'Glow'), hush: $t('app.screens.Money2.app_hush', 'Hush'), both: $t('app.screens.Money2.app_both', 'Glow and Hush') };
  const load = () => {
    if (!online()) { setErr('Sign in to see Backstage Pass plans.'); setLoading(false); return; }
    setErr(null); setLoading(true);
    call<Plan[]>('GET', forBiz ? '/money/plans?type=business' : '/money/plans').then(setPlans).catch(e => setErr(e.message)).finally(() => setLoading(false)); call('GET', '/money/me').then(setMe).catch(() => {});
  };
  const loop = useMoneyTop();
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off what={tr('name.subscription', 'Backstage Pass')} />;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={forBiz ? $t("app.screens.BusinessPage.plans", "Business plans") : $t('app.screens.Extras.plans', 'Plans')} sub={forBiz ? $t("app.screens.BusinessPage.plans_sub", "Optional. You can have one plan at a time, for you or your business.") : $t('app.screens.Extras.plans_sub', 'See every plan, what it opens and its price')} />
      <Shine motionKey="both.subscription_badge" loops={2}><Card style={{ marginBottom: 12, borderColor: C.money }}><Row icon="check" tint={C.money} title={$t("app.screens.Money2.my_plan", "My plan")} sub={$t("app.screens.Money2.see_change_or_cancel_it", "See, change or cancel it")} onPress={() => navigation.navigate('Subscription')} /></Card></Shine><SubHistory />
      {plans.length ? <><PayLabel /><PayMethods kind="subscription" /></> : null /* nothing to buy: no word about paying */}
      {err ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Money2.try_again", "Try again")} onPress={load} /></View> : null}
      {loading && !plans.length ? <ListLoading style={{ marginVertical: 24 }} /> : null}
      <PlayPlans kind="plan" changed={load} />
      {pick ? <View accessibilityRole="tablist" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>{apps.map(a => <Chip key={a} label={names[a]} active={a === pick} onPress={() => setApp(a)} />)}</View> : null}
      {now ? <LongPick longs={longs} value={now} onChange={setLong} /> : null}
      {cards(shown, now).map(p => (
        <Mo key={p.of ?? p.id} motionKey="glow.r72_brand_drops_promotions_pass_ticket_tear" trigger={!!me?.subscription}><LinearGradient colors={(loop ? ['#0A0F1E', '#0A0F1E'] : PRISM) as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.plan}>
          <PrintBand who={p.name} />
          <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(22) }}>{p.name}</Text>
          <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(32), marginTop: 4 }}>{p.price.display}<Text style={{ fontSize: vfs(14) }}> {every(p.period)}</Text></Text>
          {p.perMonth && p.period !== 'month' ? <Text style={{ color: 'rgba(255,255,255,.9)', fontSize: vfs(14) }}>{$t('app.screens.Money2.comes_to', '{a} for each month').replace('{a}', p.perMonth)}{p.less ? `, ${$t('app.screens.Money2.less', '{n}% less than by the month').replace('{n}', String(p.less))}` : ''}</Text> : null}
          {(p.price as any).gstIncluded > 0 ? <Text style={{ color: 'rgba(255,255,255,.9)', fontSize: vfs(13) }}>{$t('app.screens.Money2.gst_inside', 'GST inside this price:')} ₹{((p.price as any).gstIncluded / 100).toFixed(2)} ({(p.price as any).gstPercent}%)</Text> : null}
          {p.perks.map(x => <Text key={x} style={{ color: 'rgba(255,255,255,.9)', fontWeight: '700', marginTop: 4 }}>• {x}</Text>)}
          <PlanHas p={p as any} />
          {me?.subscription?.planId === p.id && me.subscription.renewsAt ? <Text style={{ color: '#fff', fontWeight: '700', marginTop: 10 }}>{$t('app.screens.Money2.yours_until', 'This is your plan, until {day}.').replace('{day}', date(me.subscription.renewsAt))}</Text> : <MorePeople key={p.id} planId={p.id} more={(p as any).moreSeats} show={show} buy={b => checkout('/money/subscribe', b, show)}><><PlanBuy planId={p.id} price={p.price.display} onBuy={b => checkout('/money/subscribe', b, show)} /><PartsOffer kind="subscription" amount={p.price.amount} path="/money/subscribe" body={{ planId: p.id }} show={show} /></></MorePeople>}
          {me && !me.subscription ? <PlanTrial planId={p.id} days={p.trialDays ?? 0} onDone={() => navigation.navigate('Subscription')} onError={m => show(m, 'err')} /> : null}
        </LinearGradient></Mo>))}
      {!plans.length && !err && !loading ? <Text style={T.small}>{$t("app.screens.Money2.no_plans_yet", "No plans available yet.")}</Text> : null}
      <Text style={[T.small, { marginTop: 10 }]}>{require('../lib/config').feature('autoRenew') ? $t('app.screens.Money2.prices_auto', 'Prices are in rupees (₹) and shown before you pay. A plan renews by itself only if you choose that under My plan.') : $t("app.screens.Money2.prices_in_rupees", "Prices are in rupees (₹) and shown before you pay. Nothing renews by itself. See, change or cancel your plan under My plan.")}</Text>
    </Screen>{toast}</View>
  );
}

export function Props({ route }: any) {
  const on = useMoney('tips', 'tip'); const tr = useT(); const to = route?.params?.to ?? 'u1'; const c = creator(to); const [amt, setAmt] = useState(5000); const [note, setNote] = useState(''); const { toast, show } = useToast();
  if (!on) return <Off what={tr('name.tip', 'Props')} />;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={`${tr('name.tip', 'Props')} for ${c.name.split(' ')[0]}`} sub={$t("app.screens.Money2.a_small_thank_you_straight_to_the_creato", "A small thank-you, straight to the creator")} />
      <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{[2000, 5000, 10000, 25000].map(a => <Chip key={a} label={`₹${a / 100}`} active={amt === a} onPress={() => setAmt(a)} />)}</View>
      <View style={{ marginTop: S.lg }}><Field label={$t("app.screens.Money2.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={120} /></View>
      <PayLabel /><PayMethods />
      <RefundRule creatorId={to} /><FeeLine kind="tip" amount={amt} creatorId={to} />
      <Btn title={payTitle(`₹${amt / 100}`)} icon="star" onPress={() => checkout('/money/tips', { to, amount: amt, note }, show)} />
    </Screen>{toast}</View>
  );
}

export function CashFlow({ navigation }: any) {
  const on = useMoney(undefined, null), sells = usePayShown('product'), plans = usePayShown('subscription'), tips = usePayShown('tip'); const tr = useT(); const [me, setMe] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const f = useConfig(s => s.cfg.features);
  const read = () => { if (!on || !online()) return; setErr(null); call('GET', '/money/me').then(setMe).catch(e => setErr(e.message)); };
  useEffect(read, [on]);
  if (!on) return <Off what="Cash Flow" />;
  const inc = me?.income ?? {};
  return (
    <Screen>
      <Header title={$t("app.screens.Money2.cash_flow", "Cash Flow")} sub={$t("app.screens.Money2.your_real_income_from_paid_orders_only", "Your real income from paid orders only")} />
      {!me ? <LoadState loading={!err && online()} err={err} offline={!online()} onRetry={read} /> : null}{/* no ₹0 before the sums were read */}
      {me ? <MoneyTop who="cash flow" label={$t('app.money.net_after', 'Yours after fees')} amount={rupees(inc.net ?? 0)} note={`${$t('app.money.fees', 'Fees')} ${rupees(inc.fees ?? 0)}`} parts={[{ name: tr('name.tip', 'Props'), value: inc.tips ?? 0 }, { name: tr('name.store', 'Shop'), value: inc.store ?? 0 }, { name: tr('name.subscription', 'Backstage Pass'), value: inc.subs ?? 0 }]}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {([['Props', inc.tips], ['Shop', inc.store], ['Passes', inc.subs], ['Fees', inc.fees], ['Net', inc.net]]).map(([l, v]) => <Card key={l as string} style={{ width: '48%' }}><Text style={T.small}>{l as string}</Text><Text style={T.h1}>{rupees((v as number) ?? 0)}</Text></Card>)}
      </View></MoneyTop> : null}
      <Eligibility />
      <Card style={{ marginTop: 12 }}>
        {f.store && sells ? <Row icon="shop" title={tr('name.store', 'Shop')} sub={$t("app.screens.Money2.sell_presets_zines_guides", "Sell presets, zines, guides")} onPress={() => navigation.navigate('Stash')} /> : null}
        {f.subscriptions && plans ? <Row icon="star" title={tr('name.subscription', 'Backstage Pass')} sub={$t("app.screens.Money2.plans_your_subscription", "Plans & your subscription")} onPress={() => navigation.navigate('BackstagePass')} /> : null}
        {f.tips && tips ? <Row icon="heart" title={tr('name.tip', 'Props')} sub={$t("app.screens.Money2.tips_you_ve_sent_received", "Tips you've sent & received")} onPress={() => navigation.navigate('Props')} /> : null}
        <Row icon="cash" title={$t("app.screens.Money2.my_payments", "My payments")} sub={$t("app.screens.Money2.status_receipts_and_retry_for_everything", "Status, receipts and retry for everything you paid")} onPress={() => navigation.navigate('Payments')} />
      </Card>
    </Screen>
  );
}

/** "Boosts" — sponsored slot, only when the admin enabled ads for this user's slab/zone. Always labelled. */
// AdSlot moved to components/Sponsored.tsx (SponsoredCard / SponsoredPage): Glow-only, with Why this ad · Hide · Report.
const s = liveSheet(() => StyleSheet.create({ plan: { borderRadius: 28, padding: vsp(20), marginBottom: 12 } }));


/** EM-17-114/115 refund request + status (vibeloop3's #340: /me/refund-requests). Opened with {orderId} to ask. */
const REASONS: [string, string][] = [['not_received', "I didn't get it"], ['duplicate_charge', 'Charged twice'], ['not_as_described', 'Not as described'], ['accidental', 'Bought by mistake'], ['cancelled_service', 'Service cancelled'], ['other', 'Other']];
export function RefundRequests({ route }: any) {
  const orderId: string | undefined = route?.params?.orderId; const { toast, show } = useToast(); const papers = useSwitch('invoicePdf'), files = useFiles(show);
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const [reason, setReason] = useState('not_received'); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<any[]>('GET', '/me/refund-requests').then(setRows).catch(e => setErr(e.status === 404 ? 'Refund requests are not available yet.' : e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  const open = rows?.find(r => r.orderId === orderId && ['requested', 'approved'].includes(r.status));
  const ask = async () => { setBusy(true); try { await call('POST', '/me/refund-requests', { orderId, reason, note: note.trim() }); show('Refund requested'); setNote(''); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Money2.refunds", "Refunds")} sub={orderId ? `For ${route?.params?.title ?? 'your order'}` : 'Your refund requests'} />
      {orderId && rows && !open ? <Card style={{ marginBottom: 12 }}>
        <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.Money2.why_do_you_want_a_refund", "Why do you want a refund?")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{REASONS.map(([k, l]) => <Chip key={k} label={l} active={reason === k} onPress={() => setReason(k)} />)}</View>
        <Field label={$t("app.screens.Money2.anything_else_optional", "Anything else? (optional)")} value={note} onChangeText={setNote} maxLength={300} multiline />
        <Btn title={busy ? $t('app.Money2.sending', 'Sending…') : $t('app.Money2.request_refund', 'Request refund')} disabled={busy} onPress={ask} />
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Money2.requests_are_checked_by_our_finance_team", "Requests are checked by our finance team. Eligible orders are refunded to the original payment method.")}</Text>
      </Card> : null}
      {err ? <View><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Money2.try_again", "Try again")} onPress={load} /></View>
        : !rows ? <ListLoading style={{ marginTop: 24 }} />
        : !rows.length ? <LoadState empty={$t("app.screens.Money2.no_refund_requests", "No refund requests.")} />
        : rows.map(r => <Card key={r.id} style={{ marginBottom: 8 }}>
            <StateRing {...stateOf(r.status)} size={56} />
            <Text style={T.h3}>{r.ticket ?? $t('app.Money2.refund', 'Refund')} · {askedAmount(r, rupees)}</Text>
            {r.status === 'rejected' || r.status === 'failed' ? null : <Steps motionKey="both.refund_status" steps={['Requested', 'Approved', 'Refunded']} reached={({ requested: 0, approved: 1, refunded: 2 } as Record<string, number>)[r.status] ?? 0} style={{ marginVertical: 6 }} />}
            <Text style={T.small}>{askedSay(r, $t)}{r.message && ['requested', 'rejected'].includes(r.status) ? ` ${r.message}` : ''}</Text>
            <Text style={[T.small, { color: C.inkSoft }]}>{date(new Date(r.at), { day: 'numeric', month: 'numeric', year: 'numeric' })}{r.refund?.providerRef ? ` · ref ${r.refund.providerRef}` : ''}</Text>
            {papers && r.status === 'refunded' && r.refund?.id ? <Btn small kind="ghost" icon="download" title={$t('app.Money2.refund_note', 'Refund note (PDF)')} style={{ alignSelf: 'flex-start', marginTop: S.xs }} disabled={files.busy} onPress={() => { void files.get(`/me/refunds/${encodeURIComponent(r.refund.id)}/pdf`, `loopvib-refund-${r.ticket ?? r.id}.pdf`); }} /> : null}
          </Card>)}
      {files.note}
    </Screen>{toast}</View>
  );
}

/** EM-13-115: can I earn? Each rule with what's needed, what I have and how to fix it. Older servers: hidden. */
function Eligibility() {
  const [e, setE] = useState<{ eligible: boolean; rules: { id: string; ok: boolean; need: string; have: string; fix: string }[]; note: string } | null>(null);
  useEffect(() => { if (online()) call<any>('GET', '/me/monetization/eligibility').then(setE).catch(() => setE(null)); }, []);
  if (!e) return null;
  return (
    <Card style={{ marginTop: 12 }}>
      <Text style={T.h3} accessibilityRole="header">{e.eligible ? $t('app.Money2.you_can_earn_on_glow', 'You can earn on Glow') : $t('app.Money2.not_eligible_to_earn_yet', 'Not eligible to earn yet')}</Text>
      {e.rules.map(r => <View key={r.id} style={{ flexDirection: 'row', gap: 8, paddingVertical: vsp(4) }} accessible accessibilityLabel={`${r.ok ? 'Done' : 'Missing'}: ${r.need}. Now: ${r.have}.${r.ok ? '' : ' ' + r.fix}`}>
        <View style={{ height: tall(Math.round(T.body.fontSize * 1.35)), justifyContent: 'center' }}><Icon name={r.ok ? 'check' : 'close'} size={16} color={r.ok ? C.ink : C.danger} /></View>
        <View style={{ flex: 1 }}><Text style={T.body}>{r.need} · <Text style={T.small}>{r.have}</Text></Text>{r.ok ? null : <Text style={T.small}>{r.fix}</Text>}</View>
      </View>)}
      <Text style={[T.small, { marginTop: 6 }]}>{e.note}</Text>
    </Card>
  );
}

/** Skyline ON: the label in sentence case; OFF = as it was. */
export function PayLabel() {
  const sky = useSkyline('glow');
  return <Text style={T.tiny}>{sky ? $t("app.screens.Money2.pay_securely_sky", "Pay securely") : $t("app.screens.Money2.pay_securely", "PAY SECURELY")}</Text>;
}

const WALLET_KEYS = ['payHelpDesk', 'payBankTransfer', 'payReminder', 'selfSpendLimit', 'walletFreeze', 'walletGoals', 'spendCategories', 'moneyStatement', 'savedPayees', 'upiAppMemory', 'familySpends', 'counterQr', 'cashbackList', 'sellerStatement', 'gstinCheck', 'supplySplit'];
function useWalletOn() { return WALLET_KEYS.map(k => useSwitch(k)).some(Boolean); }      // vl5 next phase: the link shows once any tool is on

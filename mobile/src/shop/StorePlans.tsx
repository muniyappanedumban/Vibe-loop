// The plan of a store or a driver, its level, and the wallet for LoopVib's own fees (server: shop_pay.py, shop_banner_money.py). Prices come from the admin; nothing is paid before the whole sum was shown.
import { MoneyTop, PrintBand } from '../components/MoneyTop';
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadState, Row, Screen, Header, Section, Tag, useToast } from '../components/UI';
import { PaySheet, type PayOrder } from '../components/PaySheet';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr, date } from '../lib/locale';
import { usePayShown } from '../lib/payShown';
import { VerifyCard } from '../components/VerifyCard';
import { C, S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { Frame, Wait, failed, useLoad, wrap } from './storeKit';
import { newKey, toPaise } from './storeRules';
import type { PlanCost, PlanLimit, PlanOffer } from './storeTypes';

const K = 'app.shop.store.';
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'long', year: 'numeric' });
const FEE = (k: string) => ({ first: $t(K + 'pf_first', 'First amount, once'), checking: $t(K + 'pf_checking', 'Checking the papers'), opening: $t(K + 'pf_opening', 'Opening'), late_renewal: $t(K + 'pf_late', 'Renewed late'), plan: $t(K + 'pf_plan', 'The plan') } as Record<string, string>)[k] ?? k;
const STATE = (s: string) => ({ trial: $t(K + 'ps_trial', 'Trying it out'), live: $t(K + 'ps_live', 'Running'), grace: $t(K + 'ps_grace', 'Ended, renew it now'), ended: $t(K + 'ps_ended', 'Ended'), waiting: $t(K + 'ps_waiting', 'Waits for the payment'), stopped: $t(K + 'ps_stopped', 'Stopped') } as Record<string, string>)[s] ?? s;

/** Notices open this page with the side only, so a person with many stores says which one. */
export function ShopPlans({ route }: any) {
  const p = route?.params ?? {}, side: 'store' | 'driver' = p.side === 'driver' ? 'driver' : 'store', on = useSwitch('shop'); const [pick, setPick] = useState<string | null>(null);
  const l = useLoad(side === 'store' ? () => keep.mine().then(r => r.items.filter(s => s.role === 'owner')) : null, [side, on]); const id = String(p.id ?? p.storeId ?? pick ?? (l.v?.length === 1 ? l.v[0].id : '')); const title = $t(K + 'plan', 'Plan and level');
  if (side === 'driver') return <Screen><Header title={title} /><Plans side="driver" storeId="" /></Screen>;
  const store = l.v?.find(s => s.id === id) ?? null;
  if (store) return <Frame id={id} page="ShopPlans" store={store} title={title} sub={store.name} right={l.v!.length > 1 && !p.id && !p.storeId ? <Chip label={$t(K + 'p_other', 'Other store')} onPress={() => setPick(null)} /> : undefined}><Plans key={id} side="store" storeId={id} service={String((store as any).kind ?? '').startsWith('home_')} /></Frame>;
  return <Screen><Header title={title} /><LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} empty={l.v && (!l.v.length || id) ? $t(K + 'p_owner', 'Only the owner of a store sees its plan.') : null} />
    {l.v && !id ? <Card><Text style={T.h3}>{$t(K + 'p_which', 'Which store?')}</Text>{l.v.map(s => <Row key={s.id} icon="shop" title={s.name} onPress={() => setPick(s.id)} />)}</Card> : null}</Screen>;
}

const Cost = ({ c }: { c: PlanCost }) => <View style={{ marginTop: S.sm }}>{c.lines.filter(x => x.gross > 0).map(x => <Pair key={x.kind} name={FEE(x.kind)} n={x.gross} />)}
  <Pair strong name={$t(K + 'p_total', 'You pay')} n={c.total} />{c.tax ? <Text style={T.small}>{$t(K + 'p_gst', 'GST of {n} is inside.').replace('{n}', inr(c.tax))}</Text> : null}{c.backIfNo ? <Text style={T.small}>{$t(K + 'p_back', 'If we say no, {n} comes back to you.').replace('{n}', inr(c.backIfNo))}</Text> : null}</View>;
const Pair = ({ name, n, strong }: { name: string; n: number; strong?: boolean }) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, paddingVertical: vsp(3) }}><Text style={[strong ? T.h3 : T.small, { flex: 1 }]}>{name}</Text><Text style={[strong ? T.h3 : T.small, { color: C.ink, fontVariant: ['tabular-nums'] }]}>{inr(n)}</Text></View>;

/** The limits of a plan in plain words; with what is used when it is the plan that runs. */
const LIMIT = (x: PlanLimit): string => { const run = x.used != null;
  const s = x.what === 'orders' ? (run ? $t(K + 'p_lo', 'Orders: {u} of {m}') : $t(K + 'p_lom', '{m} orders each 30 days'))
    : x.what === 'bookings' ? (run ? $t(K + 'p_lb', 'Bookings: {u} of {m}') : $t(K + 'p_lbm', '{m} bookings each 30 days'))
    : run ? $t(K + 'p_ls', 'People in the store: {u} of {m}') : $t(K + 'p_lsm', '{m} people in the store');
  return s.replace('{u}', String(x.used ?? 0)).replace('{m}', String(x.most)) + (run && x.newAt ? `, ${$t(K + 'p_lnew', 'from the start on {d}').replace('{d}', day(x.newAt))}` : ''); };
/** Started without paying: free days, or a whole sum of nothing. */
const free = (o: PlanOffer): boolean => !!o.trialDays || (!o.cost.notSet.includes('plan') && o.cost.total === 0);
function Plans({ side, storeId, service }: { side: 'store' | 'driver'; storeId: string; service?: boolean }) {
  const l = useLoad(() => keep.plans(side, storeId), [side, storeId]); const lv = useLoad(side === 'store' ? () => keep.level(storeId) : null, [side, storeId]); const wallet = useSwitch('shopWallet'), sold = usePayShown('shop_fee');      // not switched on: no price and no pay button; what runs stays visible
  const { toast, show } = useToast();
  const [open, setOpen] = useState<string | null>(null), [busy, setBusy] = useState(false), [pay, setPay] = useState<(PayOrder & { title: string }) | null>(null); const keys = useRef<Record<string, string>>({}); const v = l.v, now = v?.now ?? null; const mine = v?.items.find(x => x.id === now?.planId);
  const again = () => { l.load(); lv.load(); };
  const take = async (o: PlanOffer, how: 'online' | 'wallet') => {
    if (busy) return; if (how === 'wallet' && !(await confirm({ title: $t(K + 'p_wq', 'Pay {n} from the wallet?').replace('{n}', inr(o.cost.total)), message: o.name, ok: $t(K + 'p_pay', 'Pay') }))) return;
    setBusy(true); const key = (keys.current[o.id] ??= newKey());      // the same key until it is paid: a second press never makes a second payment
    try {
      const r = await keep.takePlan(o.id, { key, storeId: storeId || null, pay: how, total: o.trialDays ? null : o.cost.total });
      if (r.payUrl) setPay({ payUrl: r.payUrl, orderId: r.orderId, testMode: r.testMode, amount: o.cost.total, title: o.name }); else { delete keys.current[o.id]; setOpen(null); show($t(K + 'p_ok', '{name} runs until {d}.').replace('{name}', o.name).replace('{d}', day(r.use.until))); again(); }
    } catch (e) { show(failed(e), 'err'); l.load(); } finally { setBusy(false); }
  };
  const closed = () => { const was = now?.id, until = now?.until; setPay(null); keep.plans(side, storeId).then(x => { l.set(x); if (x.now && (x.now.id !== was || x.now.until !== until)) { keys.current = {}; setOpen(null); } }).catch(() => {}); lv.load(); };
  return <><Wait v={v} err={l.err} load={l.load} />{v ? <>
    {sold ? (() => { const open1 = v.items.map(o => o.cost.lines.filter(x => ['first', 'checking', 'opening'].includes(x.kind) && !x.notSet).reduce((t, x) => t + x.gross, 0)).find(n => n > 0) ?? 0;
      return open1 && !now ? <View style={{ marginBottom: S.md }}><VerifyCard kind={service ? 'service' : side} amount={open1} /></View> : null; })() : null}
    {v.mayOpen ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'p_first', 'One thing first')}</Text><Text style={[T.body, { marginTop: 4 }]}>{v.mayOpen}</Text></Card> : null}
    <Card>{now ? <PrintBand who={now.name} /> : null}<View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: S.sm }}><Text style={[T.h2, { flex: 1 }]}>{now ? now.name : $t(K + 'plan_none', 'No plan yet')}</Text>{now ? <Tag label={STATE(now.state)} color={now.state === 'grace' ? C.warn : undefined} /> : null}</View>
      {now ? <Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'p_until', 'Until {d}').replace('{d}', day(now.until))}</Text> : null}
      {lv.v?.level ? <Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'p_level', 'Level: {x}').replace('{x}', lv.v.level)}</Text> : null}
      {lv.v?.bannerDays ? <Text style={T.small}>{$t(K + 'p_bdays', 'Banner days left: {n} of {m}').replace('{n}', String(lv.v.bannerDaysLeft)).replace('{m}', String(lv.v.bannerDays))}{lv.v.newDaysAt ? `, ${$t(K + 'p_bnew', 'new ones on {d}').replace('{d}', day(lv.v.newDaysAt))}` : ''}</Text> : null}
      {(lv.v?.limits ?? []).map(x => <Text key={x.what} style={[T.small, { marginTop: 2 }, (x.used ?? 0) >= x.most && { color: C.warn }]}>{LIMIT(x)}</Text>)}
      {(mine?.what.lines ?? []).map(x => <Text key={x} style={[T.small, { marginTop: 2 }]}>{`•  ${x}`}</Text>)}
      {mine && sold && now?.state !== 'trial' ? <View style={{ alignItems: 'flex-start', marginTop: S.md }}><Btn small title={$t(K + 'p_renew', 'Renew')} onPress={() => setOpen(mine.id)} /></View> : null}</Card>
    <Section title={now ? $t(K + 'p_all', 'All plans') : $t(K + 'p_choose', 'Choose a plan')}>{v.items.some(o => sold || free(o)) ? v.items.filter(o => sold || free(o)).map(o => { const priced = !o.cost.notSet.includes('plan'), shown = open === o.id; return <Card key={o.id} style={{ marginBottom: S.sm }}>
      <Row title={o.name} sub={[$t(K + 'p_days', '{n} days').replace('{n}', String(o.days)), o.what.level].filter(Boolean).join(', ')} onPress={() => setOpen(shown ? null : o.id)} right={sold && <Text style={[T.h3, { fontVariant: ['tabular-nums'] }]}>{priced && o.price != null ? inr(o.price) : $t(K + 'p_noprice', 'No price yet')}</Text>} />
      {shown ? <View style={{ marginTop: S.sm }}>{(o.what.lines ?? []).map(x => <Text key={x} style={[T.body, { marginTop: 2 }]}>{`•  ${x}`}</Text>)}{(o.limits ?? []).map(x => <Text key={x.what} style={[T.body, { marginTop: 2 }]}>{`•  ${LIMIT(x)}`}</Text>)}
        {o.trialDays ? <><Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'p_trial', 'Try it for {n} days. You pay nothing now.').replace('{n}', String(o.trialDays))}</Text><View style={{ marginTop: S.md }}><Btn title={$t(K + 'p_try', 'Start')} disabled={busy} onPress={() => take(o, 'online')} /></View></>
          : priced ? <><Cost c={o.cost} /><View style={[wrap, { marginTop: S.md }]}>{o.cost.total ? <><Btn title={$t(K + 'p_paynow', 'Pay {n}').replace('{n}', inr(o.cost.total))} disabled={busy} onPress={() => take(o, 'online')} />{wallet && v.wallet >= o.cost.total ? <Btn kind="ghost" title={$t(K + 'p_wallet', 'Pay from the wallet')} disabled={busy} onPress={() => take(o, 'wallet')} /> : null}</> : <Btn title={$t(K + 'p_try', 'Start')} disabled={busy} onPress={() => take(o, 'online')} />}</View></>
            : <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'p_wait', 'This plan can be chosen when its price is set.')}</Text>}</View> : null}</Card>; }) : <Text style={T.body}>{$t(K + 'p_empty', 'There are no plans to choose from right now.')}</Text>}</Section>
    <Purse side={side} show={show} onPay={(o, title) => setPay({ ...o, title })} tick={pay ? 1 : 0} /></> : null}
    <PaySheet order={pay} title={pay?.title ?? ''} onClose={closed} />{toast}</>;
}

/** The wallet pays LoopVib's own plans and fees, nothing else. With money in it, it is shown even when the part is off. */
function Purse({ side, show, onPay, tick }: { side: 'store' | 'driver'; show: (m: string, k?: any) => void; onPay: (o: PayOrder, title: string) => void; tick: number }) {
  const sold = usePayShown('shop_wallet'), l = useLoad(() => keep.wallet(side), [side]), [n, setN] = useState(''), [busy, setBusy] = useState(false), [all, setAll] = useState(false); const key = useRef(newKey()); const was = useRef(tick); const v = l.v; const title = $t(K + 'wallet', 'Wallet for plans and fees');
  useEffect(() => { if (was.current && !tick) { key.current = newKey(); setN(''); l.load(); } was.current = tick; }, [tick]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!v || (!sold && !v.left && !v.lines.length)) return null;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const add = () => run(async () => { const a = toPaise(n); if (!a || a < 100) throw new Error($t(K + 'amount', 'Write an amount, like 250')); onPay({ ...(await keep.addToWallet({ side, amount: a, key: key.current })), amount: a }, title); });
  const leave = () => run(async () => { if (!(await confirm({ title: $t(K + 'w_leave_t', 'Close the wallet?'), message: $t(K + 'w_leave_m', 'What is left, {n}, goes back to you. A closed wallet can not be opened again.').replace('{n}', inr(v.left)), ok: $t(K + 'w_leave', 'Close it'), destructive: true }))) return; await keep.leaveWallet(side); l.load(); });
  return <Section title={title}><Card><MoneyTop who={title} label={title} amount={inr(v.left)}><Text style={[T.h2, { fontVariant: ['tabular-nums'] }]}>{inr(v.left)}</Text></MoneyTop><Text style={T.small}>{v.closed ? $t(K + 'w_closed', 'This wallet is closed.') : $t(K + 'w_what', "For LoopVib's plans and fees only. Buyers' money never comes here.")}</Text>
    {v.needed && sold ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'w_need', 'Keep at least {n} in it.').replace('{n}', inr(v.smallest ?? 0))}</Text> : null}
    {v.canAdd && !v.closed && (sold || v.lines.length) ? <>{sold ? <Field label={$t(K + 'w_add', 'Add money')} value={n} onChangeText={setN} keyboardType="decimal-pad" placeholder="₹" maxLength={10} /> : null}<View style={[wrap, { marginTop: S.md }]}>{sold ? <Btn small title={$t(K + 'w_addnow', 'Add')} disabled={busy || !n.trim()} onPress={add} /> : null}{v.lines.length ? <Btn small kind="ghost" title={$t(K + 'w_close', 'Close the wallet')} disabled={busy} onPress={leave} /> : null}</View></> : null}
    {(all ? v.lines : v.lines.slice(0, 5)).map(x => <Row key={x.id} title={x.what} sub={[x.why, day(x.at)].filter(Boolean).join(', ')} right={<Text style={[T.body, { fontVariant: ['tabular-nums'] }]}>{x.amount < 0 ? '− ' : ''}{inr(Math.abs(x.amount))}</Text>} />)}
    {!all && v.lines.length > 5 ? <Chip label={$t(K + 'more', 'Show more')} onPress={() => setAll(true)} /> : null}</Card></Section>;
}

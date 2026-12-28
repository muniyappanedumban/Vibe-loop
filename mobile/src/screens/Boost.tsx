import { OffNote } from '../components/OffNote';
// Spark Boost (#97): pay to show your own public Drop or Blink to more people, always disclosed as "Boosted".
// Paid from your LoopVib Business ad wallet; adults only; capped by the admin settings. My Boosts shows paid reach and
// organic reach separately so nobody confuses the two.
import { statusText } from '../ads/adExtras';
import { t as $t, useSwitch } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, Chip, Field, StatStrip, Tag, LoadError, useToast } from '../components/UI';
import { SkeletonCard, FadeInUp } from '../lib/motion';
import { call, online } from '../lib/api';
import { useNewest } from '../lib/newest';
import { boostCount, boostViews } from '../lib/boostRules';
import { SandboxBadge } from './Business';
import { Mo } from '../lib/motionKit';
import { date, rupees } from '../lib/locale';
import { count } from '../lib/plural';

const inr = (p?: number) => rupees(p ?? 0);
const day = (t?: number) => (t ? date(new Date(t), { day: 'numeric', month: 'short' }) : '—');

/** The disclosure shown on every boosted Drop / Blink. */
export const BoostedTag = ({ label }: { label?: string }) => <Tag label={(label || 'Boosted').toUpperCase()} color={C.white} bg={C.night} />;

const MULTS = [1.1, 1.25, 1.5, 2, 2.5, 3];

export function BoostCreate({ navigation, route }: any) {
  const targetKind: 'post' | 'blink' = route?.params?.targetKind ?? 'post'; const targetId: string = route?.params?.targetId; const preview: string = route?.params?.title ?? '';
  // Several posts at once (boostMany, OFF): the sheet gets targetIds, the budget is split evenly and one receipt comes back.
  const manyOn = useSwitch('boostMany'); const ids: string[] = Array.from(new Set<string>(route?.params?.targetIds ?? [])); const many = manyOn && ids.length >= 2;
  const { toast, show } = useToast(); const [budget, setBudget] = useState('200'); const [days, setDays] = useState(3); const [mult, setMult] = useState(1.25);
  const [q, setQ] = useState<any>(null); const [err, setErr] = useState<{ status?: number; msg: string } | null>(null); const [busy, setBusy] = useState(false);
  const paise = Math.round(Number(budget || 0) * 100); const ask = useNewest();      // the price of the amount typed last, never of the one before it
  useEffect(() => {
    if (!online()) { setErr({ msg: 'Sign in to boost your posts.' }); return; }
    if (paise < 100) { ask(Promise.resolve(null), setQ); return; }
    const t = setTimeout(() => ask(call<any>('GET', `/boosts/quote?budget=${paise}`), r => { setQ(r); setErr(null); if (r?.maxMultiplier) setMult(m => m <= r.maxMultiplier ? m : Math.max(MULTS[0], ...MULTS.filter(x => x <= r.maxMultiplier))); }, e => setErr({ status: e.status, msg: e.message })), 250);
    return () => clearTimeout(t);
  }, [paise]);
  const buy = async () => {
    setBusy(true); setErr(null);
    try {
      if (many) { await call<any>('POST', '/boosts/many', { targetKind, targetIds: ids, budget: paise, days, multiplier: mult }); show($t("app.screens.Boost.boosted_together", "Boosted — every post is marked “Boosted”")); setTimeout(() => navigation.replace('Boosts'), 700); return; }
      const b = await call<any>('POST', '/boosts', { targetKind, targetId, budget: paise, days, multiplier: mult }); show('Boosted — it’s marked “Boosted” everywhere'); setTimeout(() => navigation.replace('BoostDetail', { id: b.id }), 700); }
    catch (e: any) { setErr({ status: e.status, msg: e.message }); } finally { setBusy(false); }
  };
  const mults = MULTS.filter(m => !q || m <= q.maxMultiplier);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={many ? $t("app.screens.Boost.boost_these", "Boost these") : $t("app.screens.Boost.boost_this", "Boost this")} sub={many ? count(ids.length, $t("app.screens.Boost.post_one", "post"), $t("app.screens.Boost.post_other", "posts")) : targetKind === 'blink' ? 'Your story' : 'Your post'} />
      {many ? <Card><Text style={T.small}>{$t("app.screens.Boost.split_evenly", "The budget is split evenly, one receipt. Each post needs the minimum.")} {q ? `${inr(Math.floor(paise / ids.length))} each.` : ''}</Text></Card> : null}
      <View style={{ alignSelf: 'flex-start', marginTop: -6, marginBottom: S.md }}><SandboxBadge /></View>
      {preview ? <Card><Text style={T.small}>“{preview.slice(0, 140)}”</Text></Card> : null}
      {q && !q.enabled ? <OffNote text={$t("app.screens.Boost.spark_boost_is_switched_off_right_now", "Spark Boost is switched off right now.")} />
        : q && !q.canBuy ? <Card style={{ marginTop: S.md }}><Text style={T.small}>{$t("app.screens.Boost.boosts_are_for_adults_18", "Boosts are for adults (18+).")}</Text></Card> : (<>
        <Field label={`Budget (₹${q ? `, minimum ${rupees(q.minBudget)}` : ''})`} value={budget} onChangeText={v => setBudget(v.replace(/[^0-9]/g, ''))} keyboardType="number-pad" />
        <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Boost.days", "DAYS")}</Text>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.md }}>{[1, 3, 7, 14, 30].filter(d => !q || d <= q.maxDays).map(d => <Chip key={d} label={`${count(d, $t("app.screens.Boost.day_one", "day"), $t("app.screens.Boost.day_other", "days"))}`} active={days === d} onPress={() => setDays(d)} />)}</View>
        <Text style={[T.tiny, { marginBottom: 8 }]}>{$t("app.screens.Boost.how_much_extra_reach", "HOW MUCH EXTRA REACH")}</Text>
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.md }}>{mults.map(m => <Chip key={m} label={`${m}×`} active={mult === m} onPress={() => setMult(m)} />)}</View>
        {q ? <StatStrip items={[{ label: 'Estimated extra views', value: String(q.estimatedImpressions) }, { label: 'Per 1,000', value: inr(q.pricePerImpression * 1000), money: true }, { label: 'Total', value: inr(paise), money: true }]} /> : <SkeletonCard media={false} />}
        <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.Boost.paid_from_your_ads_manager_wallet_booste", "Paid from your Ads Manager wallet. Boosted posts always carry a “Boosted” label, and people can turn boosts off in their Streamdial.")}</Text>
        {err ? <Card style={{ marginTop: S.md, borderColor: C.danger }}>
          <Text style={[T.small, { color: C.danger }]}>{err.msg}</Text>
          {err.status === 402 ? <Btn small kind="ghost" title={$t("app.screens.Boost.add_funds_in_ads_manager", "Add funds in Ads Manager")} icon="cash" style={{ marginTop: 8 }} onPress={() => navigation.navigate('Business')} /> : null}
          {err.status === 404 || /business account/i.test(err.msg) ? <Btn small kind="ghost" title={$t("app.screens.Boost.open_ads_manager", "Open Ads Manager")} icon="shop" style={{ marginTop: 8 }} onPress={() => navigation.navigate('Business')} /> : null}
          {err.status === 409 ? <Btn small kind="ghost" title={$t("app.screens.Boost.see_my_boosts", "See my boosts")} icon="chart" style={{ marginTop: 8 }} onPress={() => navigation.navigate('Boosts')} /> : null}
        </Card> : null}
        <Btn title={busy ? 'Boosting…' : `Boost for ${inr(paise)}`} icon="bolt" disabled={busy || !q || (many ? Math.floor(paise / ids.length) : paise) < (q?.minBudget ?? 0)} style={{ marginTop: S.lg }} onPress={buy} />
      </>)}
    </Screen>{toast}</View>
  );
}

export function Boosts({ navigation }: any) {
  const [d, setD] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) { setErr('Sign in to see your boosts.'); return; } setErr(null); call<any>('GET', '/boosts').then(r => setD(r.boosts)).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(load, []);
  return (
    <Screen>
      <Header title={$t("app.screens.Boost.my_boosts", "My Boosts")} sub={$t("app.screens.Boost.paid_and_organic_reach_side_by_side", "Paid and organic reach, side by side")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !d ? <SkeletonCard media={false} /> : !d.length ? <Card><Text style={T.small}>{$t("app.screens.Boost.no_boosts_yet_open_on_one_of_your_public", "No boosts yet. Open ••• on one of your public Drops → Boost this.")}</Text></Card> :
        d.map((b, i) => (
          <FadeInUp key={b.id} index={i}><Card style={{ marginBottom: 10 }} onPress={() => navigation.navigate('BoostDetail', { id: b.id })}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Mo motionKey="glow.r72_glow_extras_boost_rocket_trail" trigger={b.status}><BoostedTag /></Mo><Text style={[T.h3, { flex: 1 }]}>{b.targetKind === 'blink' ? 'Story' : 'Post'} · {b.kind === 'awarded' ? 'awarded' : inr(b.budget)}</Text><Tag label={statusText(b.status).toUpperCase()} color={b.status === 'active' ? C.money : C.inkSoft} bg={b.status === 'active' ? C.moneySoft : C.track} /></View>
            <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Boost.paid_reach", "Paid reach")} {boostCount(b.paid?.reach)} · organic reach {boostCount(b.organic?.reach)} · {day(b.startsAt)} – {day(b.endsAt)}</Text>
          </Card></FadeInUp>))}
    </Screen>
  );
}

export function BoostDetail({ route }: any) {
  const id = route?.params?.id; const [b, setB] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { if (!online()) { setErr('Sign in to see this boost.'); return; } setErr(null); call<any>('GET', `/boosts/${id}`).then(setB).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(load, [id]);
  const stop = () => call<any>('POST', `/boosts/${id}/stop`).then(r => { setB(r); show('Boost stopped'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Boost.boost", "Boost")} sub={b ? `${b.targetKind === 'blink' ? 'Story' : 'Post'} · ${day(b.startsAt)} – ${day(b.endsAt)}` : ''} />
      {err ? <LoadError msg={err} onRetry={load} /> : !b ? <SkeletonCard media={false} /> : (<>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: S.md }}><BoostedTag /><Tag label={statusText(b.status).toUpperCase()} color={b.status === 'active' ? C.money : C.inkSoft} bg={b.status === 'active' ? C.moneySoft : C.track} /></View>
        <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.screens.Boost.paid_because_of_the_boost", "PAID (BECAUSE OF THE BOOST)")}</Text>
        <StatStrip items={[{ label: 'Boosted views', value: boostViews(b.paid?.impressions) }, { label: 'People reached', value: boostCount(b.paid?.reach) }, { label: b.kind === 'awarded' ? 'Awarded' : 'Spent', value: b.kind === 'awarded' ? `${b.maxImpressions ?? 0} views` : `${inr(b.spent)} of ${inr(b.budget)}`, money: b.kind !== 'awarded' }]} />
        <Text style={[T.tiny, { marginTop: S.md, marginBottom: 6 }]}>{$t("app.screens.Boost.organic_would_have_seen_it_anyway", "ORGANIC (WOULD HAVE SEEN IT ANYWAY)")}</Text>
        <StatStrip items={[{ label: 'People reached', value: boostCount(b.organic?.reach) }, { label: 'Extra reach', value: `${b.multiplier}×` }]} />
        {b.reason ? <Card style={{ marginTop: S.md }}><Row icon="gift" title={$t("app.screens.Boost.awarded_by_vibeloop", "Awarded by LoopVib")} sub={b.reason} /></Card> : null}
        {b.status === 'active' && b.kind === 'paid' ? <Btn kind="ghost" title={$t("app.screens.Boost.stop_boost", "Stop boost")} icon="close" style={{ marginTop: S.lg }} onPress={stop} /> : null}
        <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Boost.unspent_budget_stays_in_your_ad_wallet", "Unspent budget stays in your ad wallet.")}</Text>
      </>)}
    </Screen>{toast}</View>
  );
}

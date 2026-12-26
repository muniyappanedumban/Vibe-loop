// Memberships: what I joined, and (for a creator) my tiers and members. Seeing and cancelling what one has is never behind the money switch; everything that costs is.
import { PrintBand } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { payTitle } from '../lib/payShown';
import { EmptyArt } from '../components/EmptyArt';
import { t as $t, useConfig } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { joinToSee, membersPostsOn, type TierRow } from '../lib/membersPostsRules';
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadError, Screen, Section, Segmented, Tag, useToast, Remark } from '../components/UI';
import { call, useSession } from '../lib/api';
import { sharedGet } from '../lib/sharedGet';
/** A creator's tiers: the Join card and the tier list on one profile share ONE call. */
const tiersOf = <T,>(creatorId: string) => sharedGet<T>(`tiers:${useSession.getState().activeId ?? ''}:${creatorId}`, () => call<T>('GET', `/creators/${creatorId}/tiers`), 3000);
import { Fx, useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { checkout, useMoney } from './Money2';
import { RefundRule } from '../components/RefundRule';
import { JoinOrGive, TakeGifts, TierTerms } from '../components/MemberExtras';
import { canCancel, day, mayMake, offWords, priceWords, ready, rupees, says, type Draft, type Member, type Mine, type Tier } from '../lib/members';
import { num } from '../lib/locale';
import { count, plural } from '../lib/plural';

const EMPTY: Draft = { name: '', price: '', perks: '' };
export function Memberships({ route }: any) {
  const [tab, setTab] = useState<'mine' | 'tiers' | 'members'>(route?.params?.tab ?? 'mine'); const { toast, show } = useToast(); const on = useMoney(undefined, 'membership'); const moEnter = useMotion('both.r132_screen_membership_prices_enter');   // R132 (OFF until the admin)
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.Memberships.memberships", "Memberships")} /><Segmented value={tab} onChange={setTab as any} options={[{ key: 'mine', label: 'Joined' }, { key: 'tiers', label: 'My tiers' }, { key: 'members', label: 'My members' }] as any} />
    {tab === 'mine' ? <><Joined show={show} on={on} /><TakeGifts show={show} /></> : tab === 'tiers' ? <Fx on={moEnter} kind="rise"><Tiers show={show} on={on} /></Fx> : <Members />}</Screen>{toast}</View>;
}
function useList<X>(path: string) {
  const alive = useRef(true); const [xs, setXs] = useState<X[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = async () => { setErr(null); try { const r = await call<X[]>('GET', path); if (alive.current) setXs(Array.isArray(r) ? r : []); } catch (e: any) { if (alive.current) setErr(e.message); } };
  usePulled(load);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [path]); return { xs, err, load, alive };
}
const Wait = () => <ListLoading style={{ marginTop: 24 }} />;
function Joined({ show, on }: { show: any; on: boolean }) {
  const { xs, err, load, alive } = useList<Mine>('/me/memberships'); const [ask, setAsk] = useState<string | null>(null); const [busy, setBusy] = useState(false); const now = Date.now();
  const cancel = async (m: Mine) => { if (busy) return; setBusy(true); try { await call('POST', `/me/memberships/${m.id}/cancel`); show(`Cancelled. You keep it until ${day(m.renewsAt)}.`); } catch (e: any) { show(e.message, 'err'); } finally { if (alive.current) { setBusy(false); setAsk(null); load(); } } };
  if (err) return <LoadError msg={err} onRetry={load} />; if (!xs) return <Wait />; if (!xs.length) return <><EmptyArt k="both.r132_screen_exclusive_content_empty_art" icon="heart" /><Text style={T.small}>{$t("app.screens.Memberships.you_haven_t_joined_anybody_s_membership", "You haven’t joined anybody’s membership.")}</Text></>;
  return <>{xs.map(m => <Card key={m.id} style={{ marginBottom: 8 }}><PrintBand who={m.tier?.name ?? m.id} /><Ev motionKey="glow.r132_creators_membership_join" kind="pop" when={m.status === 'active'}><Text style={T.h3}>{m.tier?.name ?? 'A tier that is gone'}</Text></Ev>{m.tier ? <Text style={T.small}>{rupees(m.tier.price)} {$t("app.screens.Memberships.for_30_days", "for 30 days")}</Text> : null}<Text style={[T.body, { marginTop: 4 }]}>{says(m, now)}</Text>
    {canCancel(m, now) ? (ask === m.id ? <><Text style={[T.body, { marginVertical: 8 }]}>{sayWith($t('app.screens.Memberships.you_keep_it_until', "You keep it until {x}"), day(m.renewsAt))}, then it ends. Money already paid isn’t returned by this.</Text><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small kind="danger" title={busy ? 'Cancelling…' : 'Yes, cancel'} disabled={busy} onPress={() => cancel(m)} /><Btn small kind="ghost" title={$t("app.screens.Memberships.keep_it", "Keep it")} disabled={busy} onPress={() => setAsk(null)} /></View></>
      : <Btn small kind="ghost" title={$t("app.screens.Memberships.cancel", "Cancel")} disabled={busy} style={{ marginTop: 8 }} onPress={() => setAsk(m.id)} />) : null}
    {on && m.tier?.active && m.status !== 'active' && m.renewsAt <= now ? <><RefundRule creatorId={m.creatorId} /><Btn small title={payTitle(rupees(m.tier.price))} style={{ marginTop: 8 }} disabled={busy} onPress={() => checkout('/earn/memberships/join', { tierId: m.tier!.id }, show)} /></> : null}</Card>)}</>;
}
function Tiers({ show, on }: { show: any; on: boolean }) {
  const { xs, err, load, alive } = useList<Tier>('/me/earn/tiers'); const [st, setSt] = useState<any>(null); const [edit, setEdit] = useState<Tier | 'new' | null>(null); const [noPrice, setNoPrice] = useState(0); const [d, setD] = useState<Draft>(EMPTY); const [off, setOff] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { call<any>('GET', '/me/earn/status').then(x => alive.current && setSt(x)).catch(() => {}); }, []);
  const begin = (t: Tier | 'new') => { setEdit(t); setOff(null); setD(t === 'new' ? EMPTY : { name: t.name, price: String(t.price / 100), perks: t.perks.join('\n') }); };
  const send = async (path: string, method: 'POST' | 'PUT', body: any, done: string) => { if (busy) return; setBusy(true); try { await call(method, path, body); show(done); if (alive.current) { setEdit(null); setOff(null); } load(); } catch (e: any) { show(e.message, 'err'); } finally { if (alive.current) setBusy(false); } };
  const save = () => { const r = ready(d); if (!r.ok) { if (/30 days/.test(r.say)) setNoPrice(n => n + 1); return show(r.say, 'err'); } edit === 'new' ? send('/me/earn/tiers', 'POST', { ...r.body, active: true }, 'Your tier is open') : send(`/me/earn/tiers/${(edit as Tier).id}`, 'PUT', { ...r.body, active: (edit as Tier).active }, 'Saved'); };
  if (err) return <LoadError msg={err} onRetry={load} />; if (!xs) return <Wait />; const no = mayMake(st, on), r = ready(d), change = edit && edit !== 'new' && r.ok ? priceWords(edit.price, r.body.price) : null;
  return <>{no ? <Text style={[T.body, { marginVertical: 8 }]}>{no}</Text> : edit === null ? <Btn title={$t("app.screens.Memberships.new_tier", "New tier")} style={{ marginVertical: 8 }} onPress={() => begin('new')} /> : null}
    {edit !== null && !no ? <Card style={{ marginVertical: 8 }}><Field label={$t("app.screens.Memberships.name", "Name")} value={d.name} onChangeText={name => setD({ ...d, name })} maxLength={40} /><Ev motionKey="glow.r132_creators_price_limit_hint" kind="wobble" when={noPrice > 0} trigger={noPrice}><Field label={$t("app.screens.Memberships.price_in_rupees_for_30_days", "Price in rupees for 30 days")} value={d.price} onChangeText={price => setD({ ...d, price })} keyboardType="decimal-pad" maxLength={12} /></Ev><Field label={$t("app.screens.Memberships.perks_one_per_line", "Perks, one per line")} value={d.perks} onChangeText={perks => setD({ ...d, perks })} multiline maxLength={700} />
      {change ? <Text style={[T.small, { marginVertical: 6 }]}>{change}</Text> : null}<View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn title={busy ? 'Saving…' : 'Save'} disabled={busy} onPress={save} /><Btn kind="ghost" title={$t("app.screens.Memberships.back", "Back")} disabled={busy} onPress={() => setEdit(null)} /></View></Card> : null}
    {!xs.length ? <><EmptyArt k="both.r132_screen_membership_prices_empty_art" icon="wallet" /><Text style={T.small}>{$t("app.screens.Memberships.no_tiers_yet", "No tiers yet.")}</Text></> : xs.map(t => <Card key={t.id} style={{ marginBottom: 8 }}><PrintBand who={t.name} /><View style={{ flexDirection: 'row', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><Text style={[T.h3, { flexShrink: 1 }]}>{t.name}</Text><Tag label={t.active ? 'Open' : 'Closed'} /></View><Text style={T.small}>{rupees(t.price)} {$t("app.screens.Memberships.for_30_days_2", "for 30 days ·")} {count(t.members ?? 0, $t("app.screens.Memberships.member", "member"), $t("app.screens.Memberships.member_other", "members"))}</Text>{t.perks.map(p => <Text key={p} style={T.small}>• {p}</Text>)}
      {!no && off === t.id ? <><Text style={[T.body, { marginVertical: 8 }]}>{offWords(t.members ?? 0)}</Text><View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}><Btn small kind="danger" title={$t("app.screens.Memberships.close_it", "Close it")} disabled={busy} onPress={() => send(`/me/earn/tiers/${t.id}`, 'PUT', { name: t.name, price: t.price, perks: t.perks, active: false }, 'Closed')} /><Btn small kind="ghost" title={$t("app.screens.Memberships.back", "Back")} disabled={busy} onPress={() => setOff(null)} /></View></>
        : !no ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="ghost" title={$t("app.screens.Memberships.change", "Change")} disabled={busy} onPress={() => begin(t)} />{t.active ? <Btn small kind="ghost" title={$t("app.screens.Memberships.close", "Close")} disabled={busy} onPress={() => setOff(t.id)} /> : <Btn small kind="ghost" title={$t("app.screens.Memberships.open_again", "Open again")} disabled={busy} onPress={() => send(`/me/earn/tiers/${t.id}`, 'PUT', { name: t.name, price: t.price, perks: t.perks, active: true }, 'Open again')} />}</View> : null}{no || off === t.id ? null : <TierTerms key={t.price} tier={t} show={show} done={load} />}</Card>)}</>;
}
function Members() {
  const m = useList<Member>('/me/earn/members'), t = useList<Tier>('/me/earn/tiers'); const name = (id: string) => t.xs?.find(x => x.id === id)?.name ?? 'Tier';
  if (m.err) return <LoadError msg={m.err} onRetry={m.load} />; if (!m.xs) return <Wait />; if (!m.xs.length) return <Text style={T.small}>{$t("app.screens.Memberships.no_members_yet", "No members yet.")}</Text>;
  return <Section title={`${num(m.xs.length)}${m.xs.length >= 500 ? '+' : ''} ${plural(m.xs.length, $t("app.screens.Memberships.member", "member"), $t("app.screens.Memberships.member_other", "members"))}`}><Ev motionKey="glow.r132_creators_dash_members_bar" kind="rise">{m.xs.map(x => <Text key={x.memberId + x.tierId} style={[T.body, { marginBottom: 6 }]}>{x.handle} · {name(x.tierId)} · until {day(x.renewsAt)}{x.status === 'cancelled' ? ' (cancelled)' : ''}</Text>)}</Ev></Section>;
}
/** On a creator's profile: what can be joined. Nothing when there is nothing. */
export function JoinTiers({ creatorId, show }: { creatorId: string; show: any }) {
  const on = useMoney(undefined, 'membership'); const [xs, setXs] = useState<Tier[]>([]);
  useEffect(() => { let live = true; setXs([]); if (on) tiersOf<Tier[]>(creatorId).then(r => live && setXs(Array.isArray(r) ? r : [])).catch(() => {}); return () => { live = false; }; }, [on, creatorId]);
  if (!on || !xs.length) return null;
  return <Section title={$t("app.screens.Memberships.memberships", "Memberships")}>{xs.map(t => <Ev key={t.id} motionKey="glow.r132_creators_membership_tier" kind="rise"><Card style={{ marginBottom: 8 }}><PrintBand who={t.name} /><Text style={T.h3}>{t.name}</Text><Text style={T.small}>{rupees(t.price)} {$t("app.screens.Memberships.for_30_days_paid_once_it_isn_t_renewed_b", "for 30 days, paid once. It isn’t renewed by itself.")}</Text>{t.perks.map(p => <Text key={p} style={T.small}>• {p}</Text>)}<JoinOrGive tier={t} creatorId={creatorId} show={show} /></Card></Ev>)}</Section>;
}

/** R105 "Join to see": on a creator's profile when they have members-only posts this person can't see (the server omits them).
 *  Admin switch OFF = nothing. Joining costs money, so the button follows the money switch like JoinTiers; otherwise it says so. */
export function MembersJoinCard({ creatorId, show }: { creatorId: string; show: any }) {
  const features = useConfig(s => s.cfg.features) as any; const money = useMoney(undefined, 'membership'); const [xs, setXs] = useState<TierRow[] | null>(null);
  const on = membersPostsOn(features);   // admin level; the tiers (creator level, memberPosts) decide the rest
  useEffect(() => { let live = true; setXs(null); if (on) tiersOf<TierRow[]>(creatorId).then(r => live && setXs(Array.isArray(r) ? r : [])).catch(() => {}); return () => { live = false; }; }, [on, creatorId]);
  const j = on && money ? joinToSee(features, xs) : null; if (!j) return null;      // closed: no price and no word about joining
  return <Ev motionKey="both.r132_screen_exclusive_content_enter" kind="rise"><Card style={{ marginBottom: S.sm }}>
    <Ev motionKey="glow.r132_creators_exclusive_lock" kind="wobble"><Text style={T.h3}>{$t("app.r105.locked_title", "Members-only posts")}</Text></Ev>
    <Text style={[T.small, { marginBottom: 8 }]}>{`${j.count} ${j.count === 1 ? $t("app.r105.post", "post") : $t("app.r105.posts", "posts")} · ${j.upgrade ? $t("app.r105.upgrade_to_see", "upgrade to see them") : $t("app.r105.join_to_see", "join to see them")}`}</Text>
    {j.offer.map(t => <View key={t.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><Text style={[T.body, { flex: 1 }]}>{t.name} · {rupees(t.price)}</Text>
      {money ? <><RefundRule creatorId={creatorId} /><Btn small title={payTitle(rupees(t.price))} onPress={() => checkout('/earn/memberships/join', { tierId: t.id }, show)} /></> : null}</View>)}
  </Card></Ev>;
}

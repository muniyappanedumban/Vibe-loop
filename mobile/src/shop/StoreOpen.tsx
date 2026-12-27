// My stores, and opening one with the LoopVib ID (owner's yes 16 Dec, "Selling"). Only the questions the kind of store needs; nothing is sent before the last page.
import React, { useEffect, useState } from 'react';
import { dropDraft, loadDraft, useDraft } from '../lib/draft';
import { useOwnQuestions } from './OwnQuestions';
import { linkInk } from '../lib/linkInk';
import { Pressable, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Tag, ToggleRow, useToast } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { LocationPicker, MapPreview } from '../components/LocationPicker';
import { useSession, online } from '../lib/api';
import { useFormResume } from '../lib/drafts';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { HoursEdit } from './HoursEdit';
import { ContactFields, NO_CONTACT, TrialRows } from './StoreTrial';
import { Off, Pic, failed, guidesFirst, photosUp, useLoad, wrap } from './storeKit';
import { ALL_DAY, STEPS, bodyOf, contactLacks, hourLines, missing } from './storeRules';
import type { MyStore, OrderWay, Service, StoreKind, StoreState } from './storeTypes';

const K = 'app.shop.store.';

export const STATE = (s: StoreState, open?: boolean): string => ({ draft: $t(K + 'st_draft', 'Not sent yet'), waiting: $t(K + 'st_waiting', 'Being checked'), open: open ? $t(K + 'st_open', 'Open') : $t(K + 'st_closed_now', 'Closed now'), paused: $t(K + 'st_paused', 'Paused'), refused: $t(K + 'st_refused', 'Not accepted'), blocked: $t(K + 'st_blocked', 'Blocked'), closed: $t(K + 'st_closed', 'Closed for good') })[s];
export const SERVICE = (s: Service): [string, string] => ({ collect: [$t(K + 'sv_collect', 'People collect it'), $t(K + 'sv_collect_note', 'With a code, at your store')], quick: [$t(K + 'sv_quick', 'Quick, today'), $t(K + 'sv_quick_note', 'By you or a delivery person near you')], standard: [$t(K + 'sv_standard', 'On another day'), $t(K + 'sv_standard_note', 'You say in how many days')], courier: [$t(K + 'sv_courier', 'By courier or post'), $t(K + 'sv_courier_note', 'All over India')] } as const)[s] as any;
export const WAY = (w: OrderWay): [string, string] => ({ loopvib: [$t(K + 'w_loopvib', 'On LoopVib'), $t(K + 'w_loopvib_note', 'Cart, bill and order steps here')], outside: [$t(K + 'w_outside', 'On your website or app'), $t(K + 'w_outside_note', 'We open your page. You take the money and deliver')], store: [$t(K + 'w_store', 'Straight from you'), $t(K + 'w_store_note', 'The order comes into your chat')] } as const)[w] as any;
const SWITCH: Record<Service, string> = { quick: 'shopQuick', standard: 'shopNormal', courier: 'shopNormal', collect: 'shopSelfPickup' };
const icon = (x: string): IconName => x as IconName;
const Pick = ({ on, name, note, ic, onPress }: { on: boolean; name: string; note?: string; ic?: IconName; onPress: () => void }) => <Pressable accessibilityRole="radio" accessibilityState={{ checked: on }} accessibilityLabel={name} onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 56, paddingVertical: S.sm }}>
  {ic ? <Icon name={ic} size={20} color={C.violet} /> : null}<View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]}>{name}</Text>{note ? <Text style={T.small}>{note}</Text> : null}</View>
  <View style={{ width: 22, height: 22, borderRadius: 11, borderWidth: on ? 7 : 2, borderColor: on ? C.violet : C.inkSoft }} /></Pressable>;

export function ShopStores({ navigation }: any) {
  const on = useSwitch('shop'), l = useLoad(() => keep.mine(), []); const title = $t(K + 'mine', 'My stores');
  if (!on && !l.v?.items.length) return <Off title={title} />;
  return <Screen><Header title={title} sub={$t(K + 'mine_sub', 'Your LoopVib ID opens them. No second account.')} />
    <TrialRows navigation={navigation} />
    <LoadState loading={!l.v && !l.err} err={l.err} onRetry={l.load} offline={!online()} empty={l.v && !l.v.items.length ? $t(K + 'none', 'You have no store yet. It takes a few questions.') : null} />
    {l.v?.items.length ? <Card>{l.v.items.map(s => <Pressable key={s.id} accessibilityRole="button" accessibilityLabel={`${s.name}, ${STATE(s.state, s.open)}`} onPress={() => navigation.navigate(s.state === 'draft' || s.state === 'refused' ? 'ShopStoreOpen' : 'ShopStoreHome', { id: s.id })} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 68, paddingVertical: S.sm }}>
      <Pic uri={s.logo} size={46} /><View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{s.name}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{[s.town, s.role !== 'owner' ? ROLE(s.role) : ''].filter(Boolean).join(', ') || s.address}</Text></View><Tag label={STATE(s.state, s.open)} /></Pressable>)}</Card> : null}
    {on ? <Btn style={{ marginTop: S.md }} icon="plus" title={$t(K + 'open_one', 'Open a store')} onPress={() => navigation.navigate('ShopStoreOpen')} /> : null}
  </Screen>;
}
export const ROLE = (r: string): string => ({ owner: $t(K + 'r_owner', 'Owner'), manager: $t(K + 'r_manager', 'Manager'), products: $t(K + 'r_products', 'Products'), orders: $t(K + 'r_orders', 'Orders and packing'), accounts: $t(K + 'r_accounts', 'Accounts'), help: $t(K + 'r_help', 'Answers buyers'), stock: $t(K + 'r_stock', 'Stock') } as Record<string, string>)[r] ?? r;

/** A row in My profile: goes to the one store, the list, or opening one. */
export function StoreDoor({ navigation }: any) {
  const on = useSwitch('shop'); const l = useLoad(on ? () => keep.mine() : null, [on]); if (!on || !l.v) return null; const it = l.v.items;
  return <Row icon="shop" title={it.length === 1 ? it[0].name : it.length ? $t(K + 'mine', 'My stores') : $t(K + 'open_one', 'Open a store')} sub={it.length ? it.length === 1 ? STATE(it[0].state, it[0].open) : $t(K + 'n_stores', '{n} stores').replace('{n}', String(it.length)) : $t(K + 'open_sub', 'Sell with your LoopVib ID')}
    onPress={() => (it.length === 1 && !['draft', 'refused'].includes(it[0].state) ? navigation.navigate('ShopStoreHome', { id: it[0].id }) : navigation.navigate(it.length ? 'ShopStores' : 'ShopStoreOpen'))} />;
}

const NEED = (x: string): string => ({ kind: $t(K + 'n_kind', 'Choose what you open'), name: $t(K + 'n_name', 'Write the name of the store'), address: $t(K + 'n_address', 'Write the address'), pin: $t(K + 'n_pin', 'Write the 6 numbers of the PIN code'), map: $t(K + 'n_map', 'Show the place on the map'), hours: $t(K + 'n_hours', 'Say when you are open'), services: $t(K + 'n_services', 'Choose at least one way'), site: $t(K + 'n_site', 'Write the full address, with https://') } as Record<string, string>)[x] ?? x;

export function ShopStoreOpen({ navigation, route }: any) {
  const on = useSwitch('shop'), id = route?.params?.id as string | undefined, parent = route?.params?.parent as string | undefined; const { toast, show } = useToast(); const me = useSession(s => s.accounts?.find((a: any) => a.id === s.activeId)) as any;
  const kinds = useLoad(on ? () => keep.kinds() : null, [on]), [s, setS] = useState<Partial<MyStore>>({ orderWays: ['loopvib'], ...(parent ? { parentId: parent } : {}) }), [at, setAt] = useState(0), [busy, setBusy] = useState(false), [tried, setTried] = useState(false), [drafted, setDrafted] = useState(false), [map, setMap] = useState(false), [sent, setSent] = useState<MyStore | null>(null);
  useEffect(() => { if (s.id) { setDrafted(true); return; } loadDraft<Partial<MyStore>>('storeOpen').then(d => { if (d && !s.id) setS(v => ({ ...d, ...(v.parentId ? { parentId: v.parentId } : {}) })); setDrafted(true); }); }, []);      // what was typed before stays on this phone until the store is made
  useDraft('storeOpen', drafted && !s.id ? s : null);
  const asksWho = useSwitch('shopContact'), [who, setWho] = useState(NO_CONTACT);      // shopContact (OFF): who we may call
  useEffect(() => { if (id && asksWho) keep.contact(id).then(r => { if (r.contact) setWho(r.contact); }).catch(() => {}); }, [id, asksWho]);
  const own = useOwnQuestions('store', s.id);
  const review = useSwitch('shopSetupReview'), [back, setBack] = useState(false);
  const part: Record<Service, boolean> = { quick: useSwitch(SWITCH.quick), standard: useSwitch(SWITCH.standard), courier: useSwitch(SWITCH.courier), collect: useSwitch(SWITCH.collect) }, links = useSwitch('shopLinks');
  useEffect(() => { if (id) keep.mine().then(r => { const x = r.items.find(y => y.id === id); if (x) setS(x); }).catch(e => show(failed(e), 'err')); }, [id]);
  const fresh = (): Partial<MyStore> => ({ orderWays: ['loopvib'] });      // a new store, as it starts above
  const kept = useFormResume<{ s: Partial<MyStore>; at: number }>('storeOpen', { s, at }, on && !id && !parent, !id && !parent && !!(s.kind || s.name || s.address || s.pin), v => { setS(v.s); setAt(v.at || 0); });      // UX gap 16 (formResume, OFF): a new store keeps what was typed
  const title = $t(K + 'open_title', 'Open your store'); if (!on) return <Off title={title} />;
  const kind = kinds.v?.find(k => k.id === s.kind) ?? null, steps = STEPS(kind), step = steps[Math.min(at, steps.length - 1)], no = missing(step, s); const put = (x: Partial<MyStore>) => setS(v => ({ ...v, ...x }));
  const choose = (k: StoreKind) => put({ kind: k.id, services: k.services.filter(x => part[x]), ...(k.asks.includes('hours') ? {} : { hours: ALL_DAY }) });
  const next = () => { if (no.length) return setTried(true); setTried(false); setAt(at + 1); };
  // shopSetupReview: an Edit link next to each answer on the last page, and a way straight back to it.
  const edit = (x: (typeof steps)[number], what: string) => (review && steps.includes(x) ? <EditLink what={what} onPress={() => { setTried(false); setBack(true); setAt(steps.indexOf(x)); }} /> : undefined);
  const toLook = () => { if (no.length) return setTried(true); setTried(false); setBack(false); setAt(steps.length - 1); };
  const save = async () => { const b = bodyOf(s); const x = s.id ? await keep.change(s.id, b) : await keep.make(b); setS(v => ({ ...v, id: x.id })); void dropDraft('storeOpen'); return x; };
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const send = () => run(async () => { if (asksWho && contactLacks(who).length) { setTried(true); show($t(K + 'ct_need', 'Say who we may call about the store'), 'err'); return; } const x = await save(); void kept.clear(); await own.save(x.id); if (asksWho) await keep.setContact(x.id, who); try { setSent(await keep.send(x.id)); } catch (e) { if (!guidesFirst(e, navigation, 'store', x.id)) throw e; } });      // saved on the server: the phone's copy goes
  const later = () => run(async () => { const x = await save(); void kept.clear(); await own.save(x.id); show($t(K + 'kept', 'Kept. You find it in My stores.')); setTimeout(() => navigation.goBack(), 700); });
  if (sent) return <View style={{ flex: 1 }}><Screen><Header title={sent.state === 'open' ? $t(K + 'is_open', 'Your store is open') : $t(K + 'checking', 'We are checking your store')} />
    <Card><Row icon="check" title={$t(K + 'c_sent', 'Details sent')} /><Row icon="clock" title={sent.state === 'open' ? $t(K + 'c_done', 'Checked') : $t(K + 'c_people', 'LoopVib looks at them')} sub={sent.state === 'open' ? undefined : $t(K + 'c_tell', 'You get a message with the answer')} /><Row icon="shop" title={$t(K + 'c_add', 'You can add products now')} sub={$t(K + 'c_see', 'People see them when your store is open')} /></Card>
    <Btn style={{ marginTop: S.md }} icon="plus" title={$t(K + 'first', 'Add my first product')} onPress={() => navigation.replace('ShopStoreAdd', { id: sent.id })} /><Btn kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'to_store', 'Go to my store')} onPress={() => navigation.replace('ShopStoreHome', { id: sent.id })} /></Screen>{toast}</View>;
  const bad = (x: string) => (tried && no.includes(x) ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 4 }]}>{NEED(x)}</Text> : null);
  const flip = (x: Service) => put({ services: s.services?.includes(x) ? s.services.filter(y => y !== x) : [...(s.services ?? []), x] });
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'step', 'Step {a} of {b}').replace('{a}', String(at + 1)).replace('{b}', String(steps.length))} onBack={at ? () => { setTried(false); setAt(at - 1); } : undefined} />
    {kept.resumed ? <Card style={{ marginBottom: S.md, flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Icon name="check" size={18} color={C.violet} /><Text style={[T.small, { flex: 1 }]}>{$t(K + 'resumed', 'We kept what you typed. Go on where you stopped.')}</Text>
      <Btn small kind="ghost" title={$t(K + 'start_over', 'Start over')} disabled={busy} onPress={() => { void kept.clear(true); setS(fresh()); setAt(0); setTried(false); }} /></Card> : null}
    {s.reason && s.state === 'refused' ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'why_no', 'What has to change')}</Text><Text style={T.body}>{s.reason}</Text></Card> : null}
    {step === 'who' ? <><LoadState loading={!kinds.v && !kinds.err} err={kinds.err} onRetry={kinds.load} offline={!online()} />
      <Card><View accessibilityRole="radiogroup">{kinds.v?.map(k => <Pick key={k.id} on={s.kind === k.id} name={k.name} note={k.note} ic={icon(k.icon)} onPress={() => choose(k)} />)}</View>{bad('kind')}</Card>
      <Card style={{ marginTop: S.md }}><Field label={$t(K + 'f_name', 'Name of the store')} value={s.name ?? ''} onChangeText={name => put({ name })} maxLength={80} />{bad('name')}
        {me?.name && !s.name ? <View style={{ marginTop: S.sm, alignItems: 'flex-start' }}><Chip label={$t(K + 'use_name', 'Use {name}').replace('{name}', me.name)} onPress={() => put({ name: me.name })} /></View> : null}</Card></> : null}
    {step === 'place' ? <Card><Field label={$t(K + 'f_address', 'Address')} value={s.address ?? ''} onChangeText={address => put({ address })} maxLength={300} multiline />{bad('address')}
      <Field label={$t(K + 'f_pin', 'PIN code')} value={s.pin ?? ''} onChangeText={x => put({ pin: x.replace(/\D/g, '').slice(0, 6) })} keyboardType="number-pad" maxLength={6} />{bad('pin')}
      {s.lat != null ? <View style={{ marginTop: S.md }}><MapPreview lat={s.lat} lng={s.lng ?? null} name={s.name ?? ''} /></View> : null}
      <Btn small kind="ghost" icon="pin" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={s.lat != null ? $t(K + 'map_change', 'Change the place on the map') : $t(K + 'map_show', 'Show it on the map')} onPress={() => setMap(true)} />{bad('map')}
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'place_why', 'People see the address of a store. A home kitchen shows only the area until an order is accepted.')}</Text></Card> : null}
    {step === 'hours' ? <Card><HoursEdit value={s.hours ?? {}} onChange={hours => put({ hours })} />{bad('hours')}</Card> : null}
    {step === 'ways' ? <><Card><Text style={T.h3}>{$t(K + 'q_bring', 'How do people get it?')}</Text>{(Object.keys(part) as Service[]).filter(x => part[x]).map(x => <View key={x} style={{ marginTop: S.sm }}><ToggleRow value={!!s.services?.includes(x)} onChange={() => flip(x)} label={SERVICE(x)[0]} /><Text style={T.small}>{SERVICE(x)[1]}</Text></View>)}
      {!Object.values(part).some(Boolean) ? <Text style={T.small}>{$t(K + 'no_ways', 'No way to deliver is open in your area yet.')}</Text> : null}{bad('services')}</Card>
      {s.services?.some(x => x === 'quick' || x === 'standard') ? <Card style={{ marginTop: S.md }}><ToggleRow value={!!s.selfDelivery} onChange={selfDelivery => put({ selfDelivery })} label={$t(K + 'self', 'We bring it ourselves')} />{s.services.includes('quick') ? <><Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'km', 'Quick orders, how far?')}</Text><View style={[wrap, { marginTop: S.sm }]}>{[2, 3, 5, 8, 12].map(n => <Chip key={n} label={`${n} km`} active={s.quickKm === n} onPress={() => put({ quickKm: n })} />)}</View></> : null}</Card> : null}</> : null}
    {step === 'site' ? <Card><Field label={$t(K + 'f_site', 'Your website')} value={s.siteUrl ?? ''} onChangeText={x => put({ siteUrl: x.trim() })} autoCapitalize="none" keyboardType="url" placeholder={$t("app.shop.StoreOpen.https", "https://")} />{bad('site')}<Field label={$t(K + 'f_app', 'Your app (link of the app store page)')} value={s.appUrl ?? ''} onChangeText={x => put({ appUrl: x.trim() })} autoCapitalize="none" keyboardType="url" placeholder={$t("app.shop.StoreOpen.https", "https://")} />
      <Text style={[T.small, { marginTop: S.sm }]}>{kind?.id === 'brand' ? $t(K + 'site_why', 'We check that the page is yours.') : $t(K + 'site_if', 'Only if you have one.')}</Text>
      {links && s.siteUrl ? <View style={{ marginTop: S.sm }}><ToggleRow value={!!s.orderWays?.includes('outside')} onChange={v => put({ orderWays: v ? [...new Set([...(s.orderWays ?? []), 'outside' as const])] : (s.orderWays ?? []).filter(x => x !== 'outside') })} label={$t(K + 'site_order', 'People may also order there')} /></View> : null}</Card> : null}
    {step === 'look' ? <><Card>{review ? <Text style={[T.h3, { marginBottom: S.xs }]}>{$t(K + 'rv_title', 'Check your answers')}</Text> : null}<Row icon="shop" title={s.name ?? ''} sub={kind?.name} right={edit('who', $t(K + 'f_name', 'Name of the store'))} />{s.address ? <Row icon="pin" title={s.address} sub={s.pin} right={edit('place', $t(K + 'f_address', 'Address'))} /> : null}<Row icon="clock" title={hourLines(s.hours ?? {}).map(h => `${DAYWORD(h.days)} ${h.times}`).join(', ') || $t(K + 'always', 'Always')} right={edit('hours', $t(K + 'rv_hours', 'Hours'))} /><Row icon="send" title={(s.services ?? []).map(x => SERVICE(x)[0]).join(', ')} right={edit('ways', $t(K + 'q_bring', 'How do people get it?'))} />{s.siteUrl ? <Row icon="globe" title={s.siteUrl} right={edit('site', $t(K + 'f_site', 'Your website'))} /> : null}</Card>
      <Card style={{ marginTop: S.md, flexDirection: 'row', alignItems: 'center', gap: S.md }}><Pic uri={s.logo} size={56} /><View style={{ flex: 1 }}><Text style={T.body}>{$t(K + 'logo_if', 'A picture or logo, if you have one')}</Text><Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={s.logo ? $t(K + 'change', 'Change') : $t(K + 'choose', 'Choose')} onPress={() => run(async () => { const [logo] = await photosUp('gallery', 1); if (logo) put({ logo }); })} /></View></Card>
      {asksWho ? <Card style={{ marginTop: S.md }}><ContactFields v={who} put={setWho} tried={tried} /></Card> : null}
      {kind?.papers.length || kind?.ifHave.length ? <Card style={{ marginTop: S.md }}>{kind.papers.map(p => <Row key={p} icon="shield" title={p} sub={$t(K + 'paper_need', 'Needed by law for this kind of store')} />)}{kind.ifHave.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'paper_if', 'If you have them: {list}. You can add them later.').replace('{list}', kind.ifHave.join(', '))}</Text> : null}</Card> : null}
      <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'free_note', 'You see every fee before you agree to it.')}</Text></> : null}
    <View style={{ marginTop: S.lg, gap: S.sm }}>{step === 'look' ? <>{own.card}<Btn title={$t(K + 'send', 'Send to be checked')} disabled={busy} onPress={send} /><Btn kind="ghost" title={$t(K + 'keep', 'Keep for later')} disabled={busy} onPress={later} /></> : <>{review && back ? <Btn title={$t(K + 'rv_back', 'Back to the summary')} onPress={toLook} /> : null}<Btn kind={review && back ? 'ghost' : undefined} title={$t(K + 'next', 'Next')} onPress={next} /></>}</View>
  </Screen><LocationPicker visible={map} onClose={() => setMap(false)} onPick={p => { setMap(false); if (p?.lat != null) put({ lat: p.lat, lng: p.lng, ...(s.address ? {} : { address: p.place }) }); else if (p) show($t(K + 'no_spot', 'That place has no spot on the map. Choose another one.'), 'err'); }} />{toast}</View>;
}
const EditLink = ({ what, onPress }: { what: string; onPress: () => void }) => <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'rv_edit_a', 'Edit {what}').replace('{what}', what)} onPress={onPress} hitSlop={8} style={{ minHeight: 44, minWidth: 44, justifyContent: 'center', paddingHorizontal: S.sm }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t(K + 'rv_edit', 'Edit')}</Text></Pressable>;
const D = () => [$t(K + 'mon', 'Monday'), $t(K + 'tue', 'Tuesday'), $t(K + 'wed', 'Wednesday'), $t(K + 'thu', 'Thursday'), $t(K + 'fri', 'Friday'), $t(K + 'sat', 'Saturday'), $t(K + 'sun', 'Sunday')];
export function DAYWORD(days: string[]): string { const n = days.map(d => D()[['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'].indexOf(d)]); return n.length === 7 ? $t(K + 'every_day', 'Every day') : n.length > 2 ? $t(K + 'day_to', '{a} to {b}').replace('{a}', n[0]).replace('{b}', n[n.length - 1]) : n.join(', '); }
export const dayName = (i: number) => D()[i];

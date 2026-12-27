import { MoneyTop, StateRing } from '../components/MoneyTop';
import { settledOf } from '../lib/moneyRing';
import { vibeCapsuleOn } from '../lib/vibeModules';
import { sayWith } from '../lib/sayWith';
import { vsp } from '../theme/tokens';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { niceDay } from '../lib/niceDay';
import { ModuleLinks } from './LoopPosts';
import { noGreen, skyTint } from '../theme/skylineTheme';
import { Ev } from '../lib/motionEvent';
import { RemindButton, ShareTabs } from './LoopChat';
import { t as $t } from '../lib/config';
import { dateTime, rupees } from '../lib/locale';
import { count } from '../lib/plural';
import { usePulled } from '../lib/usePulled';
import { CollapsibleSection } from '../components/Collapsible';
import { QuestsCard } from '../components/QuestsCard';
import { Fx, useMotion } from '../lib/motion';
import { LEAVE_MS } from '../lib/motionEvent';
// LoopVib add-ons (batch 1). Every screen talks to /addons/* and respects the admin switches (addons.glow.* / addons.hush.*).
// Glow: Daily Spark · Time Capsules · Kudos.  Hush: Pacts · Hush Tab · Safe Arrival.  Hubs: GlowExtras · HushExtras.
import React, { useCallback, useRef, useState } from 'react';
import { HOLDS } from '../lib/holds';
import { withVault } from '../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable, Linking } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { Screen, Header, Card, Row, Section, Btn, Field, Chip, useToast, Tag } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call, useSession } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { useConfig } from '../lib/config';
import { ago } from '../lib/util';
import { lost, reach, said, title, warn, words, type Action } from '../lib/safeArrival';
import { ADDON_ENTRIES } from './extras/index';
import { extraShown } from '../lib/sectionSwitches';
import { Mo } from '../lib/motionKit';
import { VibeSyncCard } from '../components/VibeSyncCard';
import { useChat } from '../chat/useChat';
import { WorkHelp } from '../handy/live/Group';

type U = { id: string; name: string; handle: string } | null;
function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.Addons.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ListLoading style={{ marginTop: 30 }} />;
const addon = (path: string) => { const a = (useConfig.getState().cfg as any).addons; const [m, k] = path.split('.'); return a?.[m]?.[k] !== false; };
const extra = (e: { route: string; flag?: string }) => { const c = useConfig.getState().cfg as any; return extraShown(e, c.addons, c.features); };
const money = (minor: number, cur: string) => rupees(minor, cur === 'INR' ? '₹' : cur + ' ');
const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

// ---------------- hubs ----------------
export function GlowExtras({ navigation }: any) {
  const capsules = useConfig(s => vibeCapsuleOn(s.cfg.features)) ? 'VibeCapsules' : 'Capsules';   // one list on the server: the newer page while it is on
  const items = [
    { k: 'glow.dailySpark', route: 'DailySpark', icon: 'spark', title: 'Daily Spark', sub: 'One question a day — answer to see everyone else’s' },
    { k: 'glow.capsules', route: 'Capsules', icon: 'lock', title: 'Time Capsules', sub: 'Seal a note today, open it on a date you choose' },
    { k: 'glow.kudos', route: 'Kudos', icon: 'heart', title: 'Kudos', sub: 'Thank people with a badge · weekly Kudos Board' },
    ...ADDON_ENTRIES.filter(e => e.module === 'glow').map(e => ({ k: e.flag, route: e.route, icon: e.icon, title: e.title, sub: e.sub })),
  ].filter(i => extra({ route: i.route, flag: i.k }));
  return <Screen><Header title={$t("app.screens.Addons.glow_extras", "Glow Extras")} sub={`${items.length} extras · little rituals that make Glow yours`} />
    <QuestsCard />
    <ModuleLinks side="glow" navigation={navigation} />
    <VibeSyncCard navigation={navigation} />
    <Card>{items.map(i => <Row key={i.route} icon={i.icon as any} title={i.title} sub={i.sub} onPress={() => navigation.navigate(i.route === 'Capsules' ? capsules : i.route)} />)}
      {!items.length ? <Text style={T.small}>{$t("app.screens.Addons.extras_are_switched_off_right_now", "Extras are switched off right now.")}</Text> : null}</Card></Screen>;
}
export function HushExtras({ navigation }: any) {
  const sa = addon('hush.safeArrival');
  const tileOn = useMotion('hush.r72_hush_settings_extra_tile_open'); const [tapped, setTapped] = useState(''); useFocusEffect(useCallback(() => { setTapped(''); }, []));   // R72 (OFF): the tile grows, then its screen opens
  const open = (route: string) => { setTapped(route); if (tileOn) setTimeout(() => navigation.navigate(route), LEAVE_MS); else navigation.navigate(route); };
  return <Screen><Header title={$t("app.screens.Addons.hush_extras", "Hush Extras")} sub={$t("app.screens.Addons.practical_tools_for_your_people", "Practical tools for your people")} />
    <ModuleLinks side="hush" navigation={navigation} />
    <Card>
      {sa ? <Row icon="clock" title={$t("app.screens.Addons.safe_arrival", "Safe Arrival")} sub={$t("app.screens.Addons.check_in_when_you_get_there_or_your_peop", "Check in when you get there — or your people get a nudge")} onPress={() => navigation.navigate('SafeArrival')} /> : null}
      {addon('hush.pacts') ? <Row icon="check" title={$t("app.screens.Addons.pacts", "Pacts")} sub={$t("app.screens.Addons.shared_checklists_open_any_chat_pacts", "Shared checklists — open any chat › ⋯ › Pacts")} /> : null}
      {addon('hush.tab') ? <Row icon="cash" title={$t("app.screens.Addons.hush_tab", "Hush Tab")} sub={$t("app.screens.Addons.split_costs_in_a_chat_open_any_chat_hush", "Split costs in a chat — open any chat › ⋯ › Hush Tab")} /> : null}
      {ADDON_ENTRIES.filter(e => e.module === 'hush' && extra(e)).map(e => <Ev key={e.route} motionKey="hush.r72_hush_settings_extra_tile_open" kind="rise" when={tapped === e.route} trigger={tapped === e.route}><Row icon={e.icon as any} title={e.title} sub={e.needsConv ? `${e.sub} — open a chat › ⋯ › Extras` : e.sub} onPress={e.needsConv ? undefined : () => open(e.route)} /></Ev>)}
    </Card></Screen>;
}

// ---------------- Glow · Daily Spark ----------------
type Ans = { id: string; text: string; at: number; user: U; mine: boolean; cheers: number; cheered: boolean };
export function DailySpark() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ day: string; question: string; answered: boolean; mine: Ans | null; total: number; answers: Ans[] }>('/addons/spark');
  const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false); const [edit, setEdit] = useState(false);
  const send = async () => { setBusy(true); try { await call('POST', '/addons/spark', { text: txt.trim() }); setTxt(''); setEdit(false); reload(); show('Answer posted'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const cheer = (a: Ans) => call('POST', `/addons/spark/${a.id}/cheer`).then(reload).catch(e => show(e.message, 'err'));
  const others = (r: any): Ans[] => (r?.answers ?? []).filter((a: Ans) => !a.mine);
  const row = (a: Ans) => <Row key={a.id} icon="user" title={a.user?.name ?? 'Someone'} sub={a.text}
    right={<Pressable onPress={() => cheer(a)} accessibilityRole="button" accessibilityLabel={$t("app.screens.Addons.cheer", "Cheer")}><Tag label={`${a.cheered ? '★' : '☆'} ${a.cheers}`} color={a.cheered ? C.violet : C.inkSoft} bg={a.cheered ? C.violetSoft : C.track} /></Pressable>} />;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Addons.daily_spark", "Daily Spark")} sub={d ? `${count(d.total, $t("app.screens.Addons.answer_one", "answer"), $t("app.screens.Addons.answer_other", "answers"))} today` : 'Today’s question'} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Mo motionKey="glow.r72_glow_extras_spark_of_day_glint"><Card style={{ backgroundColor: C.violetSoft }}><Text style={T.tiny}>{$t("app.screens.Addons.today", "TODAY ·")} {niceDay(d.day)}</Text><Text style={[T.h2, { marginTop: 6 }]}>{d.question}</Text></Card></Mo>
      {!d.answered || edit ? <Card style={{ marginTop: S.md }}>
        <Field label={d.answered ? 'Edit your answer' : 'Your answer (others’ answers unlock after you post)'} value={txt} onChangeText={setTxt} multiline maxLength={280} placeholder={$t("app.screens.Addons.keep_it_real", "Keep it real…")} />
        <Btn title={busy ? 'Posting…' : d.answered ? 'Save' : 'Post answer'} disabled={busy || !txt.trim()} onPress={send} />
      </Card> : <Card style={{ marginTop: S.md }}><Row icon="check" tint={noGreen("#0D795C")} title={$t("app.screens.Addons.you_answered", "You answered")} sub={d.mine?.text} right={<Btn small kind="ghost" title={$t("app.screens.Addons.edit", "Edit")} onPress={() => { setTxt(d.mine?.text ?? ''); setEdit(true); }} />} /></Card>}
      {d.answered ? <Section title={$t("app.screens.Addons.everyone_s_answers", "Everyone’s answers")}><Card>
        {others(d).map(row)}<MoreRows path="/addons/spark" first={d} read={others} row={row} />
        {!others(d).length && !(d as any).nextCursor ? <Text style={T.small}>{$t("app.screens.Addons.you_re_first_today_check_back_later", "You’re first today — check back later.")}</Text> : null}
      </Card></Section> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Glow · Time Capsules ----------------
type Cap = { id: string; title: string; audience: string; unlockAt: number; at: number; sealed: boolean; mine: boolean; owner: U; text: string | null };
const SEAL = [{ l: '1 week', d: 7 }, { l: '1 month', d: 30 }, { l: '6 months', d: 182 }, { l: '1 year', d: 365 }, { l: '5 years', d: 1826 }];
export function Capsules() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ mine: Cap[]; opened: Cap[] }>('/addons/capsules');
  const [f, setF] = useState({ title: '', text: '', days: 30, audience: 'me' }); const [busy, setBusy] = useState(false); const [open, setOpen] = useState<string | null>(null);
  const make = async () => { setBusy(true); try { await call('POST', '/addons/capsules', { title: f.title.trim(), text: f.text.trim(), audience: f.audience, unlockAt: Date.now() + f.days * 86_400_000 }); setF({ ...f, title: '', text: '' }); show('Sealed — see you then'); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const del = (c: Cap) => call('DELETE', `/addons/capsules/${c.id}`).then(() => { show('Capsule deleted'); reload(); }).catch(e => show(e.message, 'err'));
  const Item = ({ c }: { c: Cap }) => <View>
    <Row icon={c.sealed ? 'lock' : 'spark'} tint={c.sealed ? C.inkSoft : C.violet} title={c.title} sub={c.sealed ? `Sealed · opens ${when(c.unlockAt)}` : `Opened ${ago(c.unlockAt)}${c.mine ? '' : ` · from ${c.owner?.name}`}`}
      onPress={() => !c.sealed && setOpen(open === c.id ? null : c.id)} right={c.mine ? <Btn small kind="ghost" title={$t("app.screens.Addons.delete", "Delete")} onPress={() => del(c)} /> : undefined} />
    {open === c.id && c.text ? <Text style={[T.body, { marginLeft: 52, marginBottom: 10 }]}>{c.text}</Text> : null}
  </View>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Addons.time_capsules", "Time Capsules")} sub={$t("app.screens.Addons.write_now_open_later", "Write now, open later")} />
    <Card>
      <Field label={$t("app.screens.Addons.title", "Title")} value={f.title} onChangeText={t => setF({ ...f, title: t })} maxLength={80} placeholder={$t("app.screens.Addons.dear_future_me", "Dear future me")} />
      <Field label={$t("app.screens.Addons.message_sealed_until_it_opens", "Message (sealed until it opens)")} value={f.text} onChangeText={t => setF({ ...f, text: t })} multiline maxLength={5000} placeholder={$t("app.screens.Addons.what_do_you_hope_has_changed", "What do you hope has changed?")} />
      <Text style={T.tiny}>{$t("app.screens.Addons.opens_in", "OPENS IN")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{SEAL.map(s => <Chip key={s.d} label={s.l} active={f.days === s.d} onPress={() => setF({ ...f, days: s.d })} />)}</View>
      <Text style={T.tiny}>{$t("app.screens.Addons.who_can_open_it", "WHO CAN OPEN IT")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}><Chip label={$t("app.screens.Addons.only_me", "Only me")} active={f.audience === 'me'} onPress={() => setF({ ...f, audience: 'me' })} /><Chip label={$t("app.screens.Addons.my_squad", "My Squad")} active={f.audience === 'friends'} onPress={() => setF({ ...f, audience: 'friends' })} /></View>
      <Btn title={busy ? 'Sealing…' : 'Seal capsule'} icon="lock" disabled={busy || !f.title.trim() || !f.text.trim()} onPress={make} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="Capsules" id="your-capsules" index={0} title={`Your capsules · ${d.mine.length}`}><Card>{d.mine.map(c => <Item key={c.id} c={c} />)}{!d.mine.length ? <Text style={T.small}>{$t("app.screens.Addons.none_yet", "None yet.")}</Text> : null}</Card></CollapsibleSection>
      {d.opened.length ? <CollapsibleSection screen="Capsules" id="opened-by-your-squad" index={1} title={$t("app.screens.Addons.opened_by_your_squad", "Opened by your Squad")}><Card>{d.opened.map(c => <Item key={c.id} c={c} />)}</Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Glow · Kudos ----------------
export function Kudos() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ kinds: Record<string, string>; left: number; board: { user: U; count: number }[]; received: { id: string; label: string; note: string; at: number; from: U }[]; totals: Record<string, number> }>('/addons/kudos');
  const [to, setTo] = useState(''); const [kind, setKind] = useState('helpful'); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const give = async () => { setBusy(true); try { const r = await call<any>('POST', '/addons/kudos', { to: to.trim(), kind, note: note.trim() }); show(`Kudos sent · ${r.left} left today`); setTo(''); setNote(''); reload(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Addons.kudos", "Kudos")} sub={d ? `${d.left} left to give today` : 'Thank someone'} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Field label={$t("app.screens.Addons.to_id", "To (@ID)")} value={to} onChangeText={setTo} autoCapitalize="none" placeholder="@name" />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{Object.entries(d.kinds).map(([k, l]) => <Chip key={k} label={l} active={kind === k} onPress={() => setKind(k)} />)}</View>
        <Field label={$t("app.screens.Addons.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={140} placeholder={$t("app.screens.Addons.your_tips_saved_my_trip", "Your tips saved my trip")} />
        <Mo motionKey="glow.r72_squad_moods_hoods_kudos_card_slide" trigger={d.left}><Btn title={busy ? 'Sending…' : 'Send kudos'} icon="heart" disabled={busy || to.trim().length < 2 || d.left < 1} onPress={give} /></Mo>
      </Card>
      <CollapsibleSection screen="Kudos" id="kudos-board-this-week" index={0} title={$t("app.screens.Addons.kudos_board_this_week", "Kudos Board · this week")}><Card>{d.board.map((b, i) => <Row key={b.user?.id ?? i} icon="star" tint={i < 3 ? C.tangerine : C.violet} title={`${i + 1}. ${b.user?.name}`} sub={b.user?.handle} right={<Tag label={String(b.count)} />} />)}
        {!d.board.length ? <Text style={T.small}>{$t("app.screens.Addons.no_kudos_this_week_yet_be_the_first", "No kudos this week yet — be the first.")}</Text> : null}</Card></CollapsibleSection>
      <CollapsibleSection screen="Kudos" id="your-badges" index={1} title={$t("app.screens.Addons.your_badges", "Your badges")}><Card><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{Object.entries(d.totals).map(([l, n]) => <Tag key={l} label={`${l} · ${n}`} />)}</View></Card></CollapsibleSection>
      {d.received.length ? <CollapsibleSection screen="Kudos" id="received" index={2} title={$t("app.screens.Addons.received", "Received")}><Card>{d.received.map(k => <Row key={k.id} icon="heart" title={`${k.label} from ${k.from?.name}`} sub={[k.note, ago(k.at)].filter(Boolean).join(' · ')} />)}</Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Hush · Pacts ----------------
type PItem = { id: string; text: string; done: boolean; by: string | null };
type Pct = { id: string; title: string; dueAt: number | null; items: PItem[]; done: number; total: number; createdBy: U };
function PactsScreen({ route, navigation }: any) {
  const people = useChat(s => s.convs.find(x => x.id === route?.params?.convId)?.members); const myId = useSession(x => x.activeId) ?? ''; const names = React.useMemo(() => ({ ...Object.fromEntries((people ?? []).map(m => [m.id, m.name.split(' ')[0]])), [myId]: $t('app.chat.CallPeople.you', 'You') }), [people, myId]);
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Pct[]>(cid ? `/addons/convs/${cid}/pacts` : null);
  const [title, setTitle] = useState(''); const [items, setItems] = useState(''); const [adds, setAdds] = useState<Record<string, string>>({});
  const act = (p: Pct, body: any) => call('PATCH', `/addons/pacts/${p.id}`, body).then(reload).catch(e => show(e.message, 'err'));
  const make = () => call('POST', `/addons/convs/${cid}/pacts`, { title: title.trim(), items: items.split('\n').map(s => s.trim()).filter(Boolean) }).then(() => { setTitle(''); setItems(''); reload(); show('Pact created'); }).catch(e => show(e.message, 'err'));
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Addons.pacts", "Pacts")} sub={$t("app.screens.Addons.shared_checklists_for_this_chat", "Shared checklists for this chat")} />
    <Card>
      <Field label={$t("app.screens.Addons.new_pact", "New Pact")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.Addons.goa_trip_prep", "Goa trip prep")} />
      <Field label={$t("app.screens.Addons.items_one_per_line", "Items (one per line)")} value={items} onChangeText={setItems} multiline placeholder={'Book train\nPack sunscreen'} />
      <Btn title={$t("app.screens.Addons.create_pact", "Create Pact")} icon="check" disabled={!title.trim()} onPress={make} />
    </Card>
    {d && (people?.length ?? 0) > 1 ? <WorkHelp items={d.flatMap(p => p.items)} names={names} navigation={navigation} /> : null}
    {!d ? <Wait err={err} retry={reload} /> : d.map(p => <Ev key={p.id} motionKey="hush.r72_hush_extras_pact_signed_seal" kind="stamp"><Card style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{p.title}</Text><Tag label={`${p.done}/${p.total}`} color={p.done === p.total && p.total ? C.money : C.violet} /></View>
      {p.items.map(i => <Pressable key={i.id} {...HOLDS} onPress={() => act(p, { toggle: i.id })} accessibilityRole="checkbox" accessibilityState={{ checked: i.done }} aria-checked={i.done} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(8) }}>
        <View style={{ width: 22, height: 22, borderRadius: 6, borderWidth: 2, borderColor: i.done ? C.money : C.line, backgroundColor: i.done ? C.money : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{i.done ? <Icon name="check" size={14} color="#fff" /> : null}</View>
        <Text style={[T.body, { flex: 1, textDecorationLine: i.done ? 'line-through' : 'none', color: i.done ? C.inkSoft : C.ink }]}>{i.text}</Text>
        <Pressable accessibilityRole="button" onPress={() => act(p, { remove: i.id })} accessibilityLabel={$t("app.screens.Addons.remove_item", "Remove item")} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={18} color={C.inkSoft} /></Pressable>
      </Pressable>)}
      <FieldRow><View style={{ flex: 1 }}><Field value={adds[p.id] ?? ''} onChangeText={t => setAdds({ ...adds, [p.id]: t })} placeholder={$t("app.screens.Addons.add_an_item", "Add an item")} /></View>
        <Btn small title={$t("app.screens.Addons.add", "Add")} disabled={!(adds[p.id] ?? '').trim()} onPress={() => { act(p, { add: adds[p.id] }); setAdds({ ...adds, [p.id]: '' }); }} /></FieldRow>
    </Card></Ev>)}
    {d && !d.length ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Addons.no_pacts_in_this_chat_yet", "No Pacts in this chat yet.")}</Text> : null}
  </Screen>{toast}</View>;
}
export const Pacts = withVault('Pacts', PactsScreen);

// ---------------- Hush · Tab ----------------
type TabT = { id: string; title: string; amount: number; currency: string; at: number; mine?: boolean; paidBy: U; split: { user: U; share: number; settled: boolean }[] };
function HushTabScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const me = useSession(x => x.activeId);
  const [d, err, reload] = useLoad<{ tabs: TabT[]; balances: { user: U; net: number }[]; myNet: number }>(cid ? `/addons/convs/${cid}/tabs` : null);
  const [title, setTitle] = useState(''); const [amt, setAmt] = useState(route?.params?.amount ? String(route.params.amount) : '');
  const add = () => { const minor = Math.round(parseFloat(amt) * 100); if (!(minor > 0)) return show('Enter an amount', 'err');
    call('POST', `/addons/convs/${cid}/tabs`, { title: title.trim(), amount: minor }).then(() => { setTitle(''); setAmt(''); reload(); show('Added and split equally'); }).catch(e => show(e.message, 'err')); };
  const settle = (t: TabT, uid?: string) => call('POST', `/addons/tabs/${t.id}/settle${uid ? `?uid=${uid}` : ''}`).then(() => { reload(); show('Marked settled'); }).catch(e => show(e.message, 'err'));
  return <View style={{ flex: 1 }}><Screen>
    <Ev motionKey="hush.r72_hush_chats_hush_header_calm_in" kind="rise"><Header title={$t("app.screens.Addons.hush_tab", "Hush Tab")} sub={$t("app.screens.Addons.who_paid_who_owes_no_money_moves_here", "Who paid, who owes — no money moves here")} /></Ev>
    {d ? <MoneyTop who={String(cid ?? 'tab')} label={d.myNet === 0 ? $t('app.screens.Addons.tab_square', 'All square') : d.myNet > 0 ? $t('app.screens.Addons.tab_owed', 'You get back') : $t('app.screens.Addons.tab_owe', 'You owe')} amount={money(Math.abs(d.myNet), 'INR')}><Card style={{ backgroundColor: d.myNet >= 0 ? C.mintSoft : skyTint('#FFE9EC') }}><Text style={T.tiny}>{$t("app.screens.Addons.your_balance_in_this_chat", "YOUR BALANCE IN THIS CHAT")}</Text>
      <Text style={[T.h2, { marginTop: 4 }]}>{d.myNet === 0 ? 'All square' : d.myNet > 0 ? `You’re owed ${money(d.myNet, 'INR')}` : `You owe ${money(-d.myNet, 'INR')}`}</Text></Card></MoneyTop> : null}
    <Card style={{ marginTop: S.md }}>
      <Field label={$t("app.screens.Addons.what_for", "What for")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.Addons.dinner_at_toit", "Dinner at Toit")} />
      <Field label={$t("app.screens.Addons.total_you_paid", "Total you paid (₹)")} value={amt} onChangeText={t => setAmt(t.replace(/[^0-9.]/g, ''))} keyboardType="decimal-pad" placeholder="1200" />
      <Btn title={$t("app.screens.Addons.add_split_equally", "Add & split equally")} icon="cash" disabled={!title.trim() || !amt} onPress={add} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.tabs.map(t => <Card key={t.id} style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><StateRing full={settledOf(t.split)} tone="wait" size={48} /><Text style={[T.h3, { flex: 1 }]}>{t.title}</Text><Text style={T.h3}>{money(t.amount, t.currency)}</Text></View>
      <Text style={T.small}>{sayWith($t('app.screens.Addons.paid_by', "Paid by {x}"), t.paidBy?.name)} · {ago(t.at)}</Text>
      {t.split.map(s => <Row key={s.user?.id} icon={s.settled ? 'check' : 'clock'} tint={s.settled ? C.money : C.tangerine} title={s.user?.name ?? '—'} sub={money(s.share, t.currency)}
        right={!s.settled ? <Btn small kind="ghost" title={$t("app.screens.Addons.settled", "Settled")} onPress={() => settle(t, s.user?.id)} /> : <Tag label={$t("app.screens.Addons.settled_2", "SETTLED")} color={noGreen('#0D795C')} bg={C.mintSoft} />} />)}
      {t.mine && t.split.some(s => !s.settled) ? <RemindButton tabId={t.id} show={show} /> : null}
    </Card>)}
    {d ? <ShareTabs rows={d.tabs.map(t => { const s = t.split.find(x => x.user?.id === me); return { title: t.title, total: money(t.amount, t.currency), mine: s ? money(s.share, t.currency) : '', settled: !!s?.settled }; })} /> : null}
    {d && !d.tabs.length ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Addons.nothing_on_the_tab_yet", "Nothing on the Tab yet.")}</Text> : null}
  </Screen>{toast}</View>;
}
export const HushTab = withVault('HushTab', HushTabScreen);

// ---------------- Hush · Safe Arrival ----------------
words($t);
type SA = { id: string; note: string; dueAt: number; status: string; user: U; watchers: U[]; alerts?: number; warning?: string | null; told?: number | null; clockOk?: boolean };
export function SafeArrival() {
  const moHome = useMotion('hush.safe_arrival'); const [home, setHome] = useState(0);
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ mine: SA | null; watching: SA[] }>('/addons/safe-arrival');
  const [fr, frErr, frLoad] = useLoad<{ friends: { id: string; name: string; handle: string }[] }>('/friends');
  const [mins, setMins] = useState(30); const [w, setW] = useState<string[]>([]); const [note, setNote] = useState('');
  const [choose, setChoose] = useState(false); const [busy, setBusy] = useState(false); const going = useRef(false);
  // Whether someone can be reached changes without us: asked again while the page is open.
  const mineId = d?.mine?.id; useFocusEffect(useCallback(() => { if (!mineId) return; const t = setInterval(reload, 30_000); return () => clearInterval(t); }, [mineId, reload]));
  const send = async (action: Action, path: string, body: object) => {
    if (going.current) return; going.current = true; setBusy(true);
    try { const r = await call<SA>('POST', path, body); const t = said(action, r); show(t.text, t.bad ? 'err' : undefined); setChoose(false); if (action === 'arrived') setHome(x => x + 1); }
    catch (e: any) { show(e?.status ? e.message : lost(action), 'err'); }
    finally { going.current = false; setBusy(false); reload(); }
  };
  const start = () => send('start', '/addons/safe-arrival', { minutes: mins, watchers: w, note: note.trim() });
  const act = (action: Exclude<Action, 'start'>, minutes?: number) => { if (d?.mine) send(action, `/addons/safe-arrival/${d.mine.id}`, { action, minutes }); };
  const warning = d?.mine ? warn(d.mine) : null;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Addons.safe_arrival", "Safe Arrival")} sub={$t("app.screens.Addons.your_people_get_a_nudge_if_you_don_t_che", "Your people get a nudge if you don’t check in")} />
    {d && err ? <Card style={{ borderColor: C.danger, marginBottom: 8 }}><Text style={T.body}>{$t("app.screens.Addons.safe_stale", "Couldn’t refresh, so this may be out of date.")} {err}</Text><Btn small kind="ghost" title={$t("app.screens.Addons.try_again", "Try again")} onPress={reload} style={{ marginTop: 8 }} /></Card> : null}
    {!d ? <Wait err={err} retry={reload} /> : d.mine && !choose ? <Card style={{ borderColor: d.mine.status === 'alerted' || warning ? C.danger : C.violet }}>
      <Text style={T.tiny}>{title(d.mine)}</Text>
      {warning ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginTop: 6, fontWeight: '700' }]}>{warning}</Text> : null}
      {d.mine.clockOk === false ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginTop: 6, fontWeight: '700' }]}>{$t("app.screens.Addons.safe_clock", "Alerts may be late right now. Tell someone yourself when you expect to arrive.")}</Text> : null}
      {warning ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small title={$t("app.screens.Addons.safe_choose", "Choose someone else")} onPress={() => { setW([]); setChoose(true); }} />{d.mine.status === 'alerted' || reach(d.mine) === 'nobody' ? <Btn small kind="danger" title={$t("app.screens.Addons.call_112", "Call 112")} onPress={() => { Linking.openURL('tel:112').catch(() => show($t("app.screens.Addons.dial_112", "Dial 112 on your phone"), 'err')); }} /> : null}</View> : null}
      <Text style={[T.h2, { marginTop: 4 }]}>{sayWith($t('app.screens.Addons.check_in_by', "Check in by {x}"), when(d.mine.dueAt))}</Text>
      <Text style={T.small}>{d.mine.note || 'No note'} · watching: {d.mine.watchers.map(x => x?.name).join(', ')}</Text>
      <Btn title={$t("app.screens.Addons.i_ve_arrived_safely", "I’ve arrived safely")} icon="check" style={{ marginTop: S.md }} disabled={busy} onPress={() => act('arrived')} />
      {home ? <Fx on={moHome} kind="slide" trigger={home} style={{ alignSelf: 'center', marginTop: 8 }}><View accessible accessibilityLabel={$t("app.screens.Addons.arrived_home", "Arrived home")}><Icon name="home" size={30} color={C.violet} /></View></Fx> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}><Btn small kind="ghost" title="+15 min" disabled={busy} onPress={() => act('extend', 15)} style={{ flex: 1 }} /><Btn small kind="ghost" title="+1 hour" disabled={busy} onPress={() => act('extend', 60)} style={{ flex: 1 }} /><Btn small kind="danger" title={$t("app.screens.Addons.cancel", "Cancel")} disabled={busy} onPress={() => act('cancel')} style={{ flex: 1 }} /></View>
    </Card> : <Card>
      <Text style={T.tiny}>{$t("app.screens.Addons.i_should_be_there_in", "I SHOULD BE THERE IN")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{[15, 30, 60, 120, 240].map(m => <Chip key={m} label={m < 60 ? `${m} min` : `${m / 60} h`} active={mins === m} onPress={() => setMins(m)} />)}</View>
      <Field label={$t("app.screens.Addons.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={120} placeholder={$t("app.screens.Addons.cab_from_airport_ka_01_1234", "Cab from airport · KA-01-1234")} />
      <Text style={T.tiny}>{$t("app.screens.Addons.who_should_know_up_to_5", "WHO SHOULD KNOW (UP TO 5)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>{(fr?.friends ?? []).map(f => <Chip key={f.id} label={f.name} active={w.includes(f.id)} onPress={() => setW(w.includes(f.id) ? w.filter(x => x !== f.id) : w.length < 5 ? [...w, f.id] : w)} />)}</View>
      {!fr ? <Wait err={frErr} retry={frLoad} /> : !fr.friends.length ? <Text style={T.small}>{$t("app.screens.Addons.add_friends_in_squad_first", "Add friends in Squad first.")}</Text> : null}
      <Btn title={$t("app.screens.Addons.start_safe_arrival", "Start Safe Arrival")} icon="clock" disabled={!w.length || busy} onPress={start} />
      {choose ? <Btn small kind="ghost" title={$t("app.screens.Addons.back", "Back")} onPress={() => setChoose(false)} style={{ marginTop: 8 }} /> : null}
      {choose ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Addons.safe_runs_on", "The one that is running goes on until the new one has started.")}</Text> : null}
    </Card>}
    {d?.watching.length ? <Section title={$t("app.screens.Addons.you_re_watching", "You’re watching")}><Card>{d.watching.map(s => <Ev key={s.id} motionKey="hush.r72_orbit_location_sharing_arrival_path_draw" kind="rise"><Row icon={s.status === 'alerted' ? 'flag' : 'clock'} tint={s.status === 'alerted' ? C.danger : C.violet}
      title={`${s.user?.name}${s.status === 'alerted' ? ' — overdue' : ''}`} sub={`Due ${when(s.dueAt)}${s.note ? ' · ' + s.note : ''}`} /></Ev>)}</Card></Section> : null}
  </Screen>{toast}</View>;
}

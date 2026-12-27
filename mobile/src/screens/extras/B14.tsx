// Add-on batch 14 (Hush) — Night Owl Mode · Group Roles · Shared Shopping List · Polls with Deadlines · Voice Note Notes · Chat Streak.
// Chat-bound screens take route.params.convId. Everything talks to /addons/b14/*; the server enforces every rule and the addons.hush.* switches (403 when off).
import { inkOn } from '../../lib/contrast';
import { sayWith } from '../../lib/sayWith';
import { many } from '../../lib/plural';
import { ListLoading, EmptyNote } from '../../components/ListStates';
import { vsp } from '../../theme/tokens';
import { t as $t, useSwitch } from '../../lib/config';
import { FlameCard } from '../../components/engines/FlameCard';
import { usePulled } from '../../lib/usePulled';
import React, { useCallback, useState } from 'react';
import { withVault } from '../../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Screen, Header, Card, Btn, Field, Chip, Tag, Bar, Toggle, useToast } from '../../components/UI';
import { Icon } from '../../components/Icon';
import { call } from '../../lib/api';
import { Ev } from '../../lib/motionEvent';
import { C, S, T } from '../../theme/tokens';
import { ago } from '../../lib/util';
import { useShown } from '../../chat/vault';
import { dateTime } from '../../lib/locale';

type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null, needConv = true): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) { setErr(needConv ? 'Open this from a chat' : 'Nothing to show'); return; } setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path, needConv]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text>{err === 'Open this from a chat' ? null : <Btn small kind="ghost" title={$t("app.screens.extras.B14.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} />}</Card>
  : <ListLoading style={{ marginTop: 30 }} />;
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: S.md }]}>{text}</Text>;
const useAct = (reload: () => void, show: (m: string, k?: 'ok' | 'err') => void) =>
  (method: string, path: string, body?: any, ok?: string) => call(method, path, body).then(r => { reload(); if (ok) show(ok); return r; }).catch(e => { show(e.message, 'err'); e.told = true; throw e; });
const quiet = (p: Promise<any>) => p.catch(() => undefined);
const pad = (n: number) => String(n).padStart(2, '0');
const hhmm = (m: number) => `${pad(Math.floor(m / 60))}:${pad(m % 60)}`;
const parseHM = (s: string) => { const m = s.trim().match(/^(\d{1,2}):(\d{2})$/); return m && +m[1] < 24 && +m[2] < 60 ? +m[1] * 60 + +m[2] : NaN; };
const clock = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const left = (t: number) => { const d = t - Date.now(); if (d <= 0) return 'closing…'; const h = Math.floor(d / 3600_000); return h >= 48 ? `${Math.floor(h / 24)} days left` : h >= 1 ? `${h} h left` : `${Math.max(1, Math.round(d / 60_000))} min left`; };
const tzNow = () => -new Date().getTimezoneOffset();

// ---------------- Night Owl Mode ----------------
type Digest = { held: number; since: number; until: number; messages: number; convs: { convId: string; title: string; group: boolean; count: number; last: number }[] };
type Owl = { set: boolean; enabled: boolean; startMin?: number; endMin?: number; active: boolean; windowStart?: number; windowEnd?: number; held: number; heldSince: number | null; lastDigest: Digest | null };
export function HushNightOwl({ navigation }: any) {
  const shown = useShown();
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Owl>('/addons/b14/night-owl', false); const act = useAct(reload, show);
  const [from, setFrom] = useState(''); const [to, setTo] = useState(''); const [enabled, setEnabled] = useState(true);
  const [seeded, setSeeded] = useState(false);
  if (d && !seeded) { setSeeded(true); setFrom(d.set ? hhmm(d.startMin!) : '23:00'); setTo(d.set ? hhmm(d.endMin!) : '07:00'); setEnabled(d.set ? d.enabled : true); }
  const save = () => { const s = parseHM(from), e = parseHM(to); if (isNaN(s) || isNaN(e)) return show('Use 24-hour times like 23:30', 'err');
    quiet(act('PUT', '/addons/b14/night-owl', { enabled, startMin: s, endMin: e, tzOffsetMin: tzNow() }, 'Quiet window saved')); };
  const dg = d?.lastDigest;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.night_owl_mode", "Night Owl Mode")} sub={$t("app.screens.extras.B14.messages_still_arrive_chat_alerts_wait_q", "Messages still arrive — chat alerts wait quietly and come back as one digest")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Ev motionKey="hush.r72_squad_moods_hoods_night_dimmer" kind="shimmer" when={d.active} trigger={d.active}><Card style={{ backgroundColor: d.active ? C.ink : C.violetSoft }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <Icon name="clock" size={22} color={d.active ? C.lime : C.violet} />
          <Text style={[T.h3, { flex: 1, color: d.active ? '#fff' : C.ink }]}>{!d.set ? 'No quiet window yet' : d.active ? 'Quiet window is on' : d.enabled ? 'Awake' : 'Paused'}</Text>
          {d.active ? <Tag label={`${d.held} HELD`} color={C.ink} bg={C.lime} /> : null}
        </View>
        {d.set ? <Text style={[T.small, { marginTop: 6, color: d.active ? '#ddd' : C.inkSoft }]}>
          {hhmm(d.startMin!)} – {hhmm(d.endMin!)}{d.active && d.windowEnd ? ` · digest at ${dateTime(new Date(d.windowEnd), { hour: '2-digit', minute: '2-digit' })}` : ''}</Text> : null}
      </Card></Ev>
      <Card style={{ marginTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}>
          <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B14.quiet_from", "Quiet from")} value={from} onChangeText={setFrom} placeholder="23:00" autoCapitalize="none" keyboardType="numbers-and-punctuation" maxLength={5} /></View>
          <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B14.until", "Until")} value={to} onChangeText={setTo} placeholder="07:00" autoCapitalize="none" keyboardType="numbers-and-punctuation" maxLength={5} /></View>
        </View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>
          {[['22:00', '06:00'], ['23:00', '07:00'], ['00:30', '08:00'], ['13:00', '14:00']].map(([a, b]) => <Chip key={a} label={`${a}–${b}`} active={from === a && to === b} onPress={() => { setFrom(a); setTo(b); }} />)}
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: S.md }}><Text style={[T.body, { flex: 1 }]}>{$t("app.screens.extras.B14.use_this_window", "Use this window")}</Text><Toggle value={enabled} onChange={setEnabled} label={$t("app.screens.extras.B14.use_this_window", "Use this window")} /></View>
        <Btn title={$t("app.screens.extras.B14.save_quiet_window", "Save quiet window")} icon="clock" disabled={!from.trim() || !to.trim()} onPress={save} />
        {d.set ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.remove_night_owl", "Remove Night Owl")} onPress={() => quiet(act('DELETE', '/addons/b14/night-owl', undefined, 'Removed').then(() => setSeeded(false)))} style={{ marginTop: 8 }} /> : null}
      </Card>
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B14.last_digest", "Last digest")}</Text>
      {!dg ? <Empty text="No digest yet — held alerts are summed up here after your window ends." /> : <Card style={{ marginTop: S.sm }}>
        <Text style={T.body}>{many(dg.held, $t('app.screens.extras.B14.n_held_1', '{n} alert held'), $t('app.screens.extras.B14.n_held', '{n} alerts held'))} · {many(dg.messages, $t('app.screens.extras.B14.n_messages_1', '{n} message'), $t('app.screens.extras.B14.n_messages', '{n} messages'))}</Text>
        <Text style={T.small}>{clock(dg.since)} → {clock(dg.until)}</Text>
        {dg.convs.filter(c => shown(c.convId)).map(c => <Pressable key={c.convId} onPress={() => navigation?.navigate?.('ChatRoom', { id: c.convId })} accessibilityRole="button"
          style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: vsp(8), borderTopWidth: 1, borderTopColor: C.line, marginTop: 8 }}>
          <Icon name={c.group ? 'users' : 'chat'} size={16} color={C.violet} />
          <Text style={[T.body, { flex: 1, marginLeft: 8 }]} numberOfLines={1}>{c.title}</Text><Tag label={String(c.count)} />
        </Pressable>)}
      </Card>}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Group Roles ----------------
type Roles = { convId: string; title: string; iAmAdmin: boolean; admin: U; labels: string[]; members: { user: U; role: string | null; isAdmin: boolean; me: boolean }[] };
const ROLE_IDEAS = ['Treasurer', 'Planner', 'Driver', 'DJ', 'Photographer', 'Chef'];
function HushGroupRolesScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Roles>(cid ? `/addons/b14/convs/${cid}/roles` : null);
  const act = useAct(reload, show); const [edit, setEdit] = useState<string | null>(null); const [label, setLabel] = useState('');
  const assign = (uid: string) => quiet(act('PUT', `/addons/b14/convs/${cid}/roles/${uid}`, { label: label.trim() }, 'Role given').then(() => { setEdit(null); setLabel(''); }));
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.group_roles", "Group Roles")} sub={$t("app.screens.extras.B14.who_does_what_in_this_group", "Who does what in this group")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }}><Text style={T.small}>{d.iAmAdmin ? 'You started this group, so you hand out roles.' : `Roles are given by the group admin, ${d.admin?.name ?? 'the creator'}.`}</Text></Card>
      {d.members.map(m => <Card key={m.user?.id} style={{ marginTop: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text style={[T.body, { flex: 1 }]}>{m.user?.name ?? 'Member'}{m.me ? ' (you)' : ''}</Text>
          {m.isAdmin ? <Tag label={$t("app.screens.extras.B14.admin", "ADMIN")} color={C.ink} bg={C.lime} /> : null}
          {m.role ? <Ev motionKey="hush.r72_squad_moods_hoods_role_badge_swap" kind="rise" trigger={m.role}><Tag label={m.role.toUpperCase()} /></Ev> : null}
        </View>
        {d.iAmAdmin && edit !== m.user?.id ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
          <Btn small kind="ghost" title={m.role ? 'Change role' : 'Give a role'} onPress={() => { setEdit(m.user!.id); setLabel(m.role ?? ''); }} />
          {m.role ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.remove", "Remove")} onPress={() => quiet(act('DELETE', `/addons/b14/convs/${cid}/roles/${m.user!.id}`, undefined, 'Role removed'))} /> : null}
        </View> : null}
        {!d.iAmAdmin && m.me && m.role ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.drop_my_role", "Drop my role")} onPress={() => quiet(act('DELETE', `/addons/b14/convs/${cid}/roles/${m.user!.id}`, undefined, 'Role dropped'))} style={{ marginTop: 8 }} /> : null}
        {edit === m.user?.id ? <View style={{ marginTop: 8 }}>
          <Field value={label} onChangeText={setLabel} maxLength={24} placeholder={$t("app.screens.extras.B14.treasurer", "Treasurer")} />
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{[...new Set([...d.labels, ...ROLE_IDEAS])].slice(0, 10).map(x => <Chip key={x} label={x} active={label === x} onPress={() => setLabel(x)} />)}</View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t("app.screens.extras.B14.save", "Save")} disabled={!label.trim()} onPress={() => assign(m.user!.id)} /><Btn small kind="ghost" title={$t("app.screens.extras.B14.cancel", "Cancel")} onPress={() => setEdit(null)} /></View>
        </View> : null}
      </Card>)}
    </>}
  </Screen>{toast}</View>;
}
export const HushGroupRoles = withVault('HushGroupRoles', HushGroupRolesScreen);

// ---------------- Shared Shopping List ----------------
type Item = { id: string; name: string; qty: number; unit: string; addedBy: U; mine: boolean; bought: boolean; boughtBy: U; boughtAt: number | null; at: number };
type Shop = { items: Item[]; toBuy: number; bought: number };
function HushShopListScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Shop>(cid ? `/addons/b14/convs/${cid}/shop` : null);
  const act = useAct(reload, show); const [name, setName] = useState(''); const [qty, setQty] = useState('1'); const [unit, setUnit] = useState('');
  const add = () => { const q = parseInt(qty, 10); if (!(q >= 1 && q <= 999)) return show('Quantity is 1–999', 'err');
    quiet(act('POST', `/addons/b14/convs/${cid}/shop`, { name: name.trim(), qty: q, unit: unit.trim() }).then(() => { setName(''); setQty('1'); setUnit(''); })); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.shared_shopping_list", "Shared Shopping List")} sub={$t("app.screens.extras.B14.one_list_for_the_whole_chat_tick_it_when", "One list for the whole chat — tick it when you buy it")} />
    <Card>
      <Field label={$t("app.screens.extras.B14.item", "Item")} value={name} onChangeText={setName} maxLength={60} placeholder={$t("app.screens.extras.B14.milk", "Milk")} />
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.md }}>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B14.qty", "Qty")} value={qty} onChangeText={t => setQty(t.replace(/\D/g, '').slice(0, 3))} keyboardType="number-pad" placeholder="1" /></View>
        <View style={{ flex: 1 }}><Field label={$t("app.screens.extras.B14.unit_optional", "Unit (optional)")} value={unit} onChangeText={setUnit} maxLength={12} placeholder={$t("app.screens.extras.B14.l_kg_packs", "L / kg / packs")} /></View>
      </View>
      <Btn title={$t("app.screens.extras.B14.add_to_list", "Add to list")} icon="plus" disabled={!name.trim()} onPress={add} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: S.lg }}>
        <Text style={[T.h3, { flex: 1 }]}>{d.toBuy} {$t("app.screens.extras.B14.to_buy", "to buy ·")} {d.bought} {$t("app.screens.extras.B14.bought", "bought")}</Text>
        {d.bought ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.clear_bought", "Clear bought")} onPress={() => quiet(act('POST', `/addons/b14/convs/${cid}/shop/clear`, undefined, 'Cleared'))} /> : null}
      </View>
      {d.items.map(i => <Card key={i.id} style={{ marginTop: S.sm, opacity: i.bought ? 0.6 : 1 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <Pressable hitSlop={{ top: 8, bottom: 8, left: 4, right: 4 }} accessibilityRole="checkbox" accessibilityState={{ checked: i.bought }} aria-checked={i.bought} accessibilityLabel={`${i.name} bought`}
            onPress={() => quiet(act('PATCH', `/addons/b14/shop/${i.id}`, { bought: !i.bought }))}
            style={{ width: 28, height: 28, borderRadius: 8, borderWidth: 2, borderColor: C.violet, backgroundColor: i.bought ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>
            <Ev motionKey="hush.r72_hush_messages_item_check_strike" kind="pop" trigger={i.bought}>{i.bought ? <Icon name="check" size={16} color={inkOn(C.violet)} /> : <View />}</Ev>
          </Pressable>
          <View style={{ flex: 1 }}>
            <Text style={[T.body, i.bought && { textDecorationLine: 'line-through' }]}>{i.name} · {i.qty}{i.unit ? ` ${i.unit}` : ''}</Text>
            <Text style={T.tiny}>{i.bought ? `Bought by ${i.boughtBy?.name ?? 'someone'}${i.boughtAt ? ` · ${ago(i.boughtAt)}` : ''}` : `Added by ${i.addedBy?.name ?? 'someone'}`}</Text>
          </View>
          {!i.bought ? <>
            <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t("app.screens.extras.B14.less", "Less")} onPress={() => i.qty > 1 && quiet(act('PATCH', `/addons/b14/shop/${i.id}`, { qty: i.qty - 1 }))} style={{ padding: vsp(6) }}><Text style={T.h3}>−</Text></Pressable>
            <Pressable hitSlop={{ top: 8, bottom: 8, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t("app.screens.extras.B14.more", "More")} onPress={() => i.qty < 999 && quiet(act('PATCH', `/addons/b14/shop/${i.id}`, { qty: i.qty + 1 }))} style={{ padding: vsp(6) }}><Icon name="plus" size={16} color={C.ink} /></Pressable>
          </> : null}
          {i.mine ? <Pressable hitSlop={{ top: 8, bottom: 8, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t("app.screens.extras.B14.remove_item", "Remove item")} onPress={() => quiet(act('DELETE', `/addons/b14/shop/${i.id}`, undefined, 'Removed'))} style={{ padding: vsp(6) }}><Icon name="trash" size={16} color={C.inkSoft} /></Pressable> : null}
        </View>
      </Card>)}
      {!d.items.length ? <Empty text="The list is empty. Add the first thing you need." /> : null}
    </>}
  </Screen>{toast}</View>;
}
export const HushShopList = withVault('HushShopList', HushShopListScreen);

// ---------------- Polls with Deadlines ----------------
type DPoll = { id: string; question: string; createdBy: U; mine: boolean; closesAt: number; closed: boolean; myVote: number | null; voters: number;
  result: { counts: number[]; total: number; winners: number[]; line: string; closedAt: number } | null; options: { i: number; text: string; votes: number }[] };
const SPANS: [string, number][] = [['1 hour', 3600_000], ['6 hours', 6 * 3600_000], ['1 day', 86_400_000], ['3 days', 3 * 86_400_000], ['1 week', 7 * 86_400_000]];
function HushDeadlinePollsScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<DPoll[]>(cid ? `/addons/b14/convs/${cid}/polls` : null);
  const act = useAct(reload, show); const [q, setQ] = useState(''); const [opts, setOpts] = useState(['', '']); const [span, setSpan] = useState(86_400_000);
  const make = () => quiet(act('POST', `/addons/b14/convs/${cid}/polls`, { question: q.trim(), options: opts.map(o => o.trim()).filter(Boolean), closesAt: Date.now() + span }, 'Poll posted')
    .then(() => { setQ(''); setOpts(['', '']); }));
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.polls_with_deadlines", "Polls with Deadlines")} sub={$t("app.screens.extras.B14.closes_on_its_own_and_drops_the_result_i", "Closes on its own and drops the result into the chat")} />
    <Card>
      <Field label={$t("app.screens.extras.B14.question", "Question")} value={q} onChangeText={setQ} maxLength={140} placeholder={$t("app.screens.extras.B14.where_should_we_eat_on_saturday", "Where should we eat on Saturday?")} />
      {opts.map((o, i) => <Field key={i} label={`Option ${i + 1}`} value={o} maxLength={60} onChangeText={t => setOpts(opts.map((x, j) => j === i ? t : x))} placeholder={i ? 'Another choice' : 'First choice'} />)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        {opts.length < 10 ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.add_option", "Add option")} onPress={() => setOpts([...opts, ''])} /> : null}
        {opts.length > 2 ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.remove_last", "Remove last")} onPress={() => setOpts(opts.slice(0, -1))} /> : null}
      </View>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.screens.extras.B14.closes_in", "CLOSES IN")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{SPANS.map(([l, v]) => <Chip key={l} label={l} active={span === v} onPress={() => setSpan(v)} />)}</View>
      <Btn title={$t("app.screens.extras.B14.post_poll", "Post poll")} icon="chart" disabled={!q.trim() || opts.filter(o => o.trim()).length < 2} onPress={make} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.map(p => <Card key={p.id} style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <Text style={[T.h3, { flex: 1 }]}>{p.question}</Text>
        <Ev motionKey="hush.r72_hush_messages_deadline_bar_drain" kind="rise" when={!p.closed} trigger={p.closed ? 'closed' : left(p.closesAt)}><Tag label={p.closed ? 'CLOSED' : left(p.closesAt).toUpperCase()} color={p.closed ? C.inkSoft : C.violet} /></Ev>
      </View>
      <Text style={[T.small, { marginTop: 2 }]}>{sayWith($t('app.screens.extras.B14.by', "by {x}"), p.createdBy?.name ?? 'someone')} · {p.voters} {$t("app.screens.extras.B14.voted", "voted ·")} {p.closed ? 'closed' : 'closes'} {clock(p.closed && p.result ? p.result.closedAt : p.closesAt)}</Text>
      {p.options.map(o => { const pct = p.voters ? Math.round(100 * o.votes / p.voters) : 0; const won = p.closed && p.result?.winners.includes(o.i);
        return <Pressable key={o.i} disabled={p.closed} onPress={() => quiet(act('POST', `/addons/b14/polls/${p.id}/vote`, { option: o.i }))} accessibilityRole="button" style={{ marginTop: 10 }}>
          <View style={{ flexDirection: 'row', marginBottom: 4 }}>
            <Text style={[T.body, { flex: 1, fontWeight: p.myVote === o.i || won ? '800' : '500' }]}>{won ? '★ ' : ''}{o.text}{p.myVote === o.i ? '  (your vote)' : ''}</Text>
            <Text style={T.small}>{o.votes}</Text>
          </View>
          <Bar pct={pct} color={won ? C.money : C.violet} />
        </Pressable>; })}
      <Ev motionKey="hush.vote_results" kind="pop" when={p.closed} trigger={p.closed}>{p.closed && p.result ? <Text style={[T.small, { marginTop: 10 }]}>{$t("app.screens.extras.B14.result", "Result:")} {p.result.line}</Text> : null}</Ev>
      {p.mine && !p.closed ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.close_now", "Close now")} onPress={() => quiet(act('POST', `/addons/b14/polls/${p.id}/close`, undefined, 'Closed — result posted'))} style={{ marginTop: 10 }} /> : null}
    </Card>)}
    {d && !d.length ? <Empty text="No polls in this chat yet." /> : null}
  </Screen>{toast}</View>;
}
export const HushDeadlinePolls = withVault('HushDeadlinePolls', HushDeadlinePollsScreen);

// ---------------- Voice Note Notes ----------------
type VNote = { msgId: string; from: U; mine: boolean; at: number; durationSec: number | null; note: { text: string; at: number } | null };
function HushVoiceNoteNotesScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<VNote[]>(cid ? `/addons/b14/convs/${cid}/voice-notes` : null);
  const act = useAct(reload, show); const [edit, setEdit] = useState<string | null>(null); const [text, setText] = useState('');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.voice_note_notes", "Voice Note Notes")} sub={$t("app.screens.extras.B14.add_a_written_summary_to_your_own_voice_", "Add a written summary to your own voice notes — everyone here can read it")} />
    {!d ? <Wait err={err} retry={reload} /> : d.map(v => <Ev key={v.msgId} motionKey="hush.r72_hush_messages_note_attach_fold" kind="rise"><Card style={{ marginTop: S.sm }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <Icon name="mic" size={18} color={C.violet} />
        <Text style={[T.body, { flex: 1 }]}>{v.mine ? 'You' : v.from?.name ?? 'Someone'}{v.durationSec ? ` · ${Math.round(v.durationSec)}s` : ''}</Text>
        <Text style={T.tiny}>{ago(v.at)}</Text>
      </View>
      {edit === v.msgId ? <View style={{ marginTop: 8 }}>
        <Field value={text} onChangeText={setText} maxLength={1000} multiline placeholder={$t("app.screens.extras.B14.what_this_voice_note_says_in_a_line_or_t", "What this voice note says, in a line or two")} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          <Btn small title={$t("app.screens.extras.B14.save_note", "Save note")} disabled={!text.trim()} onPress={() => quiet(act('PUT', `/addons/b14/messages/${v.msgId}/voice-note`, { text: text.trim() }, 'Note saved').then(() => setEdit(null)))} />
          <Btn small kind="ghost" title={$t("app.screens.extras.B14.cancel", "Cancel")} onPress={() => setEdit(null)} />
        </View>
      </View> : <>
        {v.note ? <Text style={[T.body, { marginTop: 8, color: C.inkSoft }]}>“{v.note.text}”</Text> : <Text style={[T.small, { marginTop: 8 }]}>{v.mine ? 'No note yet.' : 'No note from the sender.'}</Text>}
        {v.mine ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
          <Btn small kind="ghost" title={v.note ? 'Edit note' : 'Add note'} onPress={() => { setEdit(v.msgId); setText(v.note?.text ?? ''); }} />
          {v.note ? <Btn small kind="ghost" title={$t("app.screens.extras.B14.remove", "Remove")} onPress={() => quiet(act('DELETE', `/addons/b14/messages/${v.msgId}/voice-note`, undefined, 'Note removed'))} /> : null}
        </View> : null}
      </>}
    </Card></Ev>)}
    {d && !d.length ? <Empty text="No voice notes in this chat yet." /> : null}
  </Screen>{toast}</View>;
}
export const HushVoiceNoteNotes = withVault('HushVoiceNoteNotes', HushVoiceNoteNotesScreen);

// ---------------- Chat Streak ----------------
type Streak = { convId: string; with: U; current: number; best: number; bestEnd: string | null; todayDone: boolean; iSentToday: boolean; theySentToday: boolean; atRisk: boolean; days: { day: string; state: 'both' | 'me' | 'them' | 'none' | 'frozen' }[]; frozen?: boolean; endsAt?: number; freeze?: { day: string | null; keeps: number; left: number; most: number } };
type StreakRow = { convId: string; with: U; current: number; best: number; todayDone: boolean; atRisk: boolean };
const DOT: Record<string, string> = { both: C.violet, me: '#A99BFF', them: '#A99BFF', frozen: '#7FC8EA', none: C.line };
function HushChatStreakScreen({ route, navigation }: any) {
  const cid = route?.params?.convId; const tz = tzNow();
  const [d, err, reload] = useLoad<Streak>(cid ? `/addons/b14/convs/${cid}/streak?tz=${tz}` : null);
  const [all, allErr, reloadAll] = useLoad<StreakRow[]>(`/addons/b14/streaks?tz=${tz}`, false);
  const flame = useSwitch('flamePage'); const [busy, setBusy] = useState(false), [no, setNo] = useState<string | null>(null);
  const freeze = async () => { if (busy) return; setBusy(true); setNo(null); try { await call('POST', `/conv/${cid}/flame/freeze?tz=${tz}`); reload(); reloadAll(); } catch (e: any) { setNo(e?.message ?? null); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B14.chat_streak", "Chatflame")} sub={$t("app.screens.extras.B14.days_in_a_row_you_both_sent_at_least_one", "Days in a row you both sent at least one message")} />
    {cid ? (!d ? <Wait err={err} retry={reload} /> : <>
      {flame && d.freeze ? <><FlameCard d={d} busy={busy} onFreeze={freeze} onWrite={() => navigation.navigate('ChatRoom', { id: cid })} />{no ? <Text style={[T.small, { color: C.danger, marginTop: 6 }]} accessibilityLiveRegion="polite">{no}</Text> : null}</> : <Card style={{ alignItems: 'center', backgroundColor: d.atRisk ? C.pinkSoft : C.violetSoft }}>
        <Icon name="flame" size={40} color={d.current ? C.violet : C.inkSoft} />
        <Text style={T.h1}>{d.current}</Text>
        <Text style={T.small}>{sayWith($t('app.screens.extras.B14.day_streak_with', "day flame with {x}"), d.with?.name ?? 'them')} · best {d.best}</Text>
        <View style={{ marginTop: 8 }}><Tag label={d.todayDone ? 'TODAY COUNTED' : d.atRisk ? (d.iSentToday ? `WAITING ON ${(d.with?.name ?? 'THEM').toUpperCase()}` : 'SEND A MESSAGE TODAY') : 'START ONE TODAY'} color={d.todayDone ? C.money : C.violet} /></View>
      </Card>}
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B14.last_14_days", "Last 14 days")}</Text>
      <Card style={{ marginTop: S.sm }}>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
          {d.days.map((x, i) => <View key={x.day} style={{ alignItems: 'center', width: 36 }}>
            <Ev motionKey="hush.r72_squad_moods_hoods_streak_day_dot" kind="rise" when={i === d.days.length - 1} trigger={x.state}><View style={{ width: 24, height: 24, borderRadius: 12, backgroundColor: DOT[x.state], borderWidth: x.state === 'me' || x.state === 'them' ? 2 : 0, borderColor: C.violet }} /></Ev>
            <Text style={T.tiny}>{x.day.slice(8)}</Text></View>)}
        </View>
        <Text style={[T.tiny, { marginTop: 8 }]}>{$t("app.screens.extras.B14.filled_you_both_wrote_ring_only_one_of_y", "Filled: you both wrote · ring: only one of you")}{flame ? ` · ${$t("app.screens.extras.B14.blue_frozen", "blue: a freeze pass")}` : ''}</Text>
      </Card>
    </>) : null}
    <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B14.all_your_streaks", "All your flames")}</Text>
    {!all ? <Wait err={allErr} retry={reloadAll} /> : all.map(s => <Card key={s.convId} style={{ marginTop: S.sm }} onPress={() => navigation?.setParams?.({ convId: s.convId })}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <Icon name="flame" size={18} color={s.current ? C.violet : C.inkSoft} />
        <Text style={[T.body, { flex: 1 }]}>{s.with?.name ?? 'Chat'}</Text>
        <Text style={T.small}>{s.current} {$t("app.screens.extras.B14.now_best", "now · best")} {s.best}</Text>
        {s.atRisk ? <Tag label={$t("app.screens.extras.B14.at_risk", "AT RISK")} color={C.pink} bg={C.pinkSoft} /> : null}
      </View>
    </Card>)}
    {all && !all.length ? <Empty text="No flames yet — chat two days in a row to start one." /> : null}
  </Screen></View>;
}
export const HushChatStreak = withVault('HushChatStreak', HushChatStreakScreen);

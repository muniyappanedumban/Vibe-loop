import { noGreen } from '../../theme/skylineTheme';
// Add-on batch 15 (Hush) — Expense Cards · House Rules · Place Note Drop · Countdown Together · Wake-up Buddy · Gratitude Round.
// Every screen talks to /addons/b15/* — the server enforces each addons.hush.* switch, membership, friendship and every rule.
import { Ev } from '../../lib/motionEvent';
import { t as $t, useConfig } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useCallback, useEffect, useState } from 'react';
import { withVault } from '../../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import * as Clipboard from 'expo-clipboard';
import { Screen, Header, Card, Btn, Field, Chip, Tag, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { C, S, T } from '../../theme/tokens';
import { ago } from '../../lib/util';
import { parseWhen } from '../../lib/whenField';
import type { AddonEntry } from './B2';

type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null, needConv = true): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) { setErr(needConv ? 'Open this from a chat' : 'Nothing to load'); return; } setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path, needConv]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B15.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: S.md }]}>{text}</Text>;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const clock = (t: number) => new Date(t).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' });
// "2026-11-20 18:30" (or "2026-11-20") → epoch ms; NaN when malformed
// "6:30" / "06:30" → the next time that clock time comes round (today or tomorrow); NaN when malformed
const nextClock = (s: string) => { const m = s.trim().match(/^(\d{1,2}):(\d{2})$/); if (!m || +m[1] > 23 || +m[2] > 59) return NaN;
  const d = new Date(); d.setHours(+m[1], +m[2], 0, 0); if (d.getTime() <= Date.now() + 60_000) d.setDate(d.getDate() + 1); return d.getTime(); };
function useAct(reload: () => void, show: (m: string, k?: 'ok' | 'err') => void) {
  const [busy, setBusy] = useState(false);
  const act = (method: string, path: string, body?: any, ok?: string) => { setBusy(true);
    return call(method, path, body).then(r => { reload(); if (ok) show(ok); return r; }).catch(e => { show(e.message, 'err'); throw e; }).finally(() => setBusy(false)); };
  return { busy, act: (m: string, p: string, b?: any, ok?: string) => act(m, p, b, ok).catch(() => undefined) };
}

// ---------------- Expense Cards ----------------
type PayCard = { id: string; name: string; upi: string; note: string; owner: U; mine: boolean; at: number; sharedAt?: number; settled?: { by: U; at: number } };
function ExpenseCardsScreen({ route, navigation }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [mine, errM, reloadM] = useLoad<{ cards: PayCard[]; max: number }>('/addons/b15/cards', false);
  const [shared, errS, reloadS] = useLoad<PayCard[]>(cid ? `/addons/b15/convs/${cid}/cards` : null);
  const reload = () => { reloadM(); if (cid) reloadS(); }; const { busy, act } = useAct(reload, show);
  const [name, setName] = useState(''); const [upi, setUpi] = useState(''); const [note, setNote] = useState(''); const [edit, setEdit] = useState<string | null>(null);
  const save = () => (edit ? act('PATCH', `/addons/b15/cards/${edit}`, { name: name.trim(), upi: upi.trim(), note: note.trim() }, 'Card updated')
    : act('POST', '/addons/b15/cards', { name: name.trim(), upi: upi.trim(), note: note.trim() }, 'Card saved')).then(r => { if (r) { setName(''); setUpi(''); setNote(''); setEdit(null); } });
  const copy = (c: PayCard) => Clipboard.setStringAsync(c.upi).then(() => show(`Copied ${c.upi}`));
  const sharedIds = new Set((shared ?? []).map(s => s.id));
  const settledOn = useConfig(x => (x.cfg.features as any).expenseSettled === true);   // R72 (OFF): a hand-made mark both people see; no money, no balance
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.expense_cards", "Expense Cards")} sub={$t("app.screens.extras.B15.payee_cards_your_chat_can_copy_in_one_ta", "Payee cards your chat can copy in one tap — no money moves here")} />
    {cid ? <>
      <Text style={[T.h3, { marginBottom: S.sm }]}>{$t("app.screens.extras.B15.in_this_chat", "In this chat")}</Text>
      {!shared ? <Wait err={errS} retry={reloadS} /> : !shared.length ? <Empty text="No cards shared here yet. Share one of yours below." /> : shared.map(c => <Card key={c.id} style={{ marginBottom: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <View style={{ flex: 1 }}><Text style={T.h3}>{c.name}</Text><Text style={[T.body, { marginTop: 2 }]} selectable>{c.upi}</Text>
            <Text style={[T.small, { marginTop: 2 }]}>{c.note ? `${c.note} · ` : ''}{c.mine ? 'your card' : `from ${c.owner?.name ?? 'a member'}`}</Text></View>
          <Btn small kind="ink" icon="copy" title={$t("app.screens.extras.B15.copy", "Copy")} onPress={() => copy(c)} />
        </View>
        {!c.mine ? <><Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.extras.B15.check_before_paying", "Check with the person before you pay. VibeLoop doesn’t check UPI IDs.")}</Text><Btn small kind="ghost" icon="flag" title={$t("app.screens.extras.B15.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'paycard', id: c.id } })} style={{ marginTop: 8 }} /></> : null}
        {settledOn ? (c.settled ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>
          <Ev motionKey="hush.r72_squad_moods_hoods_settle_up_stamp" kind="pop" trigger={c.settled.at}><Tag label={$t("app.screens.extras.B15.settled", "SETTLED")} color={noGreen("#0D795C")} /></Ev>
          <Text style={[T.small, { flex: 1 }]}>{c.settled.by?.name ?? 'Someone'} · {ago(c.settled.at)}</Text>
          <Btn small kind="ghost" title={$t("app.screens.extras.B15.undo", "Undo")} disabled={busy} onPress={() => act('POST', `/addons/b15/convs/${cid}/cards/${c.id}/settled`, { settled: false }, 'Mark taken back')} /></View>
          : <Btn small kind="ghost" icon="check" title={$t("app.screens.extras.B15.mark_settled", "Mark as settled")} disabled={busy} onPress={() => act('POST', `/addons/b15/convs/${cid}/cards/${c.id}/settled`, { settled: true }, 'Marked as settled')} style={{ marginTop: 8 }} />) : null}
        {c.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B15.stop_sharing_here", "Stop sharing here")} disabled={busy} onPress={() => act('DELETE', `/addons/b15/convs/${cid}/cards/${c.id}`, undefined, 'Unshared')} style={{ marginTop: 8 }} /> : null}
      </Card>)}
    </> : null}
    <Card style={{ marginTop: S.lg }}>
      <Text style={T.h3}>{edit ? 'Edit card' : 'New card'}</Text>
      <Field label={$t("app.screens.extras.B15.payee_name", "Payee name")} value={name} onChangeText={setName} maxLength={60} placeholder={$t("app.screens.extras.B15.name_on_the_account", "Name on the account")} />
      <Field label={$t("app.screens.extras.B15.upi_id", "UPI ID")} value={upi} onChangeText={setUpi} maxLength={80} placeholder={$t("app.screens.extras.B15.name_bank", "name@bank")} autoCapitalize="none" autoCorrect={false} />
      <Field label={$t("app.screens.extras.B15.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={80} placeholder={$t("app.screens.extras.B15.rent_groceries", "Rent · groceries")} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Btn title={edit ? 'Save changes' : 'Save card'} icon="wallet" disabled={busy || !name.trim() || !upi.includes('@')} onPress={save} />
        {edit ? <Btn kind="ghost" title={$t("app.screens.extras.B15.cancel", "Cancel")} onPress={() => { setEdit(null); setName(''); setUpi(''); setNote(''); }} /> : null}
      </View>
    </Card>
    <Text style={[T.h3, { marginTop: S.lg, marginBottom: S.sm }]}>{$t("app.screens.extras.B15.my_cards", "My cards")}{mine ? ` · ${mine.cards.length}/${mine.max}` : ''}</Text>
    {!mine ? <Wait err={errM} retry={reloadM} /> : !mine.cards.length ? <Empty text="You haven't saved any payee cards yet." /> : mine.cards.map(c => <Card key={c.id} style={{ marginBottom: S.sm }}>
      <Text style={T.h3}>{c.name}</Text><Text style={[T.body, { marginTop: 2 }]}>{c.upi}</Text>{c.note ? <Text style={T.small}>{c.note}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
        {cid ? <Btn small title={sharedIds.has(c.id) ? 'Shared here' : 'Share in chat'} icon="send" disabled={busy || sharedIds.has(c.id)}
          onPress={() => act('POST', `/addons/b15/convs/${cid}/cards`, { cardId: c.id }, 'Shared in chat')} /> : null}
        <Btn small kind="ghost" title={$t("app.screens.extras.B15.edit", "Edit")} onPress={() => { setEdit(c.id); setName(c.name); setUpi(c.upi); setNote(c.note); }} />
        <Btn small kind="danger" title={$t("app.screens.extras.B15.delete", "Delete")} disabled={busy} onPress={() => act('DELETE', `/addons/b15/cards/${c.id}`, undefined, 'Card deleted')} />
      </View>
    </Card>)}
  </Screen>{toast}</View>;
}
export const ExpenseCards = withVault('ExpenseCards', ExpenseCardsScreen);

// ---------------- House Rules ----------------
type Rules = { rules: string[]; version: number; updatedBy: U; updatedAt: number | null; isKeeper: boolean; keepers: U[]; acked: boolean; acknowledged: U[]; pending: U[]; members: { user: U; keeper: boolean }[] };
function HouseRulesScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Rules>(cid ? `/addons/b15/convs/${cid}/rules` : null);
  const { busy, act } = useAct(reload, show); const [draft, setDraft] = useState<string | null>(null);
  const list = (draft ?? '').split('\n').map(s => s.trim()).filter(Boolean);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.house_rules", "House Rules")} sub={$t("app.screens.extras.B15.what_this_group_agrees_on_and_who_s_read", "What this group agrees on — and who's read it")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        {d.version ? <>
          {d.rules.map((r, i) => <Text key={i} style={[T.body, { marginTop: i ? 8 : 0 }]}>{i + 1}. {r}</Text>)}
          <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.extras.B15.version", "Version")} {d.version}{d.updatedBy ? ` · by ${d.updatedBy.name}` : ''}{d.updatedAt ? ` · ${ago(d.updatedAt)}` : ''}</Text>
          {d.acked ? <Ev motionKey="hush.r72_squad_moods_hoods_rule_agree_tick" kind="rise" trigger={d.version} style={{ marginTop: 10, alignSelf: 'flex-start' }}><Tag label={$t("app.screens.extras.B15.you_ve_acknowledged", "YOU'VE ACKNOWLEDGED")} color={noGreen("#0D795C")} /></Ev>
            : <Btn title={$t("app.screens.extras.B15.got_it_i_agree", "Got it — I agree")} icon="check" disabled={busy} onPress={() => act('POST', `/addons/b15/convs/${cid}/rules/ack`, undefined, 'Acknowledged')} style={{ marginTop: 10 }} />}
        </> : <Text style={T.body}>{d.isKeeper ? 'No rules yet. Write the first few below.' : 'No rules yet — a rule-keeper can add them.'}</Text>}
      </Card>
      {d.version ? <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{$t("app.screens.extras.B15.acknowledged", "Acknowledged ·")} {d.acknowledged.length}/{d.members.length}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{d.acknowledged.map(x => x?.name).join(', ') || 'No one yet'}</Text>
        {d.pending.length ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.extras.B15.waiting_on", "Waiting on:")} {d.pending.map(x => x?.name).join(', ')}</Text> : null}
      </Card> : null}
      {d.isKeeper ? <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{$t("app.screens.extras.B15.edit_rules", "Edit rules")}</Text>
        <Field label={$t("app.screens.extras.B15.one_rule_per_line", "One rule per line")} value={draft ?? d.rules.join('\n')} onChangeText={setDraft} multiline placeholder={'Be kind\nNo forwards before 9am\nPlans locked by Thursday'} />
        <Btn title={$t("app.screens.extras.B15.publish_rules", "Publish rules")} icon="book" disabled={busy || !(draft !== null ? list.length : 0)}
          onPress={() => act('PUT', `/addons/b15/convs/${cid}/rules`, { rules: list }, 'Rules published — everyone will be asked to acknowledge').then(r => { if (r) setDraft(null); })} />
        <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B15.rule_keepers", "Rule-keepers")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
          {d.members.map(m => <Chip key={m.user?.id} label={m.user?.name ?? 'Member'} active={m.keeper} icon={m.keeper ? 'shield' : undefined}
            onPress={() => !busy && m.user && act('POST', `/addons/b15/convs/${cid}/rules/keepers`, { userId: m.user.id, keeper: !m.keeper }, m.keeper ? 'Removed as rule-keeper' : 'Added as rule-keeper')} />)}
        </View>
      </Card> : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.extras.B15.rule_keepers_2", "Rule-keepers:")} {d.keepers.map(k => k?.name).join(', ')}</Text>}
    </>}
  </Screen>{toast}</View>;
}
export const HouseRules = withVault('HouseRules', HouseRulesScreen);

// ---------------- Place Note Drop ----------------
type PlaceNote = { id: string; place: string; note: string; untilAt: number; at: number; user: U; mine: boolean; minutesLeft: number };
const SPANS = [30, 60, 120, 240, 480, 720];
function PlaceNoteDropScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ notes: PlaceNote[]; maxHours: number }>(cid ? `/addons/b15/convs/${cid}/place-notes` : null);
  const { busy, act } = useAct(reload, show); const [place, setPlace] = useState(''); const [note, setNote] = useState(''); const [mins, setMins] = useState(60);
  const left = (m: number) => m >= 60 ? `${Math.floor(m / 60)}h ${m % 60 ? `${m % 60}m` : ''}`.trim() : `${m}m`;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.place_note_drop", "Place Note Drop")} sub={$t("app.screens.extras.B15.say_where_you_are_for_a_while_no_maps_it", "Say where you are for a while — no maps, it disappears on its own")} />
    <Card>
      <Field label={$t("app.screens.extras.B15.where", "Where")} value={place} onChangeText={setPlace} maxLength={80} placeholder={$t("app.screens.extras.B15.third_wave_cafe_indiranagar", "Third Wave Cafe, Indiranagar")} />
      <Field label={$t("app.screens.extras.B15.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={140} placeholder={$t("app.screens.extras.B15.come_say_hi_window_seat", "Come say hi, window seat")} />
      <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.extras.B15.stays_up_for", "Stays up for")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>
        {SPANS.filter(s => !d || s <= d.maxHours * 60).map(s => <Chip key={s} label={left(s)} active={mins === s} onPress={() => setMins(s)} />)}
      </View>
      <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.extras.B15.until_about", "Until about")} {clock(Date.now() + mins * 60_000)}</Text>
      <Btn title={$t("app.screens.extras.B15.drop_note", "Drop note")} icon="pin" disabled={busy || !place.trim() || !cid} onPress={() => act('POST', `/addons/b15/convs/${cid}/place-notes`, { place: place.trim(), note: note.trim(), minutes: mins }, 'Note dropped').then(r => { if (r) { setPlace(''); setNote(''); } })} />
    </Card>
    <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B15.right_now", "Right now")}</Text>
    {!d ? <Wait err={err} retry={reload} /> : !d.notes.length ? <Empty text="No one has dropped a note. Out somewhere? Let the chat know." /> : d.notes.map(n => <Ev key={n.id} motionKey="hush.r72_orbit_location_sharing_place_note_pin" kind="pop"><Card style={{ marginTop: S.sm }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{n.place}</Text><Tag label={`UNTIL ${clock(n.untilAt)}`} /></View>
      {n.note ? <Text style={[T.body, { marginTop: 4 }]}>{n.note}</Text> : null}
      <Text style={[T.small, { marginTop: 4 }]}>{n.mine ? 'You' : n.user?.name} · {left(n.minutesLeft)} {$t("app.screens.extras.B15.left", "left")}</Text>
      {n.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B15.take_it_down", "Take it down")} disabled={busy} onPress={() => act('DELETE', `/addons/b15/place-notes/${n.id}`, undefined, 'Note removed')} style={{ marginTop: 8 }} /> : null}
    </Card></Ev>)}
  </Screen>{toast}</View>;
}
export const PlaceNoteDrop = withVault('PlaceNoteDrop', PlaceNoteDropScreen);

// ---------------- Countdown Together ----------------
type Countdown = { id: string; title: string; targetAt: number; done: boolean; createdBy: U; mine: boolean; myReaction: string | null; reactions: { emoji: string; count: number }[]; at: number };
const span = (ms: number) => { if (ms <= 0) return 'It’s time!'; const s = Math.floor(ms / 1000); const dd = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60), ss = s % 60;
  return dd ? `${dd}d ${h}h ${m}m` : `${h}h ${m}m ${ss}s`; };
function CountdownTogetherScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ countdowns: Countdown[]; emoji: string[] }>(cid ? `/addons/b15/convs/${cid}/countdowns` : null);
  const { busy, act } = useAct(reload, show); const [title, setTitle] = useState(''); const [at, setAt] = useState(''); const [tick, setTick] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setTick(Date.now()), 1000); return () => clearInterval(t); }, []);
  const add = () => { const t = parseWhen(at, 0); if (isNaN(t)) return show('Use the format 31-12-2026 23:59', 'err');
    act('POST', `/addons/b15/convs/${cid}/countdowns`, { title: title.trim(), targetAt: t }, 'Countdown started').then(r => { if (r) { setTitle(''); setAt(''); } }); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.countdown_together", "Countdown Together")} sub={$t("app.screens.extras.B15.count_down_as_a_chat_everyone_gets_a_pin", "Count down as a chat — everyone gets a ping at zero")} />
    <Card>
      <Field label={$t("app.screens.extras.B15.counting_down_to", "Counting down to")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B15.goa_trip", "Goa trip")} />
      <Field label={$t("app.screens.extras.B15.when_dd_mm_yyyy_hh_mm", "When (DD-MM-YYYY HH:MM)")} value={at} onChangeText={setAt} placeholder="31-12-2026 23:59" autoCapitalize="none" />
      <Btn title={$t("app.screens.extras.B15.start_countdown", "Start countdown")} icon="clock" disabled={busy || !title.trim() || !at.trim() || !cid} onPress={add} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : !d.countdowns.length ? <Empty text="No countdowns yet. Something exciting coming up?" /> : d.countdowns.map(x => { const left = x.targetAt - tick;
      return <Card key={x.id} style={{ marginTop: S.md }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{x.title}</Text>{left <= 0 ? <Tag label={$t("app.screens.extras.B15.zero", "ZERO!")} color={C.pink} /> : null}</View>
        <Ev motionKey="hush.r72_squad_moods_hoods_shared_countdown_flip" kind="pop" trigger={left > 0 ? Math.floor(left / 60_000) : 0}><Text style={[T.h1, { marginTop: 6 }]}>{span(left)}</Text></Ev>
        <Text style={[T.small, { marginTop: 2 }]}>{when(x.targetAt)} · by {x.mine ? 'you' : x.createdBy?.name}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
          {d.emoji.map(e => { const n = x.reactions.find(r => r.emoji === e)?.count ?? 0;
            return <Pressable accessibilityRole="button" key={e} disabled={busy} onPress={() => act('POST', `/addons/b15/countdowns/${x.id}/react`, { emoji: e })} accessibilityLabel={`React ${e}`}
              style={{ paddingHorizontal: 10, paddingVertical: 6, borderRadius: 14, borderWidth: 2, borderColor: x.myReaction === e ? C.violet : C.line }}>
              <Text style={T.body}>{e}{n ? ` ${n}` : ''}</Text></Pressable>; })}
        </View>
        {x.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B15.remove", "Remove")} disabled={busy} onPress={() => act('DELETE', `/addons/b15/countdowns/${x.id}`, undefined, 'Removed')} style={{ marginTop: 8 }} /> : null}
      </Card>; })}
  </Screen>{toast}</View>;
}
export const CountdownTogether = withVault('CountdownTogether', CountdownTogetherScreen);

// ---------------- Wake-up Buddy ----------------
type Wake = { id: string; dueAt: number; note: string; status: string; onTime: boolean; wokeAt: number | null; from: U; to: U; sentByMe: boolean; canConfirm: boolean; canCancel: boolean; buddyStreak?: number };
type WakeData = { me: { streak: number; best: number; onTime: number; total: number }; graceMinutes: number; received: Wake[]; sent: Wake[] };
const STATUS: Record<string, [string, string]> = { pending: ['SCHEDULED', C.violet], rung: ['RINGING', C.pink], awake: ['AWAKE', C.money], missed: ['MISSED', C.inkSoft], cancelled: ['CANCELLED', C.inkSoft] };
export function WakeUpBuddy() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<WakeData>('/addons/b15/wake', false); const { busy, act } = useAct(reload, show);
  const [friends, setFriends] = useState<{ id: string; name: string }[] | null>(null); const [to, setTo] = useState(''); const [time, setTime] = useState(''); const [note, setNote] = useState('');
  useFocusEffect(useCallback(() => { call<any>('GET', '/friends').then(r => setFriends((r.friends ?? []).map((f: any) => ({ id: f.id, name: f.name })))).catch(() => setFriends([])); }, []));
  const send = () => { const t = nextClock(time); if (isNaN(t)) return show('Use a time like 06:30', 'err');
    act('POST', '/addons/b15/wake', { to, dueAt: t, note: note.trim() }, `Wake-up set for ${when(t)}`).then(r => { if (r) { setTime(''); setNote(''); } }); };
  const row = (w: Wake) => { const [label, color] = STATUS[w.status] ?? [w.status.toUpperCase(), C.violet];
    return <Ev key={w.id} motionKey="hush.r72_squad_moods_hoods_sunrise_gradient" kind="rise"><Card style={{ marginTop: S.sm }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <Text style={[T.h3, { flex: 1 }]}>{w.sentByMe ? `Waking ${w.to?.name ?? 'a friend'}` : `${w.from?.name ?? 'A friend'} wakes you`}</Text>
        <Tag label={w.status === 'awake' && !w.onTime ? 'AWAKE · LATE' : label} color={color} />
      </View>
      <Text style={[T.small, { marginTop: 2 }]}>{when(w.dueAt)}{w.note ? ` · “${w.note}”` : ''}{w.sentByMe && w.buddyStreak ? ` · their flame ${w.buddyStreak}` : ''}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
        {w.canConfirm ? <Btn small title={$t("app.screens.extras.B15.i_m_up", "I'm up!")} icon="check" disabled={busy} onPress={() => act('POST', `/addons/b15/wake/${w.id}/awake`, undefined, 'Good morning')} /> : null}
        {w.canCancel ? <Btn small kind="ghost" title={$t("app.screens.extras.B15.cancel", "Cancel")} disabled={busy} onPress={() => act('POST', `/addons/b15/wake/${w.id}/cancel`, undefined, 'Cancelled')} /> : null}
      </View>
    </Card></Ev>; };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.wake_up_buddy", "Wake-up Buddy")} sub={$t("app.screens.extras.B15.wake_a_friend_up_they_confirm_streaks_gr", "Wake a friend up — they confirm, flames grow")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Text style={T.h2}>{d.me.streak} {$t("app.screens.extras.B15.on_time_wake", "on-time wake")}{d.me.streak === 1 ? '' : 's'}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.extras.B15.best", "Best")} {d.me.best} · {d.me.onTime}/{d.me.total} {$t("app.screens.extras.B15.on_time_confirm_within", "on time · confirm within")} {d.graceMinutes} {$t("app.screens.extras.B15.min_to_count", "min to count")}</Text>
      </Card>
      <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{$t("app.screens.extras.B15.wake_a_friend", "Wake a friend")}</Text>
        {!friends ? <ActivityIndicator style={{ marginVertical: 10 }} color={C.violet} /> : !friends.length ? <Empty text="Add friends first — wake-ups are friends only." />
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>{friends.map(f => <Chip key={f.id} label={f.name} active={to === f.id} onPress={() => setTo(f.id)} />)}</View>}
        <Field label={$t("app.screens.extras.B15.time_hh_mm_next_time_it_comes_round", "Time (HH:MM, next time it comes round)")} value={time} onChangeText={setTime} placeholder="06:30" keyboardType="numbers-and-punctuation" />
        <Field label={$t("app.screens.extras.B15.note_optional", "Note (optional)")} value={note} onChangeText={setNote} maxLength={120} placeholder={$t("app.screens.extras.B15.gym_at_7_no_excuses", "Gym at 7, no excuses")} />
        <Btn title={$t("app.screens.extras.B15.set_wake_up", "Set wake-up")} icon="bell" disabled={busy || !to || !time.trim()} onPress={send} />
      </Card>
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B15.for_you", "For you")}</Text>
      {d.received.length ? d.received.map(row) : <Empty text="No one is waking you up yet." />}
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B15.you_re_waking", "You're waking")}</Text>
      {d.sent.length ? d.sent.map(row) : <Empty text="You haven't set any wake-ups." />}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Gratitude Round ----------------
type Appr = { id: string; from: U; to: U; text: string; at: number; aboutMe: boolean };
type Round = { week: string; meId: string; current: boolean; endsAt: number; revealed: boolean; members: U[]; taken: U[]; waitingOn: U[]; mine: Appr | null; entries: Appr[]; pastWeeks: string[] };
function GratitudeRoundScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [week, setWeek] = useState<string | null>(null);
  const [d, err, reload] = useLoad<Round>(cid ? `/addons/b15/convs/${cid}/gratitude${week ? `?week=${week}` : ''}` : null);
  const { busy, act } = useAct(reload, show); const [to, setTo] = useState(''); const [text, setText] = useState('');
  const pick = (d?.members ?? []).filter(m => m && m.id !== d?.meId);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B15.gratitude_round", "Gratitude Round")} sub={$t("app.screens.extras.B15.once_a_week_name_one_thing_you_appreciat", "Once a week: name one thing you appreciate about someone here")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>
        <Chip label={$t("app.screens.extras.B15.this_week", "This week")} active={!week} onPress={() => setWeek(null)} />
        {d.pastWeeks.map(w => <Chip key={w} label={w} active={week === w} onPress={() => setWeek(w)} />)}
      </View>
      <Card>
        <Text style={T.h3}>{d.current ? 'This week' : d.week} · {d.taken.length}/{d.members.length} {$t("app.screens.extras.B15.in", "in")}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{d.revealed ? 'Revealed' : `Sealed until everyone's in or ${when(d.endsAt)}`}{!d.revealed && d.waitingOn.length ? ` · waiting on ${d.waitingOn.map(x => x?.name).join(', ')}` : ''}</Text>
        {d.mine ? <Ev motionKey="hush.r72_hush_extras_gratitude_turn_pass" kind="pop" trigger={`${d.mine.to?.id}:${d.mine.text}`}><Text style={[T.body, { marginTop: 8 }]}>{$t("app.screens.extras.B15.you", "You →")} {d.mine.to?.name}: “{d.mine.text}”</Text></Ev> : null}
      </Card>
      {d.current && !d.revealed ? <Card style={{ marginTop: S.md }}>
        <Text style={T.h3}>{d.mine ? 'Change your pick' : 'Your turn'}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.sm }}>
          {pick.map(m => <Chip key={m!.id} label={m!.name} active={to === m!.id} onPress={() => setTo(m!.id)} />)}
        </View>
        <Field label={$t("app.screens.extras.B15.what_you_appreciate", "What you appreciate")} value={text} onChangeText={setText} maxLength={200} multiline placeholder={$t("app.screens.extras.B15.always_checks_we_got_home_safe", "Always checks we got home safe")} />
        <Btn title={d.mine ? 'Update' : 'Share'} icon="heart" disabled={busy || !to || text.trim().length < 2}
          onPress={() => act('POST', `/addons/b15/convs/${cid}/gratitude`, { toId: to, text: text.trim() }, 'Shared — it stays sealed until the reveal').then(r => { if (r) setText(''); })} />
      </Card> : null}
      {d.revealed ? (d.entries.length ? d.entries.map(e => <Card key={e.id} style={{ marginTop: S.sm }}>
        <Text style={T.small}>{e.from?.name} → {e.to?.name}{e.aboutMe ? ' (you!)' : ''}</Text>
        <Text style={[T.body, { marginTop: 4 }]}>“{e.text}”</Text>
      </Card>) : <Empty text="No one took part that week." />) : null}
    </>}
  </Screen>{toast}</View>;
}
export const GratitudeRound = withVault('GratitudeRound', GratitudeRoundScreen);

export const SCREENS: Record<string, React.ComponentType<any>> = { ExpenseCards, HouseRules, PlaceNoteDrop, CountdownTogether, WakeUpBuddy, GratitudeRound };
export const ENTRIES: AddonEntry[] = [
  { route: 'ExpenseCards', title: 'Expense Cards', sub: 'Payee cards your chat can copy', icon: 'wallet', module: 'hush', flag: 'hush.expenseCards', needsConv: true },
  { route: 'HouseRules', title: 'House Rules', sub: 'Group rules everyone acknowledges', icon: 'book', module: 'hush', flag: 'hush.houseRules', needsConv: true },
  { route: 'PlaceNoteDrop', title: 'Place Note Drop', sub: '“At the cafe until 6” — then it fades', icon: 'pin', module: 'hush', flag: 'hush.placeNoteDrop', needsConv: true },
  { route: 'CountdownTogether', title: 'Countdown Together', sub: 'Count down to a moment as a chat', icon: 'clock', module: 'hush', flag: 'hush.countdownTogether', needsConv: true },
  { route: 'WakeUpBuddy', title: 'Wake-up Buddy', sub: 'Wake a friend, grow on-time streaks', icon: 'bell', module: 'hush', flag: 'hush.wakeUpBuddy' },
  { route: 'GratitudeRound', title: 'Gratitude Round', sub: 'A weekly appreciation round for groups', icon: 'heart', module: 'hush', flag: 'hush.gratitudeRound', needsConv: true },
];

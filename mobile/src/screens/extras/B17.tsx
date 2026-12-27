import { sayWith } from '../../lib/sayWith';
import { vsp } from '../../theme/tokens';
import { ListLoading, EmptyNote } from '../../components/ListStates';
import { noGreen } from '../../theme/skylineTheme';
// Add-on batch 17 (Hush) — Silent Check · Shared Notes Pad · Group Anniversary · Poll of Plans.
// Every screen talks to /addons/b17/* — the server enforces each switch (addons.hush.*), membership, friendship and every rule.
import { OnMap } from '../../components/OnMap';
import { SkyGlyph } from '../../components/SkyGlyph';
import Svg, { Path, Rect } from 'react-native-svg';
import { Ev } from '../../lib/motionEvent';
import { t as $t, useFeature } from '../../lib/config';
import { chat } from '../../chat/useChat';
import { usePulled } from '../../lib/usePulled';
import React, { useCallback, useState } from 'react';
import { withVault } from '../../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable, Linking } from 'react-native';
import { Icon } from '../../components/Icon';
import { useFocusEffect } from '@react-navigation/native';
import { Screen, Header, Card, Btn, Field, Chip, Tag, Bar, Section, Row, useToast } from '../../components/UI';
import { call, ApiError } from '../../lib/api';
import { C, S, T } from '../../theme/tokens';
import { ago } from '../../lib/util';
import { parseWhen } from '../../lib/whenField';
import { askAgainIn, callLine, helpLine, helpLost, isOld, stillOut, words } from '../../lib/helpCall';
import { dateTime, date, num } from '../../lib/locale';
import { count } from '../../lib/plural';

type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null, needConv = false): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) { setErr(needConv ? 'Open this from a chat' : 'Nothing to load'); return; } setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path, needConv]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text>{err === 'Open this from a chat' ? null : <Btn small kind="ghost" title={$t("app.screens.extras.B17.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} />}</Card>
  : <ListLoading style={{ marginTop: 30 }} />;
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: S.md }]}>{text}</Text>;
const when = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
// "2026-11-20 18:30" (or "2026-11-20") → epoch ms; NaN when malformed
function useAct(reload: () => void, show: (m: string, k?: 'ok' | 'err') => void) {
  const [busy, setBusy] = useState(false);
  const act = (method: string, path: string, body?: any, ok?: string, bad?: (e: any) => string) => { setBusy(true);
    return call(method, path, body).then(r => { reload(); if (ok) show(ok); return r; }).catch(e => { show(bad ? bad(e) : e.message, 'err'); if (bad) reload(); return null; }).finally(() => setBusy(false)); };
  return { busy, act };
}

// ---------------- Silent Check ----------------
words($t);
type Check = { id: string; asker: U; target: U; answer: 'ok' | 'not_now' | 'need_help' | null; note: string; answeredAt: number | null; at: number; mine: boolean; forMe: boolean; alerted: number; sent?: number | null; nobodyTold?: boolean };
type Silent = { friends: U[]; helpers: U[]; incoming: Check[]; sent: Check[]; alerts: Check[]; leftToday: number; maxHelpers: number };
const ANS: Record<string, { label: string; color: string }> = { ok: { label: 'I’m ok', color: C.money }, not_now: { label: 'Not now', color: '#C9A400' }, need_help: { label: 'Need help', color: '#E5484D' } };
export function SilentCheck({ navigation }: any) {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Silent>('/addons/b17/silent'); const { busy, act } = useAct(reload, show);
  const calls = useFeature('calls'); const write = (id: string) => chat.newConv([id]).then(c => navigation.navigate('ChatRoom', { id: c.id })).catch(e => show(e.message, 'err'));      // calls can be off: then there is still a way to them
  const [note, setNote] = useState<Record<string, string>>({}); const [editHelpers, setEditHelpers] = useState<string[] | null>(null);
  // A call for help is asked about again as long as the page is open: how far it was sent changes; a failed question changes nothing.
  const out = stillOut(d?.incoming); useFocusEffect(useCallback(() => { if (!out) return; let n = 0, t: any; const next = () => { t = setTimeout(() => { reload(); next(); }, askAgainIn(n++)); }; next(); return () => clearTimeout(t); }, [out, reload]));
  const [lost, setLost] = useState<{ id: string; say: string } | null>(null);
  const reply = (c: Check, answer: string) => { const body = { answer, note: (note[c.id] ?? '').trim() };
    if (answer !== 'need_help') return act('POST', `/addons/b17/silent/${c.id}/reply`, body, $t("app.screens.extras.B17.answer_sent", "Answer sent"));
    setLost(null); return act('POST', `/addons/b17/silent/${c.id}/reply`, body, `${$t("app.screens.extras.B17.help_on_way", "Your call for help is on its way.")} ${callLine()}`, e => { const say = helpLost(e); setLost({ id: c.id, say }); return say; }); };
  const toggleHelper = (id: string) => setEditHelpers(h => h ? (h.includes(id) ? h.filter(x => x !== id) : [...h, id]) : h);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B17.silent_check", "Silent Check")} sub={$t("app.screens.extras.B17.ask_a_friend_are_you_ok_they_answer_with", "Ask a friend “are you ok?” — they answer with one tap")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      {d.alerts.length ? <Section title={$t("app.screens.extras.B17.someone_needs_you", "Someone needs you")}>{d.alerts.map(a => <Card key={a.id} style={{ marginBottom: S.sm, borderColor: '#E5484D', borderWidth: 1 }}>
        <Text style={T.h3}>{a.target?.name ?? 'A friend'} {$t("app.screens.extras.B17.asked_for_help", "asked for help")}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{a.note ? `“${a.note}” · ` : ''}{a.answeredAt ? ago(a.answeredAt) : ''}</Text>
        {a.target ? <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: S.sm }}>
          {calls ? <Btn small icon="mic" title={$t('app.screens.extras.B17.call_them', 'Call')} onPress={() => navigation.navigate('Call', { peer: a.target, media: 'audio' })} /> : null}
          <Btn small kind={calls ? 'ghost' : undefined} icon="chat" title={$t('app.screens.extras.B17.write_them', 'Write')} onPress={() => { void write(a.target!.id); }} />
          {a.asker?.id === a.target.id ? <Btn small kind="ghost" title={$t('app.screens.LoopLive.im_coming', 'I’m coming')} disabled={busy} onPress={() => act('POST', `/safe-circle/${a.id}/answer`, { status: 'coming' }, $t('app.screens.extras.B17.told_them', 'They know you are coming'))} /> : null}</View> : null}
      </Card>)}</Section> : null}
      <Section title={$t("app.screens.extras.B17.checks_for_you", "Checks for you")}>
        {!d.incoming.length ? <Card><Empty text="No one has checked on you lately." /></Card> : d.incoming.map(c => <Card key={c.id} style={{ marginBottom: S.sm }}>
          <Text style={T.body}>{c.asker?.name ?? 'A friend'} {$t("app.screens.extras.B17.asks_are_you_ok", "asks: are you ok?")}</Text>
          <Text style={[T.tiny, { marginTop: 2 }]}>{ago(c.at)}{c.answer ? ` · you said “${ANS[c.answer].label}”` : ''}</Text>
          {c.answer !== 'need_help' ? <>
            <Field value={note[c.id] ?? ''} onChangeText={t => setNote({ ...note, [c.id]: t })} maxLength={140} placeholder={$t("app.screens.extras.B17.add_a_short_note_optional", "Add a short note (optional)")} />
            <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>
              {(['ok', 'not_now', 'need_help'] as const).filter(a => a !== c.answer).map(a =>
                <Btn key={a} small kind={a === 'need_help' ? 'danger' : a === 'ok' ? 'prism' : 'ghost'} title={ANS[a].label} disabled={busy} onPress={() => reply(c, a)} />)}
            </View>
          </> : <View style={{ marginTop: 8 }} accessibilityLiveRegion="polite"><Tag label={$t("app.screens.extras.B17.you_asked", "YOU ASKED FOR HELP")} color="#E5484D" />{isOld(c) ? null : <Text style={[T.body, { marginTop: 6 }]}>{helpLine(c)}</Text>}{!isOld(c) && c.nobodyTold === true ? <Btn small kind="danger" title={$t("app.screens.extras.B17.call_112", "Call 112")} onPress={() => { Linking.openURL('tel:112').catch(() => {}); }} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}{err ? <Text style={[T.small, { color: C.danger }]}>{$t("app.screens.extras.B17.not_fresh", "This couldn’t be refreshed.")} {callLine()}</Text> : null}
            <Btn small kind="ghost" title={$t('app.screens.extras.B17.fine_now', 'I’m fine now')} disabled={busy} onPress={() => act('POST', `/addons/b17/silent/${c.id}/end`, undefined, $t('app.screens.extras.B17.ended', 'Ended. We tell the friends who were asked.'))} style={{ marginTop: 8, alignSelf: 'flex-start' }} /></View>}
          {lost?.id === c.id && c.answer !== 'need_help' ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginTop: 6 }]}>{lost.say}</Text> : null}
        </Card>)}
      </Section>
      <Section title={`Check on a friend · ${d.leftToday} left today`}>
        {!d.friends.length ? <Card><Empty text="Add friends first — Silent Check only works between friends." /></Card> : <Card>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
            {d.friends.map(f => f && <Chip key={f.id} label={f.name} icon="heart" onPress={() => !busy && act('POST', '/addons/b17/silent', { to: f.id }, `Asked ${f.name}`)} />)}
          </View>
        </Card>}
      </Section>
      <Section title={$t("app.screens.extras.B17.sent", "Sent")}>
        {!d.sent.length ? <Card><Empty text="You haven’t checked on anyone yet." /></Card> : d.sent.map(c => <Ev key={c.id} motionKey="hush.r72_hush_safety_privacy_silent_ping_sent" kind="rise"><Card style={{ marginBottom: S.sm }}>
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <Text style={[T.body, { flex: 1 }]}>{c.target?.name ?? 'Friend'}</Text>
            <Tag label={c.answer ? ANS[c.answer].label.toUpperCase() : 'WAITING'} color={c.answer ? ANS[c.answer].color : C.inkSoft} />
          </View>
          <Text style={[T.tiny, { marginTop: 2 }]}>{ago(c.at)}{c.note ? ` · “${c.note}”` : ''}</Text>
          {!c.answer ? <Btn small kind="ghost" title={$t("app.screens.extras.B17.withdraw", "Withdraw")} disabled={busy} onPress={() => act('DELETE', `/addons/b17/silent/${c.id}`, undefined, 'Withdrawn')} style={{ marginTop: 8 }} /> : null}
        </Card></Ev>)}
      </Section>
      <Section title={$t("app.screens.extras.B17.my_helpers", "My helpers")}>
        <Card>
          <Row icon="shield" title={d.helpers.length ? d.helpers.map(h => h?.name).join(', ') : 'No helpers yet'} sub={`When you answer “Need help”, these friends get an alert (up to ${d.maxHelpers}).`} />
          {editHelpers ? <>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
              {d.friends.map(f => f && <Chip key={f.id} label={f.name} active={editHelpers.includes(f.id)} onPress={() => toggleHelper(f.id)} />)}
            </View>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
              <Btn small title={$t("app.screens.extras.B17.save_helpers", "Save helpers")} disabled={busy || editHelpers.length > d.maxHelpers}
                onPress={() => act('PUT', '/addons/b17/silent/helpers', { ids: editHelpers }, 'Helpers saved').then(r => { if (r) setEditHelpers(null); })} />
              <Btn small kind="ghost" title={$t("app.screens.extras.B17.cancel", "Cancel")} onPress={() => setEditHelpers(null)} />
            </View>
          </> : <Btn small kind="ghost" title={$t("app.screens.extras.B17.choose_helpers", "Choose helpers")} disabled={!d.friends.length} onPress={() => setEditHelpers(d.helpers.map(h => h?.id ?? '').filter(Boolean))} style={{ marginTop: 8 }} />}
        </Card>
      </Section>
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Shared Notes Pad ----------------
type Pad = { convId: string; text: string; version: number; editedBy: U; editedAt: number | null; maxChars: number };
function SharedNotesPadScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [pad, setPad] = useState<Pad | null>(null); const [err, setErr] = useState<string | null>(null);
  const [draft, setDraft] = useState(''); const [dirty, setDirty] = useState(false); const [busy, setBusy] = useState(false); const [conflict, setConflict] = useState(false);
  const load = useCallback((keepDraft = false) => {
    if (!cid) { setErr('Open this from a chat'); return; } setErr(null);
    call<Pad>('GET', `/addons/b17/convs/${cid}/pad`).then(p => { setPad(p); setConflict(false); if (!keepDraft) { setDraft(p.text); setDirty(false); } }).catch(e => setErr(e.message));
  }, [cid]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const save = () => { if (!pad) return; setBusy(true);
    call<Pad>('PUT', `/addons/b17/convs/${cid}/pad`, { text: draft, baseVersion: pad.version })
      .then(p => { setPad(p); setDraft(p.text); setDirty(false); show('Saved'); })
      .catch(e => { if (e instanceof ApiError && e.status === 409) setConflict(true); show(e.message, 'err'); })
      .finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B17.shared_notes_pad", "Shared Notes Pad")} sub={$t("app.screens.extras.B17.one_pad_for_this_chat_everyone_can_edit", "One pad for this chat — everyone can edit")} />
    {!pad ? <Wait err={err} retry={() => load()} /> : <>
      <Card>
        <Ev motionKey="hush.r72_hush_messages_collab_cursor_fade" kind="rise" trigger={pad.version}><Text style={T.small}>{pad.editedBy ? `Last edited by ${pad.editedBy.name}${pad.editedAt ? ` · ${ago(pad.editedAt)}` : ''} · v${pad.version}` : 'Nobody has written here yet.'}</Text></Ev>
        <Field value={draft} onChangeText={t => { setDraft(t); setDirty(true); }} multiline maxLength={pad.maxChars} placeholder={$t("app.screens.extras.B17.packing_list_addresses_ideas", "Packing list, addresses, ideas…")} style={{ height: 220, marginTop: 8 }} />
        <Text style={T.tiny}>{draft.length}/{pad.maxChars}{dirty ? ' · unsaved changes' : ''}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 10 }}>
          <Btn small title={busy ? 'Saving…' : 'Save'} icon="check" disabled={busy || !dirty} onPress={save} />
          <Btn small kind="ghost" title={$t("app.screens.extras.B17.discard", "Discard")} disabled={busy || !dirty} onPress={() => { setDraft(pad.text); setDirty(false); }} />
        </View>
      </Card>
      {conflict ? <Card style={{ marginTop: S.md, borderColor: C.pink, borderWidth: 1 }}>
        <Text style={T.body}>{$t("app.screens.extras.B17.someone_saved_a_newer_version_while_you_", "Someone saved a newer version while you were editing.")}</Text>
        <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.extras.B17.load_it_to_see_their_changes_your_draft_", "Load it to see their changes. Your draft stays in the box so you can re-apply it.")}</Text>
        <Btn small kind="ink" title={$t("app.screens.extras.B17.load_latest_keep_my_draft", "Load latest, keep my draft")} onPress={() => load(true)} style={{ marginTop: 8 }} />
      </Card> : null}
    </>}
  </Screen>{toast}</View>;
}
export const SharedNotesPad = withVault('SharedNotesPad', SharedNotesPadScreen);

// ---------------- Group Anniversary ----------------
/** A drawn candle for the anniversary day (no emoji, R135). Its flame flickers only with the admin's motion key. */
function Candle() {
  return <View accessible accessibilityLabel={$t("app.screens.extras.B17.candle", "A candle for the anniversary")}><Svg width={26} height={48} viewBox="0 0 26 48">
    <Path d="M13 2c4 6 6 9 6 12a6 6 0 0 1-12 0c0-3 2-6 6-12z" fill="#FFB020" /><Path d="M13 8c2 3 3 5 3 6.5a3 3 0 0 1-6 0C10 13 11 11 13 8z" fill="#FFE08A" />
    <Rect x={8} y={21} width={10} height={25} rx={2} fill={C.violet} /><Rect x={12.5} y={18} width={1} height={4} fill={C.ink} /></Svg></View>;
}
type Anniv = { convId: string; title: string; muted: boolean; createdAt: number; createdOn: string; years: number; days: number; isToday: boolean; next: string; nextYears: number; inDays: number;
  stats: { messages: number; messagesLastYear: number; members: number; topSenders: { user: U; messages: number }[] } };
function GroupAnniversaryScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<Anniv>(cid ? `/addons/b17/convs/${cid}/anniversary` : null, true); const { busy, act } = useAct(reload, show);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B17.group_anniversary", "Group Anniversary")} sub={$t("app.screens.extras.B17.how_long_this_group_has_been_together", "How long this group has been together")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ alignItems: 'center', backgroundColor: C.violetSoft }}>
        {d.isToday ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><Icon name="gift" size={56} color={C.violet} /><Ev motionKey="hush.r72_squad_moods_hoods_anniversary_candle" kind="wobble"><Candle /></Ev></View> : <Icon name="calendar" size={56} color={C.violet} />}
        <Text style={T.h2}>{d.isToday ? `${d.title} turns ${d.years} today!` : d.years ? `${count(d.years, $t("app.screens.extras.B17.year_one", "year"), $t("app.screens.extras.B17.year_other", "years"))} together` : `${count(d.days, $t("app.screens.extras.B17.day_one", "day"), $t("app.screens.extras.B17.day_other", "days"))} together`}</Text>
        <Text style={T.small}>{$t("app.screens.extras.B17.started", "Started")} {date(new Date(d.createdAt), { day: 'numeric', month: 'long', year: 'numeric' })}</Text>
        {!d.isToday ? <View style={{ marginTop: 8 }}><Tag label={d.inDays === 1 ? 'TOMORROW' : `${d.nextYears}${d.nextYears === 1 ? 'ST' : d.nextYears === 2 ? 'ND' : d.nextYears === 3 ? 'RD' : 'TH'} IN ${d.inDays} DAYS`} /></View> : null}
      </Card>
      <Section title={$t("app.screens.extras.B17.by_the_numbers", "By the numbers")}><Card>
        <Row icon="chat" title={`${num(d.stats.messages)} messages`} sub={`${num(d.stats.messagesLastYear)} in the last 12 months`} />
        <Row icon="users" title={`${d.stats.members} members`} />
        {d.stats.topSenders.length ? <View style={{ marginTop: 8 }}>
          <Text style={T.tiny}>{$t("app.screens.extras.B17.most_talkative", "MOST TALKATIVE")}</Text>
          {d.stats.topSenders.map((t, i) => <View key={t.user?.id ?? i} style={{ marginTop: 6 }}>
            <View style={{ flexDirection: 'row' }}><Text style={[T.body, { flex: 1 }]}>{t.user?.name ?? 'Member'}</Text><Text style={T.small}>{t.messages}</Text></View>
            <Bar pct={d.stats.messages ? (100 * t.messages) / d.stats.messages : 0} />
          </View>)}
        </View> : <Empty text="No messages yet — say hi!" />}
      </Card></Section>
      <Section title={$t("app.screens.extras.B17.reminder", "Reminder")}><Card>
        <Row icon="bell" title={d.muted ? 'Reminder off for you' : 'You’ll get a reminder on the day'} sub={$t("app.screens.extras.B17.every_member_gets_one_push_on_the_group_", "Every member gets one push on the group’s anniversary.")} />
        <Btn small kind="ghost" title={d.muted ? 'Turn reminder on' : 'Mute reminder'} disabled={busy}
          onPress={() => act('PUT', `/addons/b17/convs/${cid}/anniversary/mute`, { muted: !d.muted }, d.muted ? 'Reminder on' : 'Reminder muted')} style={{ marginTop: 8 }} />
      </Card></Section>
    </>}
  </Screen>{toast}</View>;
}
export const GroupAnniversary = withVault('GroupAnniversary', GroupAnniversaryScreen);

// ---------------- Poll of Plans ----------------
type Slot = { i: number; startsAt: number; count: number; who: U[] };
type Poll = { id: string; title: string; place: string; createdBy: U; mine: boolean; closed: boolean; finalSlot: number | null; best: number | null; responded: number; at: number; myTicks: number[]; slots: Slot[] };
function PollOfPlansScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast();
  const [d, err, reload] = useLoad<Poll[]>(cid ? `/addons/b17/convs/${cid}/plan-polls` : null, true); const { busy, act } = useAct(reload, show);
  const [title, setTitle] = useState(''); const [place, setPlace] = useState(''); const [slots, setSlots] = useState(['', '']);
  const create = () => { const ts = slots.map(s => parseWhen(s, 18)); if (ts.some(isNaN)) return show('Use the format 24-12-2026 19:00 for every slot', 'err');
    act('POST', `/addons/b17/convs/${cid}/plan-polls`, { title: title.trim(), place: place.trim(), slots: ts }, 'Poll posted').then(r => { if (r) { setTitle(''); setPlace(''); setSlots(['', '']); } }); };
  const tick = (p: Poll, i: number) => act('PUT', `/addons/b17/plan-polls/${p.id}/ticks`, { slots: p.myTicks.includes(i) ? p.myTicks.filter(x => x !== i) : [...p.myTicks, i] });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B17.poll_of_plans", "Poll of Plans")} sub={$t("app.screens.extras.B17.suggest_times_everyone_ticks_what_works", "Suggest times, everyone ticks what works")} />
    <Card>
      <Field label={$t("app.screens.extras.B17.what", "What")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B17.board_game_night", "Board-game night")} />
      <Field label={$t("app.screens.extras.B17.where_optional", "Where (optional)")} value={place} onChangeText={setPlace} maxLength={120} placeholder={$t("app.screens.extras.B17.aarav_s_place", "Aarav’s place")} />
      {slots.map((s, i) => <Field key={i} label={`Option ${i + 1} (DD-MM-YYYY HH:MM)`} value={s} autoCapitalize="none" placeholder="24-12-2026 19:00"
        onChangeText={t => setSlots(slots.map((x, j) => j === i ? t : x))} />)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {slots.length < 4 ? <Btn small kind="ghost" title={$t("app.screens.extras.B17.add_a_time", "Add a time")} icon="plus" onPress={() => setSlots([...slots, ''])} /> : null}
        {slots.length > 2 ? <Btn small kind="ghost" title={$t("app.screens.extras.B17.remove_last", "Remove last")} onPress={() => setSlots(slots.slice(0, -1))} /> : null}
      </View>
      <Btn title={$t("app.screens.extras.B17.ask_the_chat", "Ask the chat")} icon="calendar" disabled={busy || !title.trim() || slots.some(s => !s.trim())} onPress={create} style={{ marginTop: 10 }} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.map(p => <Ev key={p.id} motionKey="hush.r72_squad_moods_hoods_plan_winner_rise" kind="rise"><Card style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{p.title}</Text>
        {p.closed ? <Tag label={$t("app.screens.extras.B17.locked_in", "LOCKED IN")} color={noGreen("#0D795C")} /> : <Tag label={`${p.responded} REPLIED`} />}</View>
      <Text style={[T.small, { marginTop: 2 }]}>{p.place ? `${p.place} · ` : ''}{sayWith($t('app.screens.extras.B17.by', "by {x}"), p.createdBy?.name ?? 'someone')} · {ago(p.at)}</Text>
      <OnMap place={p.place} side="hush" />
      {p.slots.map(s => { const final = p.finalSlot === s.i; const best = !p.closed && p.best === s.i; const mine = p.myTicks.includes(s.i);
        return <Pressable key={s.i} disabled={p.closed || busy} onPress={() => tick(p, s.i)} accessibilityRole="checkbox" accessibilityState={{ checked: mine }} aria-checked={mine}
          style={{ marginTop: 10, padding: vsp(10), borderRadius: 12, borderWidth: final || best ? 2 : 1, borderColor: final ? C.money : best ? C.violet : C.line, opacity: p.closed && !final ? 0.5 : 1 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <Text style={[T.body, { flex: 1, fontWeight: mine ? '800' : '400' }]}>{mine ? <><SkyGlyph name="check" off="✓" /> </> : '☐ '}{when(s.startsAt)}</Text>
            {best ? <Tag label={$t("app.screens.extras.B17.best", "BEST")} /> : null}{final ? <Tag label={$t("app.screens.extras.B17.chosen", "CHOSEN")} color={noGreen("#0D795C")} /> : null}
            <Text style={[T.small, { marginLeft: 8 }]}>{s.count}</Text>
          </View>
          {s.who.length ? <Text style={[T.tiny, { marginTop: 4 }]}>{s.who.map(w => w?.name).join(', ')}</Text> : null}
        </Pressable>; })}
      {p.mine && !p.closed ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 12, flexWrap: 'wrap' }}>
        <Btn small kind="ink" title={$t("app.screens.extras.B17.lock_in_best_time", "Lock in best time")} disabled={busy || p.best === null} onPress={() => act('POST', `/addons/b17/plan-polls/${p.id}/close`, {}, 'Time locked in')} />
        <Btn small kind="ghost" title={$t("app.screens.extras.B17.delete", "Delete")} disabled={busy} onPress={() => act('DELETE', `/addons/b17/plan-polls/${p.id}`, undefined, 'Poll deleted')} />
      </View> : null}
    </Card></Ev>)}
    {d && !d.length ? <Empty text="No polls yet. Suggest a few times above." /> : null}
  </Screen>{toast}</View>;
}
export const PollOfPlans = withVault('PollOfPlans', PollOfPlansScreen);

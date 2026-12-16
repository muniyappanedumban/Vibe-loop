import { useSkyline } from '../../theme/skylineHooks';
import { LiftDoor } from '../../lift/LiftDoor';
import { OnMap } from '../../components/OnMap';
import { noGreen } from '../../theme/skylineTheme';
// Add-on batch 6 (Hush) — Check-in Circle · Plan Board · Birthday Buddy · Ride Rota · Decision Dice · Gift Pool.
// Every screen lives inside a chat (route.params.convId), talks to /addons/b6/* and respects addons.hush.* switches (server returns 403 when off).
import { t as $t, useSwitch } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useCallback, useState } from 'react';
import { withVault } from '../../components/VaultGate';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Screen, Header, Card, Btn, Field, Chip, Tag, Bar, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { C, S, T } from '../../theme/tokens';
import { ago } from '../../lib/util';
import { parseWhen } from '../../lib/whenField';
import { Fx, useMotion } from '../../lib/motion';
import { Ev } from '../../lib/motionEvent';

export type AddonEntry = { route: string; title: string; sub: string; icon: string; module: 'glow' | 'hush'; flag: string; needsConv?: boolean };
type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) { setErr('Open this from a chat'); return; } setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B6.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={[T.small, { marginTop: S.md }]}>{text}</Text>;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const cur = (minor: number, c: string) => `${c === 'INR' ? '₹' : c + ' '}${(minor / 100).toFixed(minor % 100 ? 2 : 0)}`;
// "2026-11-20 18:30" (or "2026-11-20") → epoch ms; NaN when malformed
const useAct = (reload: () => void, show: (m: string, k?: 'ok' | 'err') => void) =>
  (method: string, path: string, body?: any, ok?: string) => call(method, path, body).then(() => { reload(); if (ok) show(ok); }).catch(e => show(e.message, 'err'));

// ---------------- Check-in Circle ----------------
const MOODS = ['😞', '🙁', '😐', '🙂', '😄'];
const MOOD_WORDS = ['Low', 'Meh', 'Okay', 'Good', 'Great'];   // R190: words, not emoji, under Skyline (owner: icons, no emoji)
const MOOD = ['#E5484D', '#F76B15', '#C9A400', '#30A46C', C.money]; const moodC = (i: number) => i === 3 ? noGreen(MOOD[3]) : MOOD[i];   // R190: no green under Skyline
type Circle = { prompt: string; day: string; days: string[]; answered: boolean; todayCount: number; members: { user: U; strip: { id?: string | null; day: string; mood: number | null; note: string }[] }[] };
function CheckInCircleScreen({ route, navigation }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Circle>(cid ? `/addons/b6/convs/${cid}/checkins` : null);
  const [mood, setMood] = useState(0); const [note, setNote] = useState(''); const act = useAct(reload, show);
  const sky = useSkyline('hush');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.check_in_circle", "Check-in Circle")} sub={$t("app.screens.extras.B6.a_daily_how_are_you_for_this_group", "A daily ‘how are you?’ for this group")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Text style={T.h3}>{d.prompt}</Text>
        <Ev motionKey="hush.r72_squad_moods_hoods_check_in_ring" kind="pop" when={!!d.answered} trigger={d.answered}><Text style={[T.small, { marginTop: 4 }]}>{d.answered ? 'You checked in today — tap to update.' : `${d.todayCount} checked in so far`}</Text></Ev>
        <View style={{ flexDirection: 'row', justifyContent: sky ? 'flex-start' : 'space-between', flexWrap: sky ? 'wrap' : 'nowrap', gap: sky ? 8 : 0, marginVertical: S.md }}>
          {sky ? MOOD_WORDS.map((w, i) => <Chip key={i} label={w} active={mood === i + 1} onPress={() => setMood(i + 1)} />) : MOODS.map((m, i) => <Pressable accessibilityRole="button" key={i} onPress={() => setMood(i + 1)} accessibilityLabel={`Mood ${i + 1} of 5`}
            style={{ padding: 8, borderRadius: 14, borderWidth: 2, borderColor: mood === i + 1 ? moodC(i) : 'transparent' }}><Text style={{ fontSize: 30 }}>{m}</Text></Pressable>)}
        </View>
        <Field value={note} onChangeText={setNote} maxLength={140} placeholder={$t("app.screens.extras.B6.add_a_note_optional", "Add a note (optional)")} />
        <Btn title={$t("app.screens.extras.B6.check_in", "Check in")} icon="smile" disabled={!mood} onPress={() => act('POST', `/addons/b6/convs/${cid}/checkins`, { mood, note: note.trim() }, 'Checked in').then(() => setNote(''))} />
      </Card>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.extras.B6.mood_not_medical", "Everybody in this group sees it. This is not medical advice.")}</Text>
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B6.last_7_days", "Last 7 days")}</Text>
      {d.members.map(m => <Card key={m.user?.id} style={{ marginTop: S.sm }}>
        <Text style={T.body}>{m.user?.name ?? 'Member'}</Text>
        <View style={{ flexDirection: 'row', gap: 6, marginTop: 8 }}>
          {m.strip.map(s => <View key={s.day} style={{ flex: 1, height: 28, borderRadius: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: s.mood ? moodC(s.mood - 1) : C.line }}>
            <Text style={{ fontSize: 14 }}>{s.mood ? MOODS[s.mood - 1] : ''}</Text></View>)}
        </View>
        {m.strip[6]?.note ? <><Text style={[T.small, { marginTop: 6 }]}>“{m.strip[6].note}”</Text>{m.strip[6].id ? <Btn small kind="ghost" icon="flag" title={$t("app.screens.extras.B6.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'checkin', id: m.strip[6].id } })} /> : null}</> : null}
      </Card>)}
    </>}
  </Screen>{toast}</View>;
}
export const CheckInCircle = withVault('CheckInCircle', CheckInCircleScreen);

// ---------------- Plan Board ----------------
type Plan = { id: string; title: string; place: string; startsAt: number; createdBy: U; mine: boolean; me: string | null; counts: Record<'yes' | 'maybe' | 'no', number>; rsvps: { user: U; answer: string }[] };
function PlanBoardScreen({ route, navigation }: any) {
  const ownOn = useSwitch('ownApps'), eventOn = useSwitch('ownEventPlan');
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Plan[]>(cid ? `/addons/b6/convs/${cid}/plans` : null);
  const [title, setTitle] = useState(''); const [place, setPlace] = useState(''); const [at, setAt] = useState(''); const act = useAct(reload, show); const moEvent = useMotion('hush.community_event');
  const add = () => { const t = parseWhen(at, 18); if (isNaN(t)) return show('Use the format 24-12-2026 19:00', 'err');
    act('POST', `/addons/b6/convs/${cid}/plans`, { title: title.trim(), place: place.trim(), startsAt: t }, 'Plan added').then(() => { setTitle(''); setPlace(''); setAt(''); }); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.plan_board", "Plan Board")} sub={$t("app.screens.extras.B6.what_s_coming_up_in_this_chat", "What’s coming up in this chat")} />
    <Card>
      <Field label={$t("app.screens.extras.B6.what", "What")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B6.sunday_brunch", "Sunday brunch")} />
      <Field label={$t("app.screens.extras.B6.where", "Where")} value={place} onChangeText={setPlace} maxLength={120} placeholder={$t("app.screens.extras.B6.koramangala", "Koramangala")} />
      <Field label={$t("app.screens.extras.B6.when_dd_mm_yyyy_hh_mm", "When (DD-MM-YYYY HH:MM)")} value={at} onChangeText={setAt} placeholder="24-12-2026 19:00" autoCapitalize="none" />
      <Btn title={$t("app.screens.extras.B6.add_plan", "Add plan")} icon="calendar" disabled={!title.trim() || !at.trim()} onPress={add} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.map(p => <Ev key={p.id} motionKey="hush.r72_squad_moods_hoods_plan_card_drag" kind="slide"><Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{p.title}</Text>
      <Text style={[T.small, { marginTop: 2 }]}>{when(p.startsAt)}{p.place ? ` · ${p.place}` : ''} · by {p.createdBy?.name}</Text>
      <OnMap place={p.place} side="hush" />
      <Fx on={moEvent} kind="pop" changesOnly trigger={p.me ?? ''}><View style={{ flexDirection: 'row', gap: 8, marginTop: 10, flexWrap: 'wrap' }}>
        {(['yes', 'maybe', 'no'] as const).map(a => <Chip key={a} label={`${a === 'yes' ? 'Going' : a === 'maybe' ? 'Maybe' : 'Can’t'} · ${p.counts[a]}`} active={p.me === a}
          onPress={() => act('POST', `/addons/b6/plans/${p.id}/rsvp`, { answer: a })} />)}
      </View></Fx>
      {p.rsvps.length ? <Ev motionKey="hush.rsvp" kind="pop" trigger={p.counts.yes}><Text style={[T.small, { marginTop: 8 }]}>{p.rsvps.filter(r => r.answer === 'yes').map(r => r.user?.name).join(', ') || 'No one confirmed yet'}</Text></Ev> : null}
      {ownOn && eventOn ? <Btn small icon="gift" style={{ marginTop: 10, alignSelf: 'flex-start' }} title={$t('app.own.event.open', 'Food, rides and who paid')} onPress={() => navigation.navigate('EventPlan', { id: p.id })} /> : null}
      {p.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B6.remove", "Remove")} onPress={() => act('DELETE', `/addons/b6/plans/${p.id}`, undefined, 'Removed')} style={{ marginTop: 8 }} /> : null}
    </Card></Ev>)}
    {d && !d.length ? <Empty text="No upcoming plans. Add the first one." /> : null}
  </Screen>{toast}</View>;
}
export const PlanBoard = withVault('PlanBoard', PlanBoardScreen);

// ---------------- Birthday Buddy ----------------
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
type Bdays = { upcoming: { user: U; month: number; day: number; mine: boolean; inDays: number }[]; mine: { month: number; day: number } | null };
function BirthdayBuddyScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Bdays>(cid ? `/addons/b6/convs/${cid}/birthdays` : null);
  const [month, setMonth] = useState(0); const [day, setDay] = useState(''); const act = useAct(reload, show);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.birthday_buddy", "Birthday Buddy")} sub={$t("app.screens.extras.B6.share_your_birthday_with_this_chat_the_g", "Share your birthday with this chat — the group gets a heads-up the day before")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Text style={T.body}>{d.mine ? `Your birthday here: ${d.mine.day} ${MONTHS[d.mine.month - 1]}` : 'You haven’t shared your birthday with this chat.'}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: S.md }}>
          {MONTHS.map((m, i) => <Chip key={m} label={m} active={month === i + 1} onPress={() => setMonth(i + 1)} />)}
        </View>
        <Field label={$t("app.screens.extras.B6.day", "Day")} value={day} onChangeText={t => setDay(t.replace(/\D/g, '').slice(0, 2))} keyboardType="number-pad" placeholder="14" />
        <Btn title={d.mine ? 'Update birthday' : 'Share birthday'} icon="gift" disabled={!month || !day}
          onPress={() => act('PUT', `/addons/b6/convs/${cid}/birthdays`, { month, day: +day }, 'Saved')} />
        {d.mine ? <Btn small kind="ghost" title={$t("app.screens.extras.B6.stop_sharing", "Stop sharing")} onPress={() => act('DELETE', `/addons/b6/convs/${cid}/birthdays`, undefined, 'Removed')} style={{ marginTop: 8 }} /> : null}
      </Card>
      <Text style={[T.h3, { marginTop: S.lg }]}>{$t("app.screens.extras.B6.upcoming", "Upcoming")}</Text>
      {d.upcoming.map(b => <Card key={b.user?.id} style={{ marginTop: S.sm }}>
        <View style={{ flexDirection: 'row', alignItems: 'center' }}>
          <Text style={[T.body, { flex: 1 }]}>{b.user?.name}{b.mine ? ' (you)' : ''} · {b.day} {MONTHS[b.month - 1]}</Text>
          <Ev motionKey="hush.r72_hush_extras_birthday_reminder_soft" kind="rise" when={b.inDays <= 1}><Tag label={b.inDays === 0 ? 'TODAY' : b.inDays === 1 ? 'TOMORROW' : `IN ${b.inDays} DAYS`} color={b.inDays <= 1 ? C.pink : C.violet} /></Ev>
        </View>
      </Card>)}
      {!d.upcoming.length ? <Empty text="No birthdays shared in this chat yet." /> : null}
    </>}
  </Screen>{toast}</View>;
}
export const BirthdayBuddy = withVault('BirthdayBuddy', BirthdayBuddyScreen);

// ---------------- Ride Rota ----------------
type Ride = { id: string; dest: string; leavesAt: number; seats: number; left: number; closed: boolean; driver: U; isDriver: boolean; riding: boolean; riders: U[] };
function RideRotaScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Ride[]>(cid ? `/addons/b6/convs/${cid}/rides` : null);
  const [dest, setDest] = useState(''); const [at, setAt] = useState(''); const [seats, setSeats] = useState('3'); const act = useAct(reload, show);
  const add = () => { const t = parseWhen(at, 18); if (isNaN(t)) return show('Use the format 24-12-2026 08:30', 'err');
    act('POST', `/addons/b6/convs/${cid}/rides`, { dest: dest.trim(), leavesAt: t, seats: +seats || 0 }, 'Trip posted').then(() => { setDest(''); setAt(''); }); };
  const ride = (r: Ride, action: string, ok: string) => act('POST', `/addons/b6/rides/${r.id}`, { action }, ok);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.ride_rota", "Ride Rota")} sub={$t("app.screens.extras.B6.who_s_driving_and_who_s_in_the_car", "Who’s driving, and who’s in the car")} />
    <Card>
      <Field label={$t("app.screens.extras.B6.going_to", "Going to")} value={dest} onChangeText={setDest} maxLength={120} placeholder={$t("app.screens.extras.B6.office_airport_nandi_hills", "Office / Airport / Nandi Hills")} />
      <Field label={$t("app.screens.extras.B6.leaving_dd_mm_yyyy_hh_mm", "Leaving (DD-MM-YYYY HH:MM)")} value={at} onChangeText={setAt} placeholder="24-12-2026 08:30" autoCapitalize="none" />
      <Field label={$t("app.screens.extras.B6.free_seats", "Free seats")} value={seats} onChangeText={t => setSeats(t.replace(/\D/g, '').slice(0, 2))} keyboardType="number-pad" />
      <Btn title={$t("app.screens.extras.B6.i_m_driving", "I’m driving")} icon="compass" disabled={!dest.trim() || !at.trim() || !+seats} onPress={add} />
    </Card>
    <LiftDoor parcel={false} />
    {!d ? <Wait err={err} retry={reload} /> : d.map(r => <Ev key={r.id} motionKey="hush.r72_hush_extras_ride_rota_next_slide" kind="slide"><Card style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{r.dest}</Text>
        <Tag label={r.closed ? 'CLOSED' : `${r.left}/${r.seats} FREE`} color={r.closed ? C.inkSoft : r.left ? C.money : C.pink} /></View>
      <Text style={[T.small, { marginTop: 2 }]}>{when(r.leavesAt)} · {r.driver?.name} {$t("app.screens.extras.B6.driving", "driving")}</Text>
      <Text style={[T.small, { marginTop: 6 }]}>{r.riders.length ? `Riding: ${r.riders.map(x => x?.name).join(', ')}` : 'No riders yet'}</Text>
      {r.closed ? null : r.isDriver ? <Btn small kind="ink" title={$t("app.screens.extras.B6.close_trip", "Close trip")} onPress={() => ride(r, 'close', 'Trip closed')} style={{ marginTop: 8 }} />
        : r.riding ? <Btn small kind="ghost" title={$t("app.screens.extras.B6.give_up_my_seat", "Give up my seat")} onPress={() => ride(r, 'release', 'Seat released')} style={{ marginTop: 8 }} />
        : <Btn small title={$t("app.screens.extras.B6.claim_a_seat", "Claim a seat")} disabled={!r.left} onPress={() => ride(r, 'claim', 'Seat claimed')} style={{ marginTop: 8 }} />}
    </Card></Ev>)}
    {d && !d.length ? <Empty text="No trips yet. Driving somewhere? Post it." /> : null}
  </Screen>{toast}</View>;
}
export const RideRota = withVault('RideRota', RideRotaScreen);

// ---------------- Decision Dice ----------------
type Dice = { id: string; question: string; createdBy: U; mine: boolean; myVote: number | null; options: { i: number; text: string; votes: number }[]; result: number | null; resultText: string | null; method: string; settledAt: number | null; at: number };
function DecisionDiceScreen({ route }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Dice[]>(cid ? `/addons/b6/convs/${cid}/dice` : null);
  const [q, setQ] = useState(''); const [opts, setOpts] = useState(''); const act = useAct(reload, show);
  const list = opts.split('\n').map(s => s.trim()).filter(Boolean);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.decision_dice", "Decision Dice")} sub={$t("app.screens.extras.B6.vote_it_out_or_let_the_dice_decide", "Vote it out — or let the dice decide")} />
    <Card>
      <Field label={$t("app.screens.extras.B6.question", "Question")} value={q} onChangeText={setQ} maxLength={120} placeholder={$t("app.screens.extras.B6.where_do_we_eat", "Where do we eat?")} />
      <Field label={$t("app.screens.extras.B6.options_one_per_line", "Options (one per line)")} value={opts} onChangeText={setOpts} multiline placeholder={'Dosa\nPizza\nMomos'} />
      <Btn title={$t("app.screens.extras.B6.ask_the_chat", "Ask the chat")} icon="bolt" disabled={!q.trim() || list.length < 2}
        onPress={() => act('POST', `/addons/b6/convs/${cid}/dice`, { question: q.trim(), options: list }, 'Posted').then(() => { setQ(''); setOpts(''); })} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.map(x => { const total = x.options.reduce((a, o) => a + o.votes, 0); return <Card key={x.id} style={{ marginTop: S.md }}>
      <Text style={T.h3}>{x.question}</Text>
      <Text style={[T.small, { marginTop: 2 }]}>{x.createdBy?.name} · {ago(x.at)}</Text>
      {x.result !== null ? <View style={{ marginTop: 10 }}><Tag label={x.method === 'roll' ? 'ROLLED' : 'VOTED'} color={noGreen("#0D795C")} /><Text style={[T.h2, { marginTop: 6 }]}>{x.resultText}</Text></View> : null}
      {x.options.map(o => <Pressable key={o.i} disabled={x.result !== null} onPress={() => act('POST', `/addons/b6/dice/${x.id}/vote`, { option: o.i })}
        accessibilityRole="radio" accessibilityState={{ selected: x.myVote === o.i }} style={{ marginTop: 10 }}>
        <View style={{ flexDirection: 'row' }}><Text style={[T.body, { flex: 1, fontWeight: x.myVote === o.i || x.result === o.i ? '800' : '400' }]}>{x.myVote === o.i ? '● ' : '○ '}{o.text}</Text><Text style={T.small}>{o.votes}</Text></View>
        <Bar pct={total ? (100 * o.votes) / total : 0} color={x.result === o.i ? C.money : C.violet} />
      </Pressable>)}
      {x.mine && x.result === null ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 12 }}>
        <Btn small kind="ink" title={$t("app.screens.extras.B6.settle_by_votes", "Settle by votes")} disabled={!total} onPress={() => act('POST', `/addons/b6/dice/${x.id}/settle`, { method: 'vote' }, 'Decided')} />
        <Btn small title={$t("app.screens.extras.B6.roll_the_dice", "Roll the dice")} onPress={() => act('POST', `/addons/b6/dice/${x.id}/settle`, { method: 'roll' }, 'Rolled!')} />
      </View> : null}
    </Card>; })}
    {d && !d.length ? <Empty text="Nothing to decide yet." /> : null}
  </Screen>{toast}</View>;
}
export const DecisionDice = withVault('DecisionDice', DecisionDiceScreen);

// ---------------- Gift Pool ----------------
type Gift = { id: string; forName: string; idea: string; target: number; currency: string; purchased: boolean; organiser: U; isOrganiser: boolean; pledged: number; pct: number; myPledge: number; pledges: { user: U; amount: number }[] };
function GiftPoolScreen({ route, navigation }: any) {
  const cid = route?.params?.convId; const { toast, show } = useToast(); const [d, err, reload] = useLoad<Gift[]>(cid ? `/addons/b6/convs/${cid}/gifts` : null);
  const [who, setWho] = useState(''); const [idea, setIdea] = useState(''); const [target, setTarget] = useState(''); const [pl, setPl] = useState<Record<string, string>>({});
  const act = useAct(reload, show);
  const make = () => { const minor = Math.round(parseFloat(target) * 100); if (!(minor > 0)) return show('Enter a target amount', 'err');
    act('POST', `/addons/b6/convs/${cid}/gifts`, { forName: who.trim(), idea: idea.trim(), target: minor }, 'Gift Pool started').then(() => { setWho(''); setIdea(''); setTarget(''); }); };
  const pledge = (g: Gift) => { const minor = Math.round(parseFloat(pl[g.id] ?? '0') * 100); if (!(minor >= 0)) return show('Enter an amount', 'err');
    act('POST', `/addons/b6/gifts/${g.id}/pledge`, { amount: minor }, minor ? 'Pledged' : 'Pledge withdrawn').then(() => setPl({ ...pl, [g.id]: '' })); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B6.gift_pool", "Gift Pool")} sub={$t("app.screens.extras.B6.chip_in_on_a_group_gift_pledges_only_no_", "Chip in on a group gift — pledges only, no money moves here")} />
    <Card>
      <Field label={$t("app.screens.extras.B6.gift_for", "Gift for")} value={who} onChangeText={setWho} maxLength={80} placeholder={$t("app.screens.extras.B6.aarav", "Aarav")} />
      <Field label={$t("app.screens.extras.B6.idea", "Idea")} value={idea} onChangeText={setIdea} maxLength={140} placeholder={$t("app.screens.extras.B6.noise_cancelling_headphones", "Noise-cancelling headphones")} />
      <Field label={$t("app.screens.extras.B6.target", "Target (₹)")} value={target} onChangeText={setTarget} keyboardType="decimal-pad" placeholder="3000" />
      <Btn title={$t("app.screens.extras.B6.start_pool", "Start pool")} icon="gift" disabled={!who.trim() || !target.trim()} onPress={make} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : d.map(g => <Card key={g.id} style={{ marginTop: S.md }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={[T.h3, { flex: 1 }]}>{$t("app.screens.extras.B6.for", "For")} {g.forName}</Text>
        {g.purchased ? <Tag label={$t("app.screens.extras.B6.bought", "BOUGHT")} color={noGreen("#0D795C")} /> : <Tag label={`${g.pct}%`} />}</View>
      {g.idea ? <Text style={[T.small, { marginTop: 2 }]}>{g.idea}</Text> : null}
      <Text style={[T.body, { marginTop: 8 }]}>{cur(g.pledged, g.currency)} {$t("app.screens.extras.B6.of", "of")} {cur(g.target, g.currency)}</Text>
      <Ev motionKey="hush.r72_squad_moods_hoods_pool_jar_fill" kind="rise" trigger={g.pct}><Bar pct={g.pct} color={g.purchased ? C.money : C.violet} /></Ev>
      <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.extras.B6.organised_by", "Organised by")} {g.organiser?.name}{g.pledges.length ? ` · ${g.pledges.map(p => `${p.user?.name} ${cur(p.amount, g.currency)}`).join(', ')}` : ''}</Text>
      {!g.purchased ? <View style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-end', marginTop: 8 }}>
        <View style={{ flex: 1 }}><Field value={pl[g.id] ?? ''} onChangeText={t => setPl({ ...pl, [g.id]: t })} keyboardType="decimal-pad" placeholder={g.myPledge ? `Yours: ${(g.myPledge / 100).toFixed(0)} — 0 to withdraw` : 'Your pledge'} /></View>
        <Btn small title={$t("app.screens.extras.B6.pledge", "Pledge")} disabled={!(pl[g.id] ?? '').trim()} onPress={() => pledge(g)} style={{ marginBottom: 12 }} />
      </View> : null}
      {!g.isOrganiser ? <Btn small kind="ghost" icon="flag" title={$t("app.screens.extras.B6.report", "Report")} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'giftpool', id: g.id } })} /> : null}
      {g.isOrganiser && !g.purchased ? <Btn small kind="ink" title={$t("app.screens.extras.B6.mark_as_bought", "Mark as bought")} onPress={() => act('POST', `/addons/b6/gifts/${g.id}/purchased`, undefined, 'Marked bought')} /> : null}
    </Card>)}
    {d && !d.length ? <Empty text="No gift pools in this chat yet." /> : null}
  </Screen>{toast}</View>;
}
export const GiftPool = withVault('GiftPool', GiftPoolScreen);

export const SCREENS: Record<string, React.ComponentType<any>> = { CheckInCircle, PlanBoard, BirthdayBuddy, RideRota, DecisionDice, GiftPool };
export const ENTRIES: AddonEntry[] = [
  { route: 'CheckInCircle', title: 'Check-in Circle', sub: 'A daily mood check-in for group chats', icon: 'smile', module: 'hush', flag: 'hush.checkInCircle', needsConv: true },
  { route: 'PlanBoard', title: 'Plan Board', sub: 'Shared plans with RSVPs', icon: 'calendar', module: 'hush', flag: 'hush.planBoard', needsConv: true },
  { route: 'BirthdayBuddy', title: 'Birthday Buddy', sub: 'Never miss a birthday in the chat', icon: 'gift', module: 'hush', flag: 'hush.birthdayBuddy', needsConv: true },
  { route: 'RideRota', title: 'Ride Rota', sub: 'Who’s driving and who’s riding', icon: 'compass', module: 'hush', flag: 'hush.rideRota', needsConv: true },
  { route: 'DecisionDice', title: 'Decision Dice', sub: 'Vote or roll to decide', icon: 'bolt', module: 'hush', flag: 'hush.decisionDice', needsConv: true },
  { route: 'GiftPool', title: 'Gift Pool', sub: 'Pledge toward a group gift', icon: 'heart', module: 'hush', flag: 'hush.giftPool', needsConv: true },
];

import { vsp } from '../../theme/tokens';
import { ListLoading, EmptyNote } from '../../components/ListStates';
import { t as $t, useSwitch } from '../../lib/config';
import { nextStep } from '../../lib/nextStep';
import { Mo } from '../../lib/motionKit';
import { usePulled } from '../../lib/usePulled';
import { ReportFlag } from '../../components/ReportFlag';
import { CollapsibleSection } from '../../components/Collapsible';
// Add-on batch 10 (Glow): Sunrise Notes · Remix Relay · Neighbour Nod · Creator Polls Board · Compliment Cards · Event Countdowns.
// Every screen talks to /addons/b10/* — the server enforces each switch (addons.glow.*), privacy, blocks and every limit.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T, vfs } from '../../theme/tokens';
import { Screen, Header, Card, Row, Section, Btn, Field, Chip, Tag, Bar, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { ago } from '../../lib/util';
import { parseWhen } from '../../lib/whenField';
import { Ev } from '../../lib/motionEvent';
import { dateTime } from '../../lib/locale';
import { count } from '../../lib/plural';

type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B10.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ListLoading style={{ marginTop: 30 }} />;
const Empty = ({ text, action, onAction }: { text: string; action?: string; onAction?: () => void }) => <EmptyNote text={text} action={action} onAction={onAction} />;
function useAct(show: (m: string, k?: 'ok' | 'err') => void, after: () => void) {
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, ok?: string) => { setBusy(true); try { await fn(); after(); if (ok) show(ok); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { busy, run };
}
const when = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const nm = (x: U) => x?.name ?? 'Someone';
const SmallTag = ({ label, onPress, on }: { label: string; onPress: () => void; on?: boolean }) =>
  <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress}><Tag label={label} color={on ? C.violet : C.inkSoft} bg={on ? C.violetSoft : C.track} /></Pressable>;

// ---------------- Sunrise Notes ----------------
type Sun = { id: string; text: string; showAt: number; hideAt: number; at: number; state: 'scheduled' | 'live' | 'faded'; user?: U };
const SUN_TIMES = ['05:30', '06:00', '06:15', '06:30', '07:00', '07:30'];
export function SunriseNotes() {
  const { toast, show } = useToast();
  const [d, err, reload] = useLoad<{ scheduled: Sun[]; live: Sun[]; faded: Sun[]; maxPending: number }>('/addons/b10/sunrise');
  const [f, fErr, reloadF] = useLoad<Sun[]>('/addons/b10/sunrise/following');
  const { busy, run } = useAct(show, () => { reload(); reloadF(); });
  const [txt, setTxt] = useState(''); const [time, setTime] = useState('06:00');
  const valid = /^0[4-8]:[0-5]\d$/.test(time);
  const del = (n: Sun) => <SmallTag label={$t("app.screens.extras.B10.remove", "Remove")} onPress={() => !busy && run(() => call('DELETE', `/addons/b10/sunrise/${n.id}`), 'Removed')} />;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.sunrise_notes", "Sunrise Notes")} sub={$t("app.screens.extras.B10.write_tonight_it_appears_on_your_profile", "Write tonight — it appears on your profile at tomorrow's sunrise for 24 hours")} />
    <Card>
      <Field label={$t("app.screens.extras.B10.your_note_for_the_morning", "Your note for the morning")} value={txt} onChangeText={setTxt} multiline maxLength={200} placeholder={$t("app.screens.extras.B10.something_to_wake_up_to", "Something to wake up to")} />
      <Text style={T.tiny}>{$t("app.screens.extras.B10.sunrise_time_your_local_time", "SUNRISE TIME (YOUR LOCAL TIME)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{SUN_TIMES.map(t => <Chip key={t} label={t} active={time === t} onPress={() => setTime(t)} />)}</View>
      <Field label={$t("app.screens.extras.B10.or_type_a_time_04_00_08_59", "Or type a time 04:00–08:59")} value={time} onChangeText={setTime} maxLength={5} autoCapitalize="none" placeholder="06:00" />
      <Btn title={busy ? 'Scheduling…' : 'Schedule for tomorrow'} disabled={busy || !txt.trim() || !valid}
        onPress={() => run(() => call('POST', '/addons/b10/sunrise', { text: txt.trim(), time, tzOffset: -new Date().getTimezoneOffset() }).then(() => setTxt('')), 'Scheduled for sunrise')} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="SunriseNotes" id="waiting" index={0} title={`Waiting for sunrise (${d.scheduled.length + d.live.length}/${d.maxPending})`}><Card>
        {d.scheduled.map(n => <Ev key={n.id} motionKey="hush.r72_squad_moods_hoods_note_unfold_morning" kind="rise"><Row icon="clock" title={n.text} sub={`Shows ${when(n.showAt)}`} right={del(n)} /></Ev>)}
        {d.live.map(n => <Row key={n.id} icon="spark" title={n.text} sub={`On your profile until ${when(n.hideAt)}`} right={del(n)} />)}
        {!d.scheduled.length && !d.live.length ? <Empty text="Nothing scheduled — write one for tomorrow morning." /> : null}
      </Card></CollapsibleSection>
      {d.faded.length ? <CollapsibleSection screen="SunriseNotes" id="faded" index={1} title={$t("app.screens.extras.B10.faded", "Faded")}><Card>{d.faded.map(n => <Row key={n.id} icon="archive" title={n.text} sub={when(n.showAt)} />)}</Card></CollapsibleSection> : null}
    </>}
    <CollapsibleSection screen="SunriseNotes" id="this-morning-from-people-you-follow" index={2} title={$t("app.screens.extras.B10.this_morning_from_people_you_follow", "This morning from people you follow")}><Card>
      {!f ? <Wait err={fErr} retry={reloadF} /> : f.length ? f.map(n => <Row key={n.id} icon="spark" title={n.text} sub={`${nm(n.user ?? null)} · ${ago(n.showAt)}`} />) : <Empty text="No sunrise notes from people you follow right now." />}
    </Card></CollapsibleSection>
  </Screen>{toast}</View>;
}

// ---------------- Remix Relay ----------------
type Link = { id: string; position: number; at: number; mine: boolean; user: U; line: string };
type Relay = { id: string; title: string; owner: U; mineRelay: boolean; maxLinks: number; count: number; status: 'open' | 'closed'; at: number; joined: boolean; canAdd: boolean; lastLine: string | null; links?: Link[] };
export function RemixRelays({ navigation }: any) {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ open: Relay[]; closed: Relay[] }>('/addons/b10/relays'); const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ title: '', first: '', max: '8' });
  const max = parseInt(f.max, 10);
  const item = (r: Relay) => <Mo key={r.id} motionKey="glow.r72_glow_extras_relay_chain_link" trigger={r.count}><Row icon="link" title={r.title} sub={`${r.count}/${r.maxLinks} lines · ${nm(r.owner)}${r.lastLine ? ` · “${r.lastLine}”` : ''}`}
    right={r.canAdd ? <Tag label={$t("app.screens.extras.B10.your_turn", "YOUR TURN")} /> : undefined} onPress={() => navigation.navigate('RemixRelayChain', { id: r.id })} /></Mo>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.remix_relay", "Twist Relay")} sub={$t("app.screens.extras.B10.start_a_story_everyone_adds_one_line_con", "Start a story — everyone adds one line continuing the last")} />
    <Card>
      <Field label={$t("app.screens.extras.B10.relay_title", "Relay title")} value={f.title} onChangeText={v => setF({ ...f, title: v })} maxLength={80} placeholder={$t("app.screens.extras.B10.the_last_train_home", "The last train home")} />
      <Field label={$t("app.screens.extras.B10.first_line", "First line")} value={f.first} onChangeText={v => setF({ ...f, first: v })} maxLength={200} multiline placeholder={$t("app.screens.extras.B10.the_platform_was_empty_except_for_a_cat", "The platform was empty, except for a cat.")} />
      <Field label={$t("app.screens.extras.B10.most_lines_2", "Most lines (2+)")} value={f.max} onChangeText={v => setF({ ...f, max: v.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={3} />
      <Btn title={busy ? 'Starting…' : 'Start relay'} disabled={busy || f.title.trim().length < 3 || f.first.trim().length < 2 || !(max >= 2)}
        onPress={() => run(() => call<Relay>('POST', '/addons/b10/relays', { title: f.title.trim(), firstLine: f.first.trim(), maxLinks: max })
          .then(r => { setF({ title: '', first: '', max: '8' }); navigation.navigate('RemixRelayChain', { id: r.id }); }), 'Relay started')} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="RemixRelays" id="open-relays" index={0} title={$t("app.screens.extras.B10.open_relays", "Open relays")}><Card>{d.open.map(item)}{!d.open.length ? <Empty text="No open relays — start the first." /> : null}</Card></CollapsibleSection>
      {d.closed.length ? <CollapsibleSection screen="RemixRelays" id="finished" index={1} title={$t("app.screens.extras.B10.finished", "Finished")}><Card>{d.closed.map(item)}</Card></CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}
const LINES = ['#2A66FA', '#FFB21E', '#FF6A4D', '#6A4DFF'];      // the colour at the side of a line; it carries no meaning
export function RemixRelayChain({ route, navigation }: any) {
  const loop = useSwitch('loopLook');
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Relay>(id ? `/addons/b10/relays/${id}` : null); const { busy, run } = useAct(show, reload);
  const [line, setLine] = useState('');
  if (!id) return <Screen><Header title={$t("app.screens.extras.B10.relay", "Relay")} /><Card><Empty text="Open a relay from the list." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d?.title ?? 'Relay'} sub={d ? `${d.count}/${d.maxLinks} lines · started by ${nm(d.owner)}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }}>
        <Bar pct={Math.round(100 * d.count / d.maxLinks)} />
        <View style={{ marginTop: 8 }}><Tag label={d.status === 'open' ? 'OPEN' : 'CLOSED'} color={d.status === 'open' ? C.money : C.inkSoft} /></View>
      </Card>
      <CollapsibleSection screen="RemixRelayChain" id="the-chain" index={0} title={$t("app.screens.extras.B10.the_chain", "The chain")}><Card>
        {loop ? (d.links ?? []).map(l => <View key={l.id} style={{ flexDirection: 'row', gap: 12, marginBottom: 14 }}><View style={{ width: 6, borderRadius: 3, backgroundColor: LINES[l.position % LINES.length] }} />
          <View style={{ flex: 1 }}><Text style={{ color: C.inkSoft, fontSize: vfs(13) }}>{`${l.position} · ${l.user ? nm(l.user) : 'Hidden'}${l.mine ? ' (you)' : ''} · ${ago(l.at)}`}</Text><Text style={{ color: C.ink, fontSize: vfs(19), fontWeight: '600' }}>{l.line}</Text></View><ReportFlag id={`relayline:${l.id}`} mine={l.mine} /></View>)
        : (d.links ?? []).map(l => <Row key={l.id} icon="text" title={l.line} sub={`#${l.position} · ${l.user ? nm(l.user) : 'Hidden'}${l.mine ? ' (you)' : ''} · ${ago(l.at)}`} right={<ReportFlag id={`relayline:${l.id}`} mine={l.mine} />} />)}
      </Card></CollapsibleSection>
      {d.canAdd ? <Card style={{ marginTop: S.md }}>
        <Field label={$t("app.screens.extras.B10.continue_from_the_last_line", "Continue from the last line")} value={line} onChangeText={setLine} maxLength={200} multiline placeholder={$t("app.screens.extras.B10.and_then", "And then…")} />
        <Btn title={busy ? 'Adding…' : 'Add my line'} disabled={busy || line.trim().length < 2} onPress={() => run(() => call('POST', `/addons/b10/relays/${id}/links`, { line: line.trim() }).then(() => setLine('')), 'Line added')} />
      </Card> : <Card style={{ marginTop: S.md }}><Empty text={d.status === 'closed' ? 'This relay is finished.' : d.joined ? 'You\'ve added your line — watch it grow.' : 'This relay is full.'} /></Card>}
      {d.mineRelay ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {d.status === 'open' ? <Btn kind="ghost" title={$t("app.screens.extras.B10.close_relay", "Close relay")} disabled={busy} onPress={() => run(() => call('POST', `/addons/b10/relays/${id}/close`), 'Closed')} /> : null}
        <Btn kind="danger" title={$t("app.screens.extras.B10.delete", "Delete")} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b10/relays/${id}`).then(() => navigation.goBack()), 'Deleted')} />
      </View> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Neighbour Nod ----------------
type Nod = { area: string | null; neighbours: { user: U; nodded: boolean }[]; matches: { user: U; at: number }[]; waiting: number; nodsLeft: number };
export function NeighbourNod() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Nod>('/addons/b10/nod'); const { busy, run } = useAct(show, reload);
  const [area, setArea] = useState('');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.neighbour_nod", "Neighbour Nod")} sub={$t("app.screens.extras.B10.nod_at_someone_in_your_area_names_show_o", "Nod at someone in your area — names show only if you both nod")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Row icon="pin" title={d.area ? `Your area: ${d.area}` : 'No area set'} sub={$t("app.screens.extras.B10.area_shows_your_name", "People who set the same area see your name. Leave it any time.")} />
        <Field label={d.area ? 'Change area' : 'Your area'} value={area} onChangeText={setArea} maxLength={60} placeholder={$t("app.screens.extras.B10.indiranagar", "Indiranagar")} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          <Btn title={$t("app.screens.extras.B10.save_area", "Save area")} disabled={busy || area.trim().length < 2} onPress={() => run(() => call('PUT', '/addons/b10/nod/area', { area: area.trim() }).then(() => setArea('')), 'Area saved')} />
          {d.area ? <Btn kind="ghost" title={$t("app.screens.extras.B10.leave_area", "Leave area")} disabled={busy} onPress={() => run(() => call('DELETE', '/addons/b10/nod/area'), 'Left area')} /> : null}
        </View>
      </Card>
      {d.waiting ? <Card style={{ marginTop: S.md, backgroundColor: C.violetSoft }}><Text style={T.body}>{count(d.waiting, $t("app.screens.extras.B10.neighbour_has_one", "neighbour has"), $t("app.screens.extras.B10.neighbour_has_other", "neighbours have"))} {$t("app.screens.extras.B10.nodded_at_you_nod_back_if_it_s_them_you_", "nodded at you. Nod back — if it's them, you'll both see it.")}</Text></Card> : null}
      <CollapsibleSection screen="NeighbourNod" id="mutual-nods" index={0} title={$t("app.screens.extras.B10.mutual_nods", "Mutual nods")}><Card>
        {d.matches.map(m => <Row key={m.user?.id ?? m.at} icon="smile" title={nm(m.user)} sub={`${m.user?.handle ?? ''} · nodded ${ago(m.at)}`} />)}
        {!d.matches.length ? <Empty text="No mutual nods yet." /> : null}
      </Card></CollapsibleSection>
      <CollapsibleSection screen="NeighbourNod" id="neighbours" index={1} title={`Neighbours · ${count(d.nodsLeft, $t("app.screens.extras.B10.nod_one", "nod"), $t("app.screens.extras.B10.nod_other", "nods"))} left today`}><Card>
        {d.neighbours.map(n => <Row key={n.user?.id} icon="users" title={nm(n.user)} sub={n.nodded ? 'You nodded — they don\'t know it\'s you' : (n.user?.handle ?? '')}
          right={n.nodded ? <SmallTag label={$t("app.screens.extras.B10.take_back", "Take back")} onPress={() => !busy && n.user && run(() => call('DELETE', `/addons/b10/nod/${n.user!.id}`), 'Nod taken back')} />
            : <SmallTag on label={$t("app.screens.extras.B10.nod", "Nod")} onPress={() => !busy && n.user && run(() => call('POST', `/addons/b10/nod/${n.user!.id}`), 'Nod sent')} />} />)}
        {!d.neighbours.length ? <Empty text={d.area ? 'No one else has set this area yet.' : 'Set your area to see neighbours.'} /> : null}
      </Card></CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Creator Polls Board ----------------
type Poll = { id: string; creator: U; mine: boolean; question: string; options: string[]; tally: number[]; total: number; myVote: number | null; status: 'open' | 'closed'; outcome: string | null; at: number };
type Board = { creator: U; pinned: Poll[]; answered: Poll[] };
function PollCard({ p, busy, run, nav }: { p: Poll; busy: boolean; run: (fn: () => Promise<any>, ok?: string) => void; nav?: (id: string) => void }) {
  const [note, setNote] = useState('');
  return <Card style={{ marginBottom: S.md }}>
    <Pressable hitSlop={{ top: 14, bottom: 14, left: 12, right: 12 }} accessibilityRole="button" disabled={!nav || !p.creator} onPress={() => nav && p.creator && nav(p.creator.id)}><Text style={T.tiny}>{nm(p.creator).toUpperCase()}{p.mine ? ' · YOU' : ''}</Text></Pressable>
    <Text style={[T.h3, { marginTop: 4 }]}>{p.question}</Text>
    {p.options.map((o, i) => <View key={i} style={{ marginTop: 8 }}>
      <Text style={T.small}>{o} · {p.tally[i]}{p.myVote === i ? ' · your vote' : ''}</Text><Mo motionKey="glow.r72_glow_extras_poll_board_results_grow" trigger={p.total}><Bar pct={p.total ? Math.round(100 * p.tally[i] / p.total) : 0} /></Mo>
    </View>)}
    {p.status === 'open' && !p.mine ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
      {p.options.map((o, i) => <Chip key={i} label={o} active={p.myVote === i} onPress={() => !busy && run(() => call('POST', `/addons/b10/polls/${p.id}/vote`, { option: i }), 'Vote saved')} />)}
      {p.myVote !== null ? <Chip label={$t("app.screens.extras.B10.clear", "Clear")} onPress={() => !busy && run(() => call('DELETE', `/addons/b10/polls/${p.id}/vote`))} /> : null}
    </View> : null}
    <ReportFlag id={`poll:${p.id}`} mine={p.mine} />{p.outcome ? <Card style={{ marginTop: 10, backgroundColor: C.violetSoft }}><Text style={T.tiny}>{$t("app.screens.extras.B10.outcome", "OUTCOME")}</Text><Text style={T.body}>{p.outcome}</Text></Card> : null}
    {p.mine && p.status === 'open' ? <View style={{ marginTop: 10 }}>
      <Field label={$t("app.screens.extras.B10.outcome_note_closes_voting", "Outcome note (closes voting)")} value={note} onChangeText={setNote} maxLength={300} placeholder={$t("app.screens.extras.B10.you_voted_here_s_what_happens_next", "You voted — here's what happens next")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        <Btn small title={$t("app.screens.extras.B10.post_outcome", "Post outcome")} disabled={busy || note.trim().length < 3} onPress={() => run(() => call('POST', `/addons/b10/polls/${p.id}/outcome`, { note: note.trim() }).then(() => setNote('')), 'Outcome posted')} />
        <Btn small kind="danger" title={$t("app.screens.extras.B10.remove", "Remove")} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b10/polls/${p.id}`), 'Removed')} />
      </View>
    </View> : null}
  </Card>;
}
export function CreatorPollsBoard({ navigation }: any) {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ mine: Board; following: Poll[]; maxPinned: number }>('/addons/b10/polls'); const { busy, run } = useAct(show, reload);
  const [q, setQ] = useState(''); const [opts, setOpts] = useState(['', '']);
  const clean = opts.map(o => o.trim()).filter(Boolean);
  const nav = (id: string) => navigation.navigate('CreatorPollsOf', { id });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.creator_polls_board", "Creator Polls Board")} sub={$t("app.screens.extras.B10.pin_open_questions_for_your_community_th", "Pin open questions for your community — then post what you decided")} />
    <Card>
      <Field label={$t("app.screens.extras.B10.question", "Question")} value={q} onChangeText={setQ} maxLength={200} placeholder={$t("app.screens.extras.B10.what_should_my_next_series_be_about", "What should my next series be about?")} />
      {opts.map((o, i) => <Field key={i} label={`Option ${i + 1}`} value={o} maxLength={40} onChangeText={v => setOpts(opts.map((x, j) => j === i ? v : x))} />)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {opts.length < 4 ? <Btn small kind="ghost" title={$t("app.screens.extras.B10.add_option", "Add option")} onPress={() => setOpts([...opts, ''])} /> : null}
        {opts.length > 2 ? <Btn small kind="ghost" title={$t("app.screens.extras.B10.remove_option", "Remove option")} onPress={() => setOpts(opts.slice(0, -1))} /> : null}
      </View>
      <Btn title={busy ? 'Pinning…' : 'Pin question'} style={{ marginTop: 8 }} disabled={busy || q.trim().length < 5 || clean.length < 2}
        onPress={() => run(() => call('POST', '/addons/b10/polls', { question: q.trim(), options: clean }).then(() => { setQ(''); setOpts(['', '']); }), 'Question pinned')} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="CreatorPollsBoard" id="your-pinned" index={0} title={`Your pinned questions (${d.mine.pinned.length}/${d.maxPinned})`}>
        {d.mine.pinned.map(p => <PollCard key={p.id} p={p} busy={busy} run={run} />)}
        {!d.mine.pinned.length ? <Card><Empty text="Nothing pinned — ask your community something." /></Card> : null}
      </CollapsibleSection>
      {d.mine.answered.length ? <CollapsibleSection screen="CreatorPollsBoard" id="you-answered" index={1} title={$t("app.screens.extras.B10.you_answered", "You answered")}>{d.mine.answered.map(p => <PollCard key={p.id} p={p} busy={busy} run={run} />)}</CollapsibleSection> : null}
      <CollapsibleSection screen="CreatorPollsBoard" id="from-creators-you-follow" index={2} title={$t("app.screens.extras.B10.from_creators_you_follow", "From creators you follow")}>
        {d.following.map(p => <PollCard key={p.id} p={p} busy={busy} run={run} nav={nav} />)}
        {!d.following.length ? <Card><Empty text="No open questions from people you follow." /></Card> : null}
      </CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}
export function CreatorPollsOf({ route }: any) {
  const id = (route?.params?.id as string | undefined) ?? 'me';
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Board>(`/addons/b10/polls/u/${id}`); const { busy, run } = useAct(show, reload);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.polls_board", "Polls Board")} sub={d ? `${nm(d.creator)}'s questions` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="CreatorPollsOf" id="pinned" index={0} title={$t("app.screens.extras.B10.pinned", "Pinned")}>{d.pinned.map(p => <PollCard key={p.id} p={p} busy={busy} run={run} />)}{!d.pinned.length ? <Card><Empty text="No open questions." /></Card> : null}</CollapsibleSection>
      {d.answered.length ? <CollapsibleSection screen="CreatorPollsOf" id="answered" index={1} title={$t("app.screens.extras.B10.answered", "Answered")}>{d.answered.map(p => <PollCard key={p.id} p={p} busy={busy} run={run} />)}</CollapsibleSection> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Compliment Cards ----------------
type CardT = { id: string; template: string; templateLabel: string; message: string; status: 'pending' | 'shown' | 'hidden'; at: number; from: U; to: U; incoming: boolean; outgoing: boolean };
const CARD_HUE: Record<string, string> = { sunbeam: '#FFF4D6', northstar: '#E6ECFF', wildflower: '#FDE8F1', anchor: '#E3F4EE', firefly: '#F3F9D2', compass: '#EFEAFE' };
const CardFace = ({ c }: { c: CardT }) => <View style={{ backgroundColor: CARD_HUE[c.template] ?? C.violetSoft, borderRadius: 14, padding: vsp(12), marginTop: 8 }}>
  <Text style={T.tiny}>{c.templateLabel.toUpperCase()}</Text><Text style={[T.body, { marginTop: 4 }]}>{c.message}</Text>
  <Text style={[T.small, { marginTop: 4 }]}>{c.incoming ? `from ${nm(c.from)}` : `to ${nm(c.to)}`} · {ago(c.at)}</Text></View>;
export function ComplimentCards({ navigation }: any) {
  const { toast, show } = useToast();
  const [d, err, reload] = useLoad<{ templates: { key: string; label: string }[]; inbox: CardT[]; sent: CardT[]; sendsLeft: number }>('/addons/b10/cards');
  const [fr, frErr, reloadFr] = useLoad<NonNullable<U>[]>('/addons/b10/cards/friends');
  const { busy, run } = useAct(show, reload);
  const [to, setTo] = useState<string | null>(null); const [tpl, setTpl] = useState('sunbeam'); const [msg, setMsg] = useState('');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.compliment_cards", "Compliment Cards")} sub={$t("app.screens.extras.B10.send_a_friend_a_card_they_choose_whether", "Send a friend a card — they choose whether to show it on their shelf")} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card>
        <Text style={T.tiny}>{$t("app.screens.extras.B10.to_a_friend", "TO A FRIEND")}</Text>
        {!fr ? (frErr ? <Btn small kind="ghost" title={$t("app.screens.extras.B10.reload_friends", "Reload friends")} onPress={reloadFr} /> : <ListLoading />)
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{fr.map(f => <Chip key={f.id} label={f.name} active={to === f.id} onPress={() => setTo(f.id)} />)}
            {!fr.length ? <Empty text="Add friends first — cards go to friends only." {...nextStep({ route: 'Friends', title: $t('app.next.friends', 'Find friends') })} /> : null}</View>}
        <Text style={T.tiny}>{$t("app.screens.extras.B10.card_design", "CARD DESIGN")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 8 }}>{d.templates.map(t => <Chip key={t.key} label={t.label.split(' — ')[0]} active={tpl === t.key} onPress={() => setTpl(t.key)} />)}</View>
        <Text style={T.small}>{d.templates.find(t => t.key === tpl)?.label}</Text>
        <Field label={$t("app.screens.extras.B10.your_message", "Your message")} value={msg} onChangeText={setMsg} multiline maxLength={200} placeholder={$t("app.screens.extras.B10.what_you_love_about_them", "What you love about them")} />
        <Btn title={busy ? 'Sending…' : `Send card · ${d.sendsLeft} left today`} disabled={busy || !to || msg.trim().length < 2 || d.sendsLeft <= 0}
          onPress={() => run(() => call('POST', '/addons/b10/cards', { to, template: tpl, message: msg.trim() }).then(() => setMsg('')), 'Card sent')} />
      </Card>
      <Btn kind="ghost" title={$t("app.screens.extras.B10.view_my_shelf", "View my shelf")} style={{ marginTop: S.md }} onPress={() => navigation.navigate('ComplimentShelf', { id: 'me' })} />
      <CollapsibleSection screen="ComplimentCards" id="cards-for-you" index={0} title={$t("app.screens.extras.B10.cards_for_you", "Cards for you")}><Card>
        {d.inbox.map(c => <View key={c.id} style={{ marginBottom: S.md }}><Mo motionKey="glow.r72_glow_extras_compliment_card_deal"><CardFace c={c} /></Mo>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
            <SmallTag on={c.status === 'shown'} label={c.status === 'shown' ? 'On shelf · take down' : 'Show on shelf'} onPress={() => !busy && run(() => call('POST', `/addons/b10/cards/${c.id}/shelf`, { show: c.status !== 'shown' }), c.status === 'shown' ? 'Taken down' : 'On your shelf')} />
            {c.status === 'pending' ? <SmallTag label={$t("app.screens.extras.B10.keep_private", "Keep private")} onPress={() => !busy && run(() => call('POST', `/addons/b10/cards/${c.id}/shelf`, { show: false }), 'Kept private')} /> : null}
            <SmallTag label={$t("app.screens.extras.B10.delete", "Delete")} onPress={() => !busy && run(() => call('DELETE', `/addons/b10/cards/${c.id}`), 'Deleted')} /><ReportFlag id={`card:${c.id}`} />
          </View></View>)}
        {!d.inbox.length ? <Empty text="No cards yet." /> : null}
      </Card></CollapsibleSection>
      <CollapsibleSection screen="ComplimentCards" id="you-sent" index={1} title={$t("app.screens.extras.B10.you_sent", "You sent")}><Card>
        {d.sent.map(c => <View key={c.id}><CardFace c={c} /><Text style={[T.tiny, { marginTop: 4 }]}>{c.status === 'shown' ? 'ON THEIR SHELF' : c.status === 'hidden' ? 'KEPT PRIVATE' : 'NOT DECIDED YET'}</Text></View>)}
        {!d.sent.length ? <Empty text="You haven't sent any cards." /> : null}
      </Card></CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}
export function ComplimentShelf({ route }: any) {
  const id = (route?.params?.id as string | undefined) ?? 'me';
  const [d, err, reload] = useLoad<{ user: U; cards: CardT[] }>(`/addons/b10/cards/shelf/${id}`);
  return <Screen><Header title={$t("app.screens.extras.B10.compliment_shelf", "Compliment Shelf")} sub={d ? `Cards ${nm(d.user)} chose to show` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <Card>{d.cards.map(c => <CardFace key={c.id} c={c} />)}{!d.cards.length ? <Empty text="The shelf is empty." /> : null}</Card>}
  </Screen>;
}

// ---------------- Event Countdowns ----------------
type Cd = { id: string; title: string; eventAt: number; owner: U; mine: boolean; subscribers: number; subscribed: boolean; past: boolean; reminded: boolean };
const left = (t: number) => { const ms = t - Date.now(); if (ms <= 0) return 'Happening now'; const d = Math.floor(ms / 86_400_000), h = Math.floor(ms % 86_400_000 / 3_600_000), m = Math.floor(ms % 3_600_000 / 60_000); return d ? `${d}d ${h}h to go` : h ? `${h}h ${m}m to go` : `${m}m to go`; };
export function EventCountdowns() {
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<{ mine: Cd[]; subscribed: Cd[]; discover: Cd[]; max: number }>('/addons/b10/countdowns'); const { busy, run } = useAct(show, reload);
  const [title, setTitle] = useState(''); const [date, setDate] = useState(''); const [asked, setAsked] = useState<string | null>(null);   // the reminder just asked for
  useEffect(() => { if (!asked) return; const t = setTimeout(() => setAsked(null), 1500); return () => clearTimeout(t); }, [d]);   // once, after the list has reloaded: reopening the section doesn't play it again
  const at = parseWhen(date, 18);
  const sub = (c: Cd) => <ReportFlag id={`countdown:${c.id}`}><SmallTag on={c.subscribed} label={c.subscribed ? 'Subscribed' : 'Remind me'} onPress={() => !busy && run(() => call('POST', `/addons/b10/countdowns/${c.id}/subscribe`).then(() => setAsked(c.subscribed ? null : c.id)), c.subscribed ? 'Unsubscribed' : 'We\'ll remind you the day before')} /></ReportFlag>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B10.event_countdowns", "Event Countdowns")} sub={$t("app.screens.extras.B10.count_down_to_your_events_subscribers_ge", "Count down to your events — subscribers get a push the day before")} />
    <Card>
      <Field label={$t("app.screens.extras.B10.event", "Event")} value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.extras.B10.album_drop", "Album drop")} />
      <Field label={$t("app.screens.extras.B10.date_time_dd_mm_yyyy_hh_mm", "Date & time (DD-MM-YYYY HH:MM)")} value={date} onChangeText={setDate} maxLength={16} autoCapitalize="none" placeholder="24-12-2026 19:00" />
      <Btn title={busy ? 'Creating…' : 'Start countdown'} disabled={busy || title.trim().length < 2 || isNaN(at)}
        onPress={() => run(() => call('POST', '/addons/b10/countdowns', { title: title.trim(), eventAt: at }).then(() => { setTitle(''); setDate(''); }), 'Countdown started')} />
    </Card>
    {!d ? <Wait err={err} retry={reload} /> : <>
      <CollapsibleSection screen="EventCountdowns" id="your-countdowns" index={0} title={`Your countdowns (${d.mine.filter(c => !c.past).length}/${d.max})`}><Card>
        {d.mine.map(c => <Ev key={c.id} motionKey="hush.event_countdown" kind="rise"><Row icon="calendar" title={c.title} sub={`${left(c.eventAt)} · ${when(c.eventAt)} · ${c.subscribers} subscribed`}
          right={<SmallTag label={$t("app.screens.extras.B10.delete", "Delete")} onPress={() => !busy && run(() => call('DELETE', `/addons/b10/countdowns/${c.id}`), 'Deleted')} />} /></Ev>)}
        {!d.mine.length ? <Empty text="No countdowns yet." /> : null}
      </Card></CollapsibleSection>
      <CollapsibleSection screen="EventCountdowns" id="you-re-subscribed" index={1} title={$t("app.screens.extras.B10.you_re_subscribed", "You're subscribed")}><Card>
        {d.subscribed.map(c => <Row key={c.id} icon="bell" title={c.title} sub={`${nm(c.owner)} · ${left(c.eventAt)}`} right={<Ev motionKey="hush.event_reminder" kind="pop" when={asked === c.id}>{sub(c)}</Ev>} />)}
        {!d.subscribed.length ? <Empty text="Subscribe to a countdown to get a reminder." /> : null}
      </Card></CollapsibleSection>
      <CollapsibleSection screen="EventCountdowns" id="from-people-you-follow" index={2} title={$t("app.screens.extras.B10.from_people_you_follow", "From people you follow")}><Card>
        {d.discover.map(c => <Row key={c.id} icon="clock" title={c.title} sub={`${nm(c.owner)} · ${left(c.eventAt)} · ${when(c.eventAt)}`} right={sub(c)} />)}
        {!d.discover.length ? <Empty text="No upcoming events from people you follow." /> : null}
      </Card></CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}

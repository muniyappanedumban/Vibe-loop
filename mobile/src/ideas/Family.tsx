// The family pages: medicine and "I reached home" (#7 elderCare), the Grandparents' story book (#21 storyBook), a memory capsule for two (#10 capsulePair) and
// skill swap pairs (#9 skillPairs). All OFF. A medicine's name is seen by its owner only; the people they picked see hours and ticks.
import { DayField } from '../components/DayField';
import React, { useEffect, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { notify } from '../lib/dialog';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { showUrl } from '../lib/showUrl';
import { setElderReminders } from '../lib/elderReminders';
import { clockTime, date, dateTime } from '../lib/locale';
import { AudioPlayer } from '../components/AudioPlayer';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { useFriends } from '../screens/planShare';
import { Btn, Card, Chip, Field, LoadState, Row, Segmented, Tag, ToggleRow } from '../components/UI';
import { C, R, S, T } from '../theme/tokens';
import { bookHtml } from './rules';
import { SlideBar } from '../components/SlideBar';
import { CapsuleShell, Gathering } from '../components/engines/CapsuleShell';
import { useEngineValues } from '../lib/socialEngines';
import { Head, line, Note, Page, Person, Sure, useDo, useRead, wrap, type Who } from './kit';
import { HandyRow } from '../handy/Row';

const K = 'app.ideas.Family.';
/** Pick from my friends. Nobody else can be chosen: the server asks the same. */
function Friends({ value, most, onChange }: { value: string[]; most: number; onChange: (v: string[]) => void }) {
  const { list, err, again } = useFriends(true); if (!list) return <LoadState loading={!err} err={err} onRetry={again} />;
  if (!list.length) return <Note>{$t(K + 'no_friends', 'Add friends in Hush first.')}</Note>;
  return <View style={wrap}>{list.slice(0, 60).map(f => <Chip key={f.id} label={f.name} active={value.includes(f.id)} onPress={() => onChange(value.includes(f.id) ? value.filter(x => x !== f.id) : most === 1 ? [f.id] : value.length >= most ? value : [...value, f.id])} />)}</View>;
}

// ---------------------------------------------------------------- 7 medicine and home
type Med = { id?: string; name: string; times: string[] };
type Care = { meds: Med[]; watchers: Who[]; tellLate: boolean; today: { medId: string; time: string; took: number | null; name: string }[]; homeAt: number | null; lateMinutes: number };
const TIMES = ['08:00', '13:00', '20:00'];
const say = (hhmm: string) => { const h = Number(hhmm.slice(0, 2)); return `${h % 12 || 12}:${hhmm.slice(3)} ${h < 12 ? 'am' : 'pm'}`; };

export function ElderCare({ route }: any) {
  const elder = useSwitch('elderMode'); const [tab, setTab] = useState<'me' | 'family'>(route?.params?.family || !elder ? 'family' : 'me');
  return <Page title={$t(K + 'care', 'Medicine and home')}>{elder ? <Segmented value={tab} onChange={setTab} options={[{ key: 'me', label: $t(K + 'mine', 'Mine') }, { key: 'family', label: $t(K + 'family', 'My family') }]} /> : null}
    {tab === 'me' && elder ? <MyCare /> : <FamilyCare />}<HandyRow sec="family" ids={['whose-turn-to-call', 'right-letter-size', 'what-do-i-call-them', 'fair-holidays']} /></Page>;
}
function MyCare() {
  const read = useRead<Care>('/me/elder/care'); const { run, busy, toast } = useDo(); const d = read.d; const [name, setName] = useState(''); const [times, setTimes] = useState<string[]>(['08:00']); const [own, setOwn] = useState(''); const [who, setWho] = useState<string[] | null>(null); const [rings, setRings] = useState(true);
  const hours = d ? d.meds.map(m => m.times.join()).join('|') : null; useEffect(() => { if (d) setElderReminders(d.meds).then(setRings); }, [hours]);
  const put = (b: object, ok?: string, then?: () => void) => run(() => call<Care>('PUT', '/me/elder/care', b), ok, x => { read.setD(x); then?.(); }); const plain = (m: Med) => ({ id: m.id, name: m.name, times: m.times });
  if (!d) return <LoadState loading={read.busy} err={read.err} onRetry={read.load} />;
  return <View style={{ gap: S.md }}>
    <Btn title={d.homeAt ? $t(K + 'home_at', 'I reached home, {t}').replace('{t}', clockTime(d.homeAt)) : $t(K + 'home', 'I reached home')} icon="home" disabled={busy} onPress={() => run(() => call<{ told: number }>('POST', '/me/elder/home'), $t(K + 'home_ok', 'Your family is told'), () => { void read.load(); })} />
    {d.today.map(x => <Card key={x.medId + x.time} style={{ gap: S.sm }}><Text style={T.h3}>{x.name}</Text><Note>{say(x.time)}{x.took ? ` · ${$t(K + 'took_at', 'taken {t}').replace('{t}', clockTime(x.took))}` : ''}</Note>
      <Btn kind={x.took ? 'ghost' : undefined} icon="check" title={x.took ? $t(K + 'undo', 'Not taken yet') : $t(K + 'took', 'I took it')} disabled={busy} onPress={() => run(() => call<Care>('POST', '/me/elder/took', { medId: x.medId, time: x.time, took: !x.took }), undefined, read.setD)} /></Card>)}
    {!rings && d.meds.length ? <Note>{$t(K + 'no_ring', 'This phone may not show reminders. Allow notifications for LoopVib in the phone’s settings.')}</Note> : null}
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'meds', 'My medicines')}</Head>
      {d.meds.map(m => <Row key={m.id} icon="clock" title={m.name} sub={m.times.map(say).join(', ')} right={<Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => put({ meds: d.meds.filter(x => x.id !== m.id).map(plain) })} />} />)}
      <Field label={$t(K + 'med_name', 'Name of the medicine')} value={name} onChangeText={setName} maxLength={60} /><View style={wrap}>{[...new Set([...TIMES, ...times])].sort().map(x => <Chip key={x} label={say(x)} active={times.includes(x)} onPress={() => setTimes(times.includes(x) ? times.filter(y => y !== x) : [...times, x])} />)}</View>
      <View style={[line, { alignItems: 'flex-end' }]}><View style={{ flex: 1 }}><Field label={$t(K + 'other_time', 'Another time, like 21:30')} value={own} onChangeText={setOwn} maxLength={5} /></View><Btn small kind="ghost" title={$t(K + 'add_time', 'Add')} disabled={!/^([01]\d|2[0-3]):[0-5]\d$/.test(own)} onPress={() => { setTimes([...new Set([...times, own])]); setOwn(''); }} /></View>
      <Btn title={$t(K + 'add_med', 'Add this medicine')} disabled={busy || !name.trim() || !times.length} onPress={() => put({ meds: [...d.meds.map(plain), { name: name.trim(), times }] }, $t(K + 'saved', 'Saved'), () => { setName(''); setTimes(['08:00']); })} />
      <Note>{$t(K + 'no_advice', 'Use the times your doctor gave you. LoopVib gives no medical advice.')}</Note></Card>
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'told', 'Who is told')}</Head>{d.watchers.map(w => <Person key={w?.id} who={w} />)}
      {who ? <><Friends value={who} most={4} onChange={setWho} /><View style={wrap}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => put({ watchers: who }, $t(K + 'saved', 'Saved'), () => setWho(null))} /><Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setWho(null)} /></View></>
        : <Btn small kind="ghost" icon="users" title={$t(K + 'choose', 'Choose people')} onPress={() => setWho(d.watchers.map(w => w!.id))} />}
      <ToggleRow label={$t(K + 'late', 'Tell them when I have not ticked a medicine for {n} minutes').replace('{n}', String(d.lateMinutes))} value={d.tellLate} onChange={tellLate => put({ tellLate })} />
      <Note>{$t(K + 'told_note', 'They see the time and the tick, never the name of a medicine.')}</Note></Card>{toast}</View>;
}
function FamilyCare() {
  const read = useRead<{ items: { person: Who; homeAt: number | null; today: { time: string; took: number | null }[] | null }[] }>('/family/elders'); const d = read.d;
  if (!d) return <LoadState loading={read.busy} err={read.err} onRetry={read.load} />;
  return <View style={{ gap: S.md }}>{d.items.length ? d.items.map(x => <Card key={x.person?.id} style={{ gap: S.sm }}><Person who={x.person} sub={x.homeAt ? $t(K + 'they_home', 'Reached home, {t}').replace('{t}', clockTime(x.homeAt)) : $t(K + 'not_home', 'Has not tapped “I reached home” today')} />
    {x.today?.map(m => <Row key={m.time} icon={m.took ? 'check' : 'clock'} tint={m.took ? C.violet : C.inkSoft} title={say(m.time)} sub={m.took ? $t(K + 'ticked', 'Ticked at {t}').replace('{t}', clockTime(m.took)) : $t(K + 'not_ticked', 'Not ticked yet')} />)}</Card>)
    : <LoadState empty={$t(K + 'family_empty', 'When somebody in your family picks you, you see them here.')} />}</View>;
}

// ---------------------------------------------------------------- 21 the story book
type PageOf = { n: number; question: string; text: string; audio: string | null; at: number };
type Story = { on: boolean; family: Who[]; open: { n: number; question: string }[]; pages: PageOf[]; of: number; books: Who[] };
export function StoryBook({ route, navigation }: any) { const id: string | undefined = route?.params?.id; return id ? <Book id={id} /> : <MyStory navigation={navigation} />; }

function Pages({ who, pages, onDrop }: { who: string; pages: PageOf[]; onDrop?: (n: number) => void }) {
  const print = () => { let P: any = null; try { P = require('expo-print'); } catch { P = null; }
    if (!P?.printAsync) { notify($t(K + 'print', 'Make a printable book'), $t(K + 'print_later', 'This works after the next app update.')); return; } P.printAsync({ html: bookHtml(who, pages.map(p => ({ q: p.question, text: p.text || (p.audio ? $t(K + 'voice_only', 'Told in their own voice in LoopVib') : ''), day: date(p.at) }))) }).catch(() => {}); };
  return <>{pages.map(p => <Card key={p.n} style={{ gap: S.sm }}><Head>{p.question}</Head>{p.audio ? <AudioPlayer url={p.audio} title={$t(K + 'listen', 'Listen')} sub={date(p.at)} /> : null}{p.text ? <Text style={T.body} selectable>{p.text}</Text> : null}
      {onDrop ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => onDrop(p.n)} /> : null}</Card>)}{pages.length ? <Btn kind="ghost" icon="book" title={$t(K + 'print', 'Make a printable book')} onPress={print} /> : null}</>;
}
function Book({ id }: { id: string }) {
  const read = useRead<{ person: Who; pages: PageOf[] }>(`/story/${encodeURIComponent(id)}`); const d = read.d; const name = d?.person?.name ?? '';
  return <Page title={d ? $t(K + 'book_of', '{name}’s story book').replace('{name}', name) : $t(K + 'story', 'Story book')} read={read}>{d ? <>{d.pages.length ? <Pages who={name} pages={d.pages} /> : <LoadState empty={$t(K + 'book_empty', 'No stories yet. The first one comes soon.')} />}<Note>{$t(K + 'only_family', 'Only the family they chose can open this.')}</Note></> : null}</Page>;
}
function MyStory({ navigation }: any) {
  const read = useRead<Story>('/me/story'); const { run, busy, toast, show } = useDo(); const d = read.d; const [who, setWho] = useState<string[] | null>(null); const [n, setN] = useState<number | null>(null); const [text, setText] = useState(''); const [clip, setClip] = useState<{ uri: string; durationSec: number } | null>(null); const [drop, setDrop] = useState<number | null>(null);
  const rec = useVoiceRecorder(setClip, m => show(m, 'err'), 600); const put = (b: object, ok?: string, then?: () => void) => run(() => call<Story>('PUT', '/me/story', b), ok, x => { read.setD(x); then?.(); });
  const keep = (q: number) => run(async () => { const audio = clip ? (await uploadMedia(clip.uri, 'audio/m4a', `story-${q}.m4a`)).url : undefined; return call<Story>('PUT', `/me/story/pages/${q}`, { ...(audio ? { audio } : {}), text: text.trim() }); }, $t(K + 'page_kept', 'Your story is kept'), x => { read.setD(x); setN(null); setText(''); setClip(null); });
  return <Page title={$t(K + 'my_story', 'My story book')} sub={d?.on ? $t(K + 'so_far', '{n} stories so far').replace('{n}', String(d.pages.length)) : undefined} read={read} toast={toast}>{d ? <>
    {!d.on ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'one_question', 'One question every week')}</Head><Note>{$t(K + 'how', 'Answer in your own voice or in words. Only the family you choose can open it, and you can remove any story.')}</Note><Btn title={$t(K + 'start', 'Start my book')} disabled={busy} onPress={() => put({ on: true })} /></Card> : null}
    {d.open.map(q => <Card key={q.n} style={{ gap: S.sm }}><Head>{q.question}</Head>{n === q.n ? <>
        <View style={[wrap, { alignItems: 'center' }]}><Btn icon="mic" kind={rec.on ? 'danger' : undefined} title={rec.on ? $t(K + 'stop_rec', 'Stop') : clip ? $t(K + 'again', 'Speak again') : $t(K + 'speak', 'Speak')} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />{clip ? <Note>{$t(K + 'recorded', '{n} seconds recorded').replace('{n}', String(Math.round(clip.durationSec)))}</Note> : null}</View>
        <Field label={$t(K + 'or_write', 'Or write it')} value={text} onChangeText={setText} multiline maxLength={4000} /><View style={wrap}><Btn title={$t(K + 'keep', 'Keep this story')} disabled={busy || rec.on || (!clip && !text.trim())} onPress={() => keep(q.n)} /><Btn kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => { if (rec.on) rec.stop(false); setN(null); setClip(null); setText(''); }} /></View></>
      : <Btn title={$t(K + 'answer', 'Answer')} onPress={() => { setN(q.n); setText(''); setClip(null); }} />}</Card>)}
    {drop !== null ? <Sure words={$t(K + 'drop_sure', 'Remove this story? It can’t be brought back.')} yes={$t(K + 'remove', 'Remove')} busy={busy} onNo={() => setDrop(null)} onYes={() => run(() => call('DELETE', `/me/story/pages/${drop}`), undefined, () => { setDrop(null); void read.load(); })} /> : null}
    <Pages who="" pages={d.pages} onDrop={setDrop} />
    {d.on || d.family.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'can_open', 'Who can open it')}</Head>{d.family.map(f => <Person key={f?.id} who={f} />)}
      {who ? <><Friends value={who} most={20} onChange={setWho} /><View style={wrap}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => put({ family: who }, $t(K + 'saved', 'Saved'), () => setWho(null))} /><Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setWho(null)} /></View></> : <Btn small kind="ghost" icon="users" title={$t(K + 'choose', 'Choose people')} onPress={() => setWho(d.family.map(f => f!.id))} />}
      {d.on ? <ToggleRow label={$t(K + 'ask_weekly', 'Ask me one question a week')} value onChange={on => put({ on })} /> : null}</Card> : null}
    {d.books.length ? <Card><Head>{$t(K + 'books', 'Books I can open')}</Head>{d.books.map(b => <Row key={b?.id} icon="book" title={b?.name ?? ''} onPress={() => navigation.push('StoryBook', { id: b!.id })} />)}</Card> : null}</> : null}</Page>;
}

// ---------------------------------------------------------------- 10 a capsule for two
type Cap = { id: string; title: string; openAt: number; place: string | null; state: 'asked' | 'closed' | 'open'; mine: boolean; with: Who; canPress: boolean; iAmHere: boolean; theyAreHere: boolean; aloneFrom: number | null; words?: { by: Who; text: string }[]; photo?: string | null; /** for friends (features.capsuleGather) */ way?: 'gather' | 'wait'; need?: number; people?: { user: Who; in: boolean; here: boolean }[] };
export function CapsulePair() {
  const read = useRead<{ items: Cap[] }>('/me/capsule-pairs'); const { run, busy, toast } = useDo(); const [add, setAdd] = useState(false); const [f, setF] = useState({ who: [] as string[], title: '', text: '', day: '', place: '', photo: '' }); const [reply, setReply] = useState<Record<string, string>>({}); const [drop, setDrop] = useState<string | null>(null);
  const gather = useSwitch('capsuleGather'), own = useEngineValues('capsuleGather'); const [way, setWay] = useState<'gather' | 'wait'>('gather'); const [need, setNeed] = useState(own.gatherNeed); const least = Math.min(need, f.who.length + 1); const now = gather && way === 'gather' && !f.day.trim();      // no day: it can be opened as soon as they are together
  const waiting = (read.d?.items ?? []).some(c => c.way === 'gather' && c.state === 'closed' && c.iAmHere); useEffect(() => { if (!waiting) return; const t = setInterval(() => { void read.load(); }, 5000); return () => clearInterval(t); }, [waiting]);   // eslint-disable-line react-hooks/exhaustive-deps
  const again = () => { void read.load(); }; const openAt = now ? Date.now() : /^\d{4}-\d{2}-\d{2}$/.test(f.day) ? Date.parse(`${f.day}T09:00:00+05:30`) : NaN; const name = (c: Cap) => c.with?.name ?? '';
  return <Page title={gather ? $t(K + 'cap_many', 'Memory capsule') : $t(K + 'cap', 'Memory capsule for two')} sub={gather ? $t(K + 'cap_many_sub', 'Closed together, opened together') : $t(K + 'cap_sub', 'Closed by two, opened by two')} read={read} toast={toast}>
    {(read.d?.items ?? []).map(c => <Card key={c.id} style={{ gap: S.sm }}><View style={line}><View style={{ flex: 1 }}><Text style={T.h3}>{c.title}</Text></View><Tag label={c.state === 'open' ? $t(K + 'opened', 'Open') : date(c.openAt)} /></View>{c.way ? <Note>{(c.people ?? []).map(p => (p.in ? p.user?.name : `${p.user?.name ?? ''} (${$t(K + 'cap_asked_p', 'asked')})`)).join(', ')}{c.place ? ` · ${c.place}` : ''}</Note> : <Person who={c.with} sub={c.place ?? undefined} />}
      {c.way && c.state !== 'open' ? <CapsuleShell open={false} here={(c.people ?? []).filter(p => p.here).length} /> : null}{c.way === 'gather' && c.canPress ? <Gathering people={(c.people ?? []) as any} need={c.need ?? 2} /> : null}
      {c.state === 'asked' ? c.mine ? <Note>{$t(K + 'cap_wait', '{name} has not answered yet.').replace('{name}', name(c))}</Note> : <><Field label={$t(K + 'cap_yours', 'Your words for the day it opens')} value={reply[c.id] ?? ''} multiline maxLength={2000} onChangeText={t => setReply({ ...reply, [c.id]: t })} />
          <View style={wrap}><Btn small title={$t(K + 'cap_close', 'Close it together')} disabled={busy} onPress={() => run(() => call('POST', `/capsule-pairs/${c.id}/answer`, { yes: true, text: (reply[c.id] ?? '').trim() }), undefined, again)} /><Btn small kind="ghost" title={$t(K + 'cap_no', 'No, thank you')} disabled={busy} onPress={() => run(() => call('POST', `/capsule-pairs/${c.id}/answer`, { yes: false }), undefined, again)} /></View></> : null}
      {c.way && c.state === 'closed' ? c.canPress ? <Btn title={c.iAmHere ? $t(K + 'cap_wait_all', 'Waiting for the others') : $t(K + 'im_here', 'I am here')} disabled={busy || c.iAmHere} onPress={() => run(() => call('POST', `/capsule-pairs/${c.id}/here`), undefined, again)} /> : <Note>{c.way === 'wait' ? $t(K + 'cap_opens', 'It opens by itself on {d}.').replace('{d}', dateTime(c.openAt)) : $t(K + 'cap_sealed', 'Nobody can read it before {d}.').replace('{d}', dateTime(c.openAt))}</Note>
        : c.state === 'closed' ? c.canPress ? <><Btn title={c.iAmHere ? $t(K + 'cap_waiting', 'Waiting for {name}').replace('{name}', name(c)) : $t(K + 'cap_open', 'Open it with {name}').replace('{name}', name(c))} disabled={busy} onPress={() => run(() => call('POST', `/capsule-pairs/${c.id}/here`), undefined, again)} /><Note>{c.theyAreHere ? $t(K + 'cap_there', '{name} is there. Press now.').replace('{name}', name(c)) : $t(K + 'cap_both', 'It opens when you both press within ten minutes.')}</Note></> : <Note>{$t(K + 'cap_sealed', 'Nobody can read it before {d}.').replace('{d}', dateTime(c.openAt))}</Note> : null}
      {c.photo && c.way ? <CapsuleShell open here={0}><Image source={{ uri: showUrl(c.photo) ?? undefined }} accessibilityLabel={$t(K + 'cap_photo', 'Photo in the capsule')} style={{ width: '100%', height: 220 }} /></CapsuleShell> : c.photo ? <Image source={{ uri: showUrl(c.photo) ?? undefined }} accessibilityLabel={$t(K + 'cap_photo', 'Photo in the capsule')} style={{ width: '100%', height: 220, borderRadius: R.md }} /> : null}{c.words?.map((w, i) => <View key={i}><Note>{w.by?.name}</Note><Text style={T.body} selectable>{w.text}</Text></View>)}
      {c.mine || c.state !== 'asked' ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => setDrop(c.id)} /> : null}
      {drop === c.id ? <Sure words={$t(K + 'cap_drop', 'Remove this capsule for both of you?')} yes={$t(K + 'remove', 'Remove')} busy={busy} onNo={() => setDrop(null)} onYes={() => run(() => call('DELETE', `/capsule-pairs/${c.id}`), undefined, () => { setDrop(null); again(); })} /> : null}</Card>)}
    {read.d && !read.d.items.length && !add ? <LoadState empty={$t(K + 'cap_empty', 'No capsule yet. Close a memory with a friend and open it together one day.')} /> : null}
    {add ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'cap_with', 'With whom?')}</Head><Friends value={f.who} most={gather ? 4 : 1} onChange={who => setF({ ...f, who })} />{gather ? <><Segmented value={way} onChange={(x: string) => setWay(x as any)} options={[{ key: 'gather', label: $t(K + 'cap_gather', 'When friends gather') }, { key: 'wait', label: $t(K + 'cap_after', 'After a wait') }]} />{way === 'gather' && f.who.length > 1 ? <SlideBar label={$t(K + 'cap_need', 'Friends needed')} min={2} max={f.who.length + 1} step={1} unit="" value={Math.max(2, least)} onChange={setNeed} /> : null}</> : null}<Field label={$t(K + 'cap_title', 'Name of the memory')} value={f.title} maxLength={80} onChangeText={title => setF({ ...f, title })} /><Field label={$t(K + 'cap_words', 'Your words')} value={f.text} multiline maxLength={2000} onChangeText={text => setF({ ...f, text })} />
        <DayField label={gather && way === 'gather' ? $t(K + 'cap_day_any2', 'Not before (DD-MM-YYYY), if you like') : $t(K + 'cap_day2', 'Opens on (DD-MM-YYYY)')} value={f.day} onDay={day => setF({ ...f, day })} /><Field label={$t(K + 'cap_place', 'Where you want to meet, if you like')} value={f.place} maxLength={80} onChangeText={place => setF({ ...f, place })} />
        <Btn small kind="ghost" icon="image" title={f.photo ? $t(K + 'photo_in', 'Photo added') : $t(K + 'photo', 'Add a photo')} disabled={busy} onPress={() => run(async () => { const p = await pickMedia('gallery', 'images'); return p ? (await uploadMedia(p.uri, p.mime, p.name)).url : ''; }, undefined, photo => { if (photo) setF(x => ({ ...x, photo })); })} />
        <View style={wrap}><Btn title={$t(K + 'cap_seal', 'Seal the capsule')} disabled={busy || !f.who.length || !f.title.trim() || !f.text.trim() || !(now || openAt > Date.now())} onPress={() => run(() => call('POST', '/me/capsule-pairs', { withId: f.who[0], title: f.title.trim(), text: f.text.trim(), openAt, ...(gather ? { withIds: f.who.slice(1), way, need: way === 'gather' ? Math.max(2, least) : 2 } : {}), ...(f.place.trim() ? { place: f.place.trim() } : {}), ...(f.photo ? { photo: f.photo } : {}) }), $t(K + 'cap_asked', 'Your friend is asked'), () => { setAdd(false); setF({ who: [], title: '', text: '', day: '', place: '', photo: '' }); again(); })} />
          <Btn kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setAdd(false)} /></View></Card> : <Btn icon="plus" title={gather ? $t(K + 'cap_new_many', 'New capsule') : $t(K + 'cap_new', 'New capsule for two')} onPress={() => setAdd(true)} />}</Page>;
}

// ---------------------------------------------------------------- 9 skill swap pairs
type Skill = { id: string; teach: string; learn: string; note?: string; user: Who; sameTown: boolean; asked: boolean };
export function SkillPairs({ navigation }: any) {
  const read = useRead<{ mine: { id: string; teach: string; learn: string }[]; pairs: Skill[]; note: string }>('/skills/pairs'); const { run, busy, toast } = useDo(); const d = read.d;
  return <Page title={$t(K + 'pairs', 'Skill swap pairs')} sub={$t(K + 'pairs_sub', 'No money, only learning')} read={read} toast={toast}>{d ? <>
    {d.mine.map(m => <Note key={m.id}>{$t(K + 'you_teach', 'You teach {a} and want {b}.').replace('{a}', m.teach).replace('{b}', m.learn)}</Note>)}
    {!d.mine.length ? <LoadState empty={$t(K + 'pairs_first', 'Say what you teach and what you want to learn. Then your pairs come here.')} /> : !d.pairs.length ? <LoadState empty={$t(K + 'pairs_empty', 'Nobody fits both ways yet. We look again each time you open this page.')} /> : null}
    {d.pairs.map(p => <Card key={p.id} style={{ gap: S.sm }}><Person who={p.user} sub={p.sameTown ? $t(K + 'same_town', 'In your town') : undefined} /><View style={wrap}><Tag label={$t(K + 'teaches', 'Teaches {x}').replace('{x}', p.teach)} /><Tag label={$t(K + 'wants', 'Wants {x}').replace('{x}', p.learn)} /></View>{p.note ? <Text style={T.body}>{p.note}</Text> : null}
      <Btn small title={p.asked ? $t(K + 'asked', 'Asked') : $t(K + 'ask_swap', 'Ask to swap')} disabled={busy || p.asked} onPress={() => run(() => call('POST', `/addons/b3/skills/${p.id}/request`, { message: $t(K + 'swap_words', 'Swap {a} for {b}?').replace('{a}', p.learn).replace('{b}', p.teach) }), $t(K + 'asked', 'Asked'), () => { void read.load(); })} /></Card>)}
    <Btn kind="ghost" title={$t(K + 'my_skills', 'My skills and requests')} onPress={() => navigation.navigate('SkillSwapBoard')} /><Note>{d.note}</Note></> : null}</Page>;
}

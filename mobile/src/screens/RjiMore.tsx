// RAJI: phone actions, vision tools, team seats and learning (R192 audit rows 14, 18, 11, 16). Each has its own server switch, OFF by default;
// the screen says "not available" while it is off. Nothing here runs by itself: a phone action opens on the person's screen for their tap.
import { sayWith } from '../lib/sayWith';
import { usePayShown } from '../lib/payShown';
import React, { useEffect, useState } from 'react';
import { View, Linking, Platform } from 'react-native';
import { Screen, Header, Btn, Chip, Field, Row, Tag, useToast, LoadState } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text, Head, Care } from './rjiKit';
import { C, T } from '../theme/tokens';
import { RajiPicturesEntry } from './RajiPictures';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { turnOn } from '../lib/rajiSwitch';
import { useSkyline } from '../theme/skylineHooks';

function useSky() { const sky = useSkyline('glow'); return { accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft, surface: sky?.c.surface ?? C.surface }; }
const useOn = (key: string) => useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any)[key] === true);
function Off({ title, of }: { title: string; of?: string[] }) { return <Screen><Header title={title} /><OffNote text={$t('app.screens.RjiMore.off', 'This is not available right now.')} of={of} /></Screen>; }

type PhoneCaps = { on: boolean; wakeWords: string[]; actions: Record<string, boolean>; upiMaxRupees: number; apps: string[]; limits: string[] };
const ACT_NAMES: Record<string, string> = { alarm: 'Alarms', openApp: 'Open apps', call: 'Calls', message: 'Messages', upiPay: 'UPI pay', sos: 'Emergency call' };
type Intent = { kind: string; say: string; android?: string; ios?: string };
export function RjiPhone() {
  const on = useOn('rjiPhone'); const k = useSky();
  const [caps, setCaps] = useState<PhoneCaps | null>(null); const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [it, setIt] = useState<Intent | null>(null); const [say, setSay] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); return call<PhoneCaps>('GET', '/rji/phone/capabilities').then(setCaps).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb1', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiPhone.title', 'Phone actions')} of={['rji', 'rjiPhone']} />;
  const ask = () => { setBusy(true); setErr(null); setIt(null); setSay('');
    call<{ intent: Intent | null; say?: string }>('POST', '/rji/phone/intent', { text: text.trim() }).then(r => { setIt(r.intent); setSay(r.intent ? r.intent.say : r.say ?? ''); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb2', 'Not understood'))).finally(() => setBusy(false)); };
  const open = () => { const url = Platform.OS === 'ios' ? it?.ios : it?.android; if (url) Linking.openURL(url).catch(() => setErr($t('app.screens.RjiMore.app_not_installed', 'That app isn’t on this phone, or it can’t open this link.'))); };
  const acts = Object.entries(caps?.actions ?? {}).filter(([, v]) => v).map(([a]) => a);
  return <Screen>
    <Header title={$t('app.screens.RjiPhone.title', 'Phone actions')} sub={$t('app.screens.RjiPhone.sub', 'Alarms, calls, messages and apps in plain words. Each one opens for your tap.')} />
    <LoadState loading={!caps && !err} err={err} onRetry={caps ? undefined : load} empty={null} />
    {caps && !caps.on ? <Card><Text style={[T.small, { color: k.ink }]}>{$t('app.screens.RjiPhone.own_off', 'Phone actions are off in your RAJI settings.')}</Text>
      <View style={{ height: 10 }} /><Btn small title={$t('app.lib.rajiSwitch.on', 'Turn on')} onPress={() => turnOn(call, 'phone').then(load).catch(e => setErr(e?.message ?? $t('app.screens.RjiAi.fb7', 'Not saved')))} /></Card> : null}
    {caps?.on ? <Card><Field placeholder={$t('app.screens.RjiPhone.try', 'Try: set alarm 6 am tomorrow')} value={text} onChangeText={setText} />
      <Btn small title={busy ? '…' : $t('app.screens.RjiPhone.ask', 'Find the action')} disabled={busy || !text.trim()} onPress={ask} />
      {say ? <Text style={[T.body, { color: k.ink, marginTop: 8 }]}>{say}</Text> : null}
      {it && (it.android || it.ios) ? <Btn small title={$t('app.screens.RjiPhone.open', 'Open it')} onPress={open} /> : null}</Card> : null}
    {acts.length ? <Card><Head soft={k.soft}>{caps?.on ? $t('app.screens.RjiPhone.can', 'WHAT IS ON') : $t('app.screens.RjiPhone.can_turn_on', 'WHAT YOU CAN TURN ON')}</Head>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{acts.map(a => <Tag key={a} label={ACT_NAMES[a] ?? a} color={k.accent} bg={k.surface} />)}</View>
      {caps?.actions.upiPay ? <Text style={[T.small, { color: k.soft, marginTop: 6 }]}>{`UPI: up to ₹${caps.upiMaxRupees}. Your UPI app asks your PIN.`}</Text> : null}</Card> : null}
    {(caps?.limits ?? []).map(l => <Text key={l} style={[T.small, { color: k.soft, marginTop: 4 }]}>{l}</Text>)}
  </Screen>;
}

type Tool = { key: string; name: string; needs: string; status: 'off' | 'ready' | 'waiting_model' };
export function RjiVision({ navigation }: any) {
  const on = useOn('rjiVision'); const k = useSky(); const createOn = useConfig(x => { const f = x.cfg.features as any; return f.rjiSocial === true || f.rjiVideo === true || f.rjiEditor === true; });
  const [items, setItems] = useState<Tool[] | null>(null); const [note, setNote] = useState(''); const [err, setErr] = useState<string | null>(null);
  const read = () => { if (!on) return; setErr(null); call<{ items: Tool[]; note: string }>('GET', '/rji/vision/capabilities').then(r => { setItems(r.items); setNote(r.note); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb3', 'Could not load'))); };
  useEffect(read, [on]);
  if (!on) return <Off title={$t('app.screens.RjiVision.title', 'Photo and video tools')} of={['rji', 'rjiVision']} />;
  const shown = (items ?? []).filter(x => x.status !== 'off');
  const label = (s: Tool['status']) => s === 'ready' ? $t('app.screens.RjiVision.ready', 'Ready') : $t('app.screens.RjiVision.notyet', 'Not yet');
  return <Screen>
    <Header title={$t('app.screens.RjiVision.title', 'Photo and video tools')} sub={$t('app.screens.RjiVision.subtitle', 'What RAJI can do with your photos and videos today.')} />
    <LoadState loading={!items && !err} err={err} onRetry={read} empty={items && shown.length === 0 ? $t('app.screens.RjiVision.empty', 'No photo or video tool is switched on yet.') : null} />
    {shown.map(x => <Card key={x.key}><Row title={x.name} sub={label(x.status)} tint={x.status === 'ready' ? k.accent : k.soft}
      right={x.status === 'ready' && createOn ? <Chip label={$t('app.screens.RjiVision.use', 'Use in Create')} color={k.accent} onPress={() => navigation.navigate('RjiCreate')} /> : undefined} /></Card>)}
    {note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{note}</Text> : null}
  </Screen>;
}

type Person = { id: string; handle: string | null; name: string | null };
type Team = { ownTier: string; seats: number; used: number; members: (Person & { status: string })[]; invites: Person[]; memberOf: (Person & { tier: string | null; active: boolean }) | null; note: string };
export function RjiTeam({ navigation }: any) {
  const plans = usePayShown('rji'); const on = useOn('rjiTeam'); const k = useSky(); const { toast, show } = useToast();
  const [t, setT] = useState<Team | null>(null); const [err, setErr] = useState<string | null>(null); const [handle, setHandle] = useState('');
  const load = () => { setErr(null); return call<Team>('GET', '/rji/team').then(setT).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb4', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiTeam.title', 'Team seats')} of={['rji', 'rjiTeam']} />;
  const act = (p: Promise<any>, ok: string) => { setErr(null); p.then(() => { show(ok); load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb5', 'Not done'))); };
  const who = (p: Person) => p.handle ? (p.handle.startsWith('@') ? p.handle : '@' + p.handle) : $t('app.screens.RjiTeam.gone', 'Account closed');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.RjiTeam.title', 'Team seats')} sub={$t('app.screens.RjiTeam.sub', 'Share your RAJI Business plan with people you invite. They join only when they accept.')} />
    <LoadState loading={!t && !err} err={err} onRetry={t ? undefined : load} empty={null} />
    {t?.memberOf ? <Card><Row title={sayWith($t('app.screens.RjiTeam.in', 'You are in the team of {x}'), who(t.memberOf))} sub={t.memberOf.active ? `RAJI plan: ${t.memberOf.tier}` : $t('app.screens.RjiTeam.inactive', 'This seat is not active right now.')} />
      <Btn small kind="danger" title={$t('app.screens.RjiTeam.leave', 'Leave this team')} onPress={() => act(call('POST', '/rji/team/leave'), 'You left the team')} /></Card> : null}
    {(t?.invites ?? []).map(p => <Card key={p.id}><Row title={`${who(p)} ${$t('app.screens.RjiTeam.invited_you', 'invited you to their team')}`} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t('app.screens.RjiTeam.accept', 'Accept')} onPress={() => act(call('POST', '/rji/team/accept', { ownerId: p.id }), 'You joined the team')} />
        <Btn small kind="ghost" title={$t('app.screens.RjiTeam.decline', 'Decline')} onPress={() => act(call('POST', '/rji/team/decline', { ownerId: p.id }), 'Declined')} /></View></Card>)}
    {t && t.seats > 0 ? <Card><Text style={[T.tiny, { color: k.soft }]}>{`${t.used} / ${t.seats} ${$t('app.screens.RjiTeam.used', 'SEATS USED')}`}</Text>
      {t.members.map(m => <Row key={m.id} title={who(m)} sub={m.status === 'active' ? $t('app.screens.RjiTeam.active', 'Joined') : $t('app.screens.RjiTeam.pending', 'Invited, waiting for their answer')}
        right={<Chip label={$t('app.screens.RjiTeam.remove', 'Remove')} color={C.pink} onPress={() => act(call('DELETE', `/rji/team/members/${m.id}`), 'Removed')} />} />)}
      {t.used < t.seats ? <><Field placeholder={$t('app.screens.RjiTeam.handle', '@id of the person')} value={handle} onChangeText={setHandle} autoCapitalize="none" />
        <Btn small title={$t('app.screens.RjiTeam.invite', 'Invite')} disabled={!handle.trim()} onPress={() => { act(call('POST', '/rji/team/invite', { handle: handle.trim() }), 'Invitation sent'); setHandle(''); }} /></> : null}</Card> : null}
    {plans && t && t.seats === 0 && !t.memberOf ? <Card><Text style={[T.small, { color: k.ink }]}>{$t('app.screens.RjiTeam.none', 'Your plan has no team seats. They come with RAJI Business.')}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RjiTeam.plans', 'See plans')} onPress={() => navigation.navigate('RjiPlans')} /></Card> : null}
    {t?.note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{t.note}</Text> : null}
  </Screen>{toast}</View>;
}

type Lesson = { id: string; title: string; body: string; route: string; done: boolean };
type Learn = { lessons: Lesson[]; doneCount: number; aboutYou: { usedThisWeek: { feature: string; name: string; times: number }[]; notesRemembered: number; language: string } | null; note: string };
export function RjiLearn({ navigation }: any) {
  const on = useOn('rjiLearning'); const k = useSky();
  const [d, setD] = useState<Learn | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); return call<Learn>('GET', '/rji/learning').then(setD).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb6', 'Could not load'))); };
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiLearn.title', 'Learn RAJI')} of={['rji', 'rjiLearning']} />;
  return <Screen>
    <Header title={$t('app.screens.RjiLearn.title', 'Learn RAJI')} sub={d ? `${d.doneCount} / ${d.lessons.length} ${$t('app.screens.RjiLearn.done', 'done')}` : undefined} />
    <LoadState loading={!d && !err} err={err} onRetry={d ? undefined : load} empty={d && d.lessons.length === 0 ? $t('app.screens.RjiLearn.empty', 'No lessons yet.') : null} />
    {(d?.lessons ?? []).map(l => <Card key={l.id}><Text style={[T.body, { color: k.ink, fontWeight: '700' }]}>{l.title}</Text>
      <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{l.body}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}><Btn small title={$t('app.screens.RjiLearn.go', 'Take me there')} onPress={() => navigation.navigate(l.route)} />
        {l.done ? <Tag label={$t('app.screens.RjiLearn.isdone', 'Done')} color={k.accent} bg={k.surface} /> : <Btn small kind="ghost" title={$t('app.screens.RjiLearn.mark', 'Mark done')} onPress={() => call('POST', `/rji/learning/${l.id}/done`).then(load).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb7', 'Not saved')))} />}</View></Card>)}
    {d?.aboutYou ? <Card><Head soft={k.soft}>{$t('app.screens.RjiLearn.about', 'YOUR OWN USE THIS WEEK')}</Head>
      {d.aboutYou.usedThisWeek.map(x => <Row key={x.feature} title={x.name} sub={`${x.times} ${$t('app.screens.RjiLearn.times', 'times')}`} />)}
      <Row title={`${d.aboutYou.notesRemembered} ${$t('app.screens.RjiLearn.notes', 'notes remembered')}`} sub={`${$t('app.screens.RjiLearn.lang', 'Language')}: ${d.aboutYou.language}`} />
      <Btn small kind="ghost" title={$t('app.screens.RjiLearn.clear', 'Clear my lesson marks')} onPress={() => call('DELETE', '/rji/learning').then(load).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb8', 'Not cleared')))} /></Card> : null}
    {d?.note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{d.note}</Text> : null}
  </Screen>;
}

type ToolRow = { id: string; name: string; on: boolean; opens: string };
type Digest = { available: boolean; summary: string | null; actions: string[]; times: { text: string }[]; note: string | null };
type Research = { answer: string | null; yourNotes: { id: string; text: string; from?: 'raji' | 'notes' }[]; help: { title: string | null; answer: string } | null; note: string };
type Vid = { id: string; text: string };
/** RAJI Intelligence: the approved tools in one place. Each tool shows only while its own admin switch is on. */
export function RjiTools({ navigation }: any) {
  const on = useOn('rjiTools'); const k = useSky(); const f = useConfig(x => x.cfg.features as any); const { toast, show } = useToast();
  const [list, setList] = useState<ToolRow[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [text, setText] = useState(''); const [dg, setDg] = useState<Digest | null>(null);
  const [q, setQ] = useState(''); const [rs, setRs] = useState<Research | null>(null);
  const [vq, setVq] = useState(''); const [vids, setVids] = useState<Vid[] | null>(null); const [vnote, setVnote] = useState('');
  const read = () => { if (!on) return; setErr(null); call<{ items: ToolRow[] }>('GET', '/rji/tools').then(r => setList(r.items)).catch(e => setErr(e?.message ?? $t('app.screens.RjiMore.fb9', 'Could not load'))); };
  useEffect(read, [on]);
  if (!on) return <Off title={$t('app.screens.RjiTools.title', 'RAJI tools')} of={['rji', 'rjiTools']} />;
  const run = (p: Promise<unknown>) => { setBusy(true); p.catch(e => show(e?.message ?? $t('app.screens.RjiMore.fb10', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const digest = (kind: 'meeting' | 'document') => run((kind === 'meeting' ? call<Digest>('POST', '/rji/tools/meeting', { text }) : call<Digest>('POST', '/rji/tools/document', { text })).then(setDg));
  return <Screen>
    <Header title={$t('app.screens.RjiTools.title', 'RAJI tools')} sub={$t('app.screens.RjiTools.sub', 'One assistant, many jobs')} />
    <LoadState loading={!list && !err} err={err} onRetry={read} />
    {f.rjiMeeting === true || f.rjiDocuments === true ? <Card>
      <Head soft={k.soft}>{$t('app.screens.RjiTools.paste', 'PASTE MEETING NOTES OR A DOCUMENT')}</Head>
      <Field label={$t('app.screens.RjiTools.text', 'Text (at least a few lines)')} value={text} onChangeText={setText} multiline />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        {f.rjiMeeting === true ? <Btn small disabled={busy || text.trim().length < 20} title={$t('app.screens.RjiTools.meeting', 'Meeting summary')} onPress={() => digest('meeting')} /> : null}
        {f.rjiDocuments === true ? <Btn small kind="ghost" disabled={busy || text.trim().length < 20} title={$t('app.screens.RjiTools.document', 'Document summary')} onPress={() => digest('document')} /> : null}</View>
      {dg ? <View style={{ marginTop: 10 }}>
        {dg.summary ? <Text style={[T.body, { color: k.ink }]}>{dg.summary}</Text> : null}
        {dg.note ? <Text style={[T.small, { color: k.soft }]}>{dg.note}</Text> : null}
        {dg.actions.length ? <Text style={[T.tiny, { color: k.soft, marginTop: 8 }]}>{$t('app.screens.RjiTools.actions', 'THINGS TO DO (YOUR OWN LINES)')}</Text> : null}
        {dg.actions.map((a, i) => <Row key={i} title={a} />)}
        {dg.times.length ? <Btn small kind="ghost" title={$t('app.screens.RjiTools.tasks', 'Open my reminders')} onPress={() => navigation.navigate('RjiTasks')} /> : null}</View> : null}</Card> : null}
    <Card><Head soft={k.soft}>{$t('app.screens.RjiTools.research', 'ASK FROM MY NOTES AND HELP PAGES')}</Head>
      <Field label={$t('app.screens.RjiTools.question', 'Your question')} value={q} onChangeText={setQ} />
      <Btn small disabled={busy || q.trim().length < 3} title={$t('app.screens.RjiTools.ask', 'Find the answer')} onPress={() => run(call<Research>('POST', '/rji/tools/research', { q }).then(setRs))} />
      {rs ? <View style={{ marginTop: 10 }}>{rs.answer ? <Text style={[T.body, { color: k.ink }]}>{rs.answer}</Text> : null}
        {rs.yourNotes.map(n => <Row key={n.id} title={n.text} sub={n.from === 'notes' ? $t('app.screens.RjiTools.frommine', 'From your notes') : $t('app.screens.RjiTools.fromnote', 'From your RAJI notes')} />)}
        {rs.help ? <Row title={rs.help.title ?? $t('app.screens.RjiTools.helppage', 'Help page')} sub={rs.help.answer} /> : null}
        <Text style={[T.small, { color: k.soft }]}>{rs.note}</Text></View> : null}</Card>
    {f.rjiVideoSearch === true ? <Card><Head soft={k.soft}>{$t('app.screens.RjiTools.video', 'FIND A VIDEO BY ITS WORDS')}</Head>
      <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiTools.videohow', 'Searches the caption and tags people wrote. It does not look at the picture or listen to the sound.')}</Text>
      <Field label={$t('app.screens.RjiTools.videoq', 'Words on the video')} value={vq} onChangeText={setVq} />
      <Btn small disabled={busy || vq.trim().length < 2} title={$t('app.screens.RjiTools.search', 'Search videos')} onPress={() => run(call<{ items: Vid[]; note: string }>('GET', `/rji/tools/video-search?q=${encodeURIComponent(vq.trim())}`).then(r => { setVids(r.items); setVnote(r.note); }))} />
      {vids && vids.length === 0 ? <Text style={[T.small, { color: k.soft }]}>{$t('app.screens.RjiTools.novideo', 'No video matches those words.')}</Text> : null}
      {(vids ?? []).map(v => <Row key={v.id} title={v.text || $t('app.screens.RjiTools.untitled', 'Video')} onPress={() => navigation.navigate('PostDetail', { id: v.id })} />)}
      {vnote ? <Text style={[T.small, { color: k.soft }]}>{vnote}</Text> : null}</Card> : null}
    {list ? <Card><Head soft={k.soft}>{$t('app.screens.RjiTools.all', 'ALL TOOLS')}</Head>
      {list.filter(x => x.on && x.opens !== 'RjiTools' && x.opens !== 'Chat').map(x => <Row key={x.id} title={x.name} onPress={() => navigation.navigate(x.opens)} />)}</Card> : null}
    <Care />
    {toast}
  </Screen>;
}

/** The ways in, shown in RAJI settings only while each switch is on. */
export function RjiMoreEntries({ navigation }: { navigation: any }) {
  const f = useConfig(x => x.cfg.features as any);
  return <>
    {f.rjiLearning === true ? <Row title={$t('app.screens.RjiLearn.title', 'Learn RAJI')} sub={$t('app.screens.RjiLearn.entry', 'Short lessons, each with “Take me there”')} onPress={() => navigation.navigate('RjiLearn')} /> : null}
    {f.rajiPaper === true && f.rjiScheduling === true ? <Row title={$t('app.screens.RajiPaper.title', 'Read a paper')} sub={$t('app.screens.RajiPaper.entry', 'A photo of a bill or a letter, and a reminder')} onPress={() => navigation.navigate('RajiPaper')} /> : null}
    {f.papersTable === true && f.rajiPaper === true && f.rjiScheduling === true ? <Row title={$t('app.screens.PapersTable.title', 'Papers to a table')} sub={$t('app.screens.PapersTable.sub', 'Photos of many bills or forms, one Excel file')} onPress={() => navigation.navigate('PapersTable')} /> : null}
    {f.rajiFolders === true ? <Row title={$t('app.screens.RajiFolders.title', 'Folders')} sub={$t('app.screens.RajiFolders.sub', 'One piece of work in one place: chats, drafts, films, notes and files')} onPress={() => navigation.navigate('RajiFolders')} /> : null}
    <RajiPicturesEntry navigation={navigation} />
    {f.rjiPhone === true ? <Row title={$t('app.screens.RjiPhone.title', 'Phone actions')} sub={$t('app.screens.RjiPhone.entry', 'Alarms, calls and apps in plain words')} onPress={() => navigation.navigate('RjiPhone')} /> : null}
    {f.rjiVision === true ? <Row title={$t('app.screens.RjiVision.title', 'Photo and video tools')} sub={$t('app.screens.RjiVision.entryline', 'What is ready today')} onPress={() => navigation.navigate('RjiVision')} /> : null}
    {f.rjiTools === true ? <Row title={$t('app.screens.RjiTools.title', 'RAJI tools')} sub={$t('app.screens.RjiTools.entry', 'Meeting notes, documents, answers from your notes, video search')} onPress={() => navigation.navigate('RjiTools')} /> : null}
    {f.rjiTeam === true ? <Row title={$t('app.screens.RjiTeam.title', 'Team seats')} sub={$t('app.screens.RjiTeam.entry', 'Share a Business plan with people you invite')} onPress={() => navigation.navigate('RjiTeam')} /> : null}
  </>;
}

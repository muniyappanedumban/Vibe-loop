// RJI AI: phone actions, vision tools, team seats and learning (R192 audit rows 14, 18, 11, 16). Each has its own server switch, OFF by default;
// the screen says "not available" while it is off. Nothing here runs by itself: a phone action opens on the person's screen for their tap.
import React, { useEffect, useState } from 'react';
import { View, Text, Linking, Platform } from 'react-native';
import { Screen, Header, Card, Btn, Chip, Field, Row, Tag, useToast, LoadState } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig, t as $t } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';

function useSky() { const sky = useSkyline('glow'); return { accent: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, soft: sky?.c.inkSoft ?? C.inkSoft, surface: sky?.c.surface ?? C.surface }; }
const useOn = (key: string) => useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any)[key] === true);
function Off({ title }: { title: string }) { return <Screen><Header title={title} /><Text style={T.small}>{$t('app.screens.RjiMore.off', 'This is not available right now.')}</Text></Screen>; }

type PhoneCaps = { on: boolean; wakeWords: string[]; actions: Record<string, boolean>; upiMaxRupees: number; apps: string[]; limits: string[] };
type Intent = { kind: string; say: string; android?: string; ios?: string };
export function RjiPhone({ navigation }: any) {
  const on = useOn('rjiPhone'); const k = useSky();
  const [caps, setCaps] = useState<PhoneCaps | null>(null); const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [it, setIt] = useState<Intent | null>(null); const [say, setSay] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on) call<PhoneCaps>('GET', '/rji/phone/capabilities').then(setCaps).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiPhone.title', 'Phone actions')} />;
  const ask = () => { setBusy(true); setErr(null); setIt(null); setSay('');
    call<{ intent: Intent | null; say?: string }>('POST', '/rji/phone/intent', { text: text.trim() }).then(r => { setIt(r.intent); setSay(r.intent ? r.intent.say : r.say ?? ''); }).catch(e => setErr(e?.message ?? 'Not understood')).finally(() => setBusy(false)); };
  const open = () => { const url = Platform.OS === 'ios' ? it?.ios : it?.android; if (url) Linking.openURL(url).catch(() => setErr('That app is not installed or does not accept this link.')); };
  const acts = Object.entries(caps?.actions ?? {}).filter(([, v]) => v).map(([a]) => a);
  return <Screen>
    <Header title={$t('app.screens.RjiPhone.title', 'Phone actions')} sub={$t('app.screens.RjiPhone.sub', 'Alarms, calls, messages and apps in plain words. Each one opens for your tap.')} />
    <LoadState loading={!caps && !err} err={err} empty={null} />
    {caps && !caps.on ? <Card><Text style={[T.small, { color: k.ink }]}>{$t('app.screens.RjiPhone.own_off', 'Phone actions are off in your RJI AI settings.')}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RjiAi.open_settings', 'RJI AI settings')} onPress={() => navigation.navigate('RjiSettings')} /></Card> : null}
    {caps?.on ? <Card><Field placeholder={$t('app.screens.RjiPhone.try', 'Try: set alarm 6 am tomorrow')} value={text} onChangeText={setText} />
      <Btn small title={busy ? '…' : $t('app.screens.RjiPhone.ask', 'Find the action')} disabled={busy || !text.trim()} onPress={ask} />
      {say ? <Text style={[T.body, { color: k.ink, marginTop: 8 }]}>{say}</Text> : null}
      {it && (it.android || it.ios) ? <Btn small title={$t('app.screens.RjiPhone.open', 'Open it')} onPress={open} /> : null}</Card> : null}
    {acts.length ? <Card><Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RjiPhone.can', 'WHAT IS ON')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{acts.map(a => <Tag key={a} label={a} color={k.accent} bg={k.surface} />)}</View>
      {caps?.actions.upiPay ? <Text style={[T.small, { color: k.soft, marginTop: 6 }]}>{`UPI: up to ₹${caps.upiMaxRupees}. Your UPI app asks your PIN.`}</Text> : null}</Card> : null}
    {(caps?.limits ?? []).map(l => <Text key={l} style={[T.small, { color: k.soft, marginTop: 4 }]}>{l}</Text>)}
  </Screen>;
}

type Tool = { key: string; name: string; needs: string; status: 'off' | 'ready' | 'waiting_model' };
export function RjiVision({ navigation }: any) {
  const on = useOn('rjiVision'); const k = useSky(); const createOn = useConfig(x => { const f = x.cfg.features as any; return f.rjiSocial === true || f.rjiVideo === true || f.rjiEditor === true; });
  const [items, setItems] = useState<Tool[] | null>(null); const [note, setNote] = useState(''); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<{ items: Tool[]; note: string }>('GET', '/rji/vision/capabilities').then(r => { setItems(r.items); setNote(r.note); }).catch(e => setErr(e?.message ?? 'Could not load')); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiVision.title', 'Photo and video tools')} />;
  const shown = (items ?? []).filter(x => x.status !== 'off');
  const label = (s: Tool['status']) => s === 'ready' ? $t('app.screens.RjiVision.ready', 'Ready') : $t('app.screens.RjiVision.waiting', 'Waiting for a model');
  return <Screen>
    <Header title={$t('app.screens.RjiVision.title', 'Photo and video tools')} sub={$t('app.screens.RjiVision.sub', 'What RJI AI can do with your photos and videos today. A tool that waits for a model is not faked.')} />
    <LoadState loading={!items && !err} err={err} empty={items && shown.length === 0 ? $t('app.screens.RjiVision.empty', 'No photo or video tool is switched on yet.') : null} />
    {shown.map(x => <Card key={x.key}><Row title={x.name} sub={label(x.status)} tint={x.status === 'ready' ? k.accent : k.soft}
      right={x.status === 'ready' && createOn ? <Chip label={$t('app.screens.RjiVision.use', 'Use in Create')} color={k.accent} onPress={() => navigation.navigate('RjiCreate')} /> : undefined} /></Card>)}
    {note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{note}</Text> : null}
  </Screen>;
}

type Person = { id: string; handle: string | null; name: string | null };
type Team = { ownTier: string; seats: number; used: number; members: (Person & { status: string })[]; invites: Person[]; memberOf: (Person & { tier: string | null; active: boolean }) | null; note: string };
export function RjiTeam({ navigation }: any) {
  const on = useOn('rjiTeam'); const k = useSky(); const { toast, show } = useToast();
  const [t, setT] = useState<Team | null>(null); const [err, setErr] = useState<string | null>(null); const [handle, setHandle] = useState('');
  const load = () => call<Team>('GET', '/rji/team').then(setT).catch(e => setErr(e?.message ?? 'Could not load'));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiTeam.title', 'Team seats')} />;
  const act = (p: Promise<any>, ok: string) => { setErr(null); p.then(() => { show(ok); load(); }).catch(e => setErr(e?.message ?? 'Not done')); };
  const who = (p: Person) => p.handle ? (p.handle.startsWith('@') ? p.handle : '@' + p.handle) : $t('app.screens.RjiTeam.gone', 'Account closed');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.RjiTeam.title', 'Team seats')} sub={$t('app.screens.RjiTeam.sub', 'Share your RJI AI Business plan with people you invite. They join only when they accept.')} />
    <LoadState loading={!t && !err} err={err} empty={null} />
    {t?.memberOf ? <Card><Row title={`${$t('app.screens.RjiTeam.in', 'You are in the team of')} ${who(t.memberOf)}`} sub={t.memberOf.active ? `RJI AI plan: ${t.memberOf.tier}` : $t('app.screens.RjiTeam.inactive', 'This seat is not active right now.')} />
      <Btn small kind="danger" title={$t('app.screens.RjiTeam.leave', 'Leave this team')} onPress={() => act(call('POST', '/rji/team/leave'), 'You left the team')} /></Card> : null}
    {(t?.invites ?? []).map(p => <Card key={p.id}><Row title={`${who(p)} ${$t('app.screens.RjiTeam.invited_you', 'invited you to their team')}`} />
      <View style={{ flexDirection: 'row', gap: 8 }}><Btn small title={$t('app.screens.RjiTeam.accept', 'Accept')} onPress={() => act(call('POST', '/rji/team/accept', { ownerId: p.id }), 'You joined the team')} />
        <Btn small kind="ghost" title={$t('app.screens.RjiTeam.decline', 'Decline')} onPress={() => act(call('POST', '/rji/team/decline', { ownerId: p.id }), 'Declined')} /></View></Card>)}
    {t && t.seats > 0 ? <Card><Text style={[T.tiny, { color: k.soft }]}>{`${t.used} / ${t.seats} ${$t('app.screens.RjiTeam.used', 'SEATS USED')}`}</Text>
      {t.members.map(m => <Row key={m.id} title={who(m)} sub={m.status === 'active' ? $t('app.screens.RjiTeam.active', 'Joined') : $t('app.screens.RjiTeam.pending', 'Invited, waiting for their answer')}
        right={<Chip label={$t('app.screens.RjiTeam.remove', 'Remove')} color={C.pink} onPress={() => act(call('DELETE', `/rji/team/members/${m.id}`), 'Removed')} />} />)}
      {t.used < t.seats ? <><Field placeholder={$t('app.screens.RjiTeam.handle', '@id of the person')} value={handle} onChangeText={setHandle} autoCapitalize="none" />
        <Btn small title={$t('app.screens.RjiTeam.invite', 'Invite')} disabled={!handle.trim()} onPress={() => { act(call('POST', '/rji/team/invite', { handle: handle.trim() }), 'Invitation sent'); setHandle(''); }} /></> : null}</Card> : null}
    {t && t.seats === 0 && !t.memberOf ? <Card><Text style={[T.small, { color: k.ink }]}>{$t('app.screens.RjiTeam.none', 'Your plan has no team seats. They come with RJI AI Business.')}</Text>
      <Btn small kind="ghost" title={$t('app.screens.RjiTeam.plans', 'See plans')} onPress={() => navigation.navigate('RjiPlans')} /></Card> : null}
    {t?.note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{t.note}</Text> : null}
  </Screen>{toast}</View>;
}

type Lesson = { id: string; title: string; body: string; route: string; done: boolean };
type Learn = { lessons: Lesson[]; doneCount: number; aboutYou: { usedThisWeek: { feature: string; name: string; times: number }[]; notesRemembered: number; language: string } | null; note: string };
export function RjiLearn({ navigation }: any) {
  const on = useOn('rjiLearning'); const k = useSky();
  const [d, setD] = useState<Learn | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => call<Learn>('GET', '/rji/learning').then(setD).catch(e => setErr(e?.message ?? 'Could not load'));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Off title={$t('app.screens.RjiLearn.title', 'Learn RJI AI')} />;
  return <Screen>
    <Header title={$t('app.screens.RjiLearn.title', 'Learn RJI AI')} sub={d ? `${d.doneCount} / ${d.lessons.length} ${$t('app.screens.RjiLearn.done', 'done')}` : undefined} />
    <LoadState loading={!d && !err} err={err} empty={d && d.lessons.length === 0 ? $t('app.screens.RjiLearn.empty', 'No lessons yet.') : null} />
    {(d?.lessons ?? []).map(l => <Card key={l.id}><Text style={[T.body, { color: k.ink, fontWeight: '700' }]}>{l.title}</Text>
      <Text style={[T.small, { color: k.soft, marginTop: 4 }]}>{l.body}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}><Btn small title={$t('app.screens.RjiLearn.go', 'Take me there')} onPress={() => navigation.navigate(l.route)} />
        {l.done ? <Tag label={$t('app.screens.RjiLearn.isdone', 'Done')} color={k.accent} bg={k.surface} /> : <Btn small kind="ghost" title={$t('app.screens.RjiLearn.mark', 'Mark done')} onPress={() => call('POST', `/rji/learning/${l.id}/done`).then(load).catch(e => setErr(e?.message ?? 'Not saved'))} />}</View></Card>)}
    {d?.aboutYou ? <Card><Text style={[T.tiny, { color: k.soft }]}>{$t('app.screens.RjiLearn.about', 'YOUR OWN USE THIS WEEK')}</Text>
      {d.aboutYou.usedThisWeek.map(x => <Row key={x.feature} title={x.name} sub={`${x.times} ${$t('app.screens.RjiLearn.times', 'times')}`} />)}
      <Row title={`${d.aboutYou.notesRemembered} ${$t('app.screens.RjiLearn.notes', 'notes remembered')}`} sub={`${$t('app.screens.RjiLearn.lang', 'Language')}: ${d.aboutYou.language}`} />
      <Btn small kind="ghost" title={$t('app.screens.RjiLearn.clear', 'Clear my lesson marks')} onPress={() => call('DELETE', '/rji/learning').then(load).catch(e => setErr(e?.message ?? 'Not cleared'))} /></Card> : null}
    {d?.note ? <Text style={[T.small, { color: k.soft, marginTop: 8 }]}>{d.note}</Text> : null}
  </Screen>;
}

/** The ways in, shown in RJI AI settings only while each switch is on. */
export function RjiMoreEntries({ navigation }: { navigation: any }) {
  const f = useConfig(x => x.cfg.features as any);
  return <>
    {f.rjiLearning === true ? <Row title={$t('app.screens.RjiLearn.title', 'Learn RJI AI')} sub={$t('app.screens.RjiLearn.entry', 'Short lessons, each with “Take me there”')} onPress={() => navigation.navigate('RjiLearn')} /> : null}
    {f.rjiPhone === true ? <Row title={$t('app.screens.RjiPhone.title', 'Phone actions')} sub={$t('app.screens.RjiPhone.entry', 'Alarms, calls and apps in plain words')} onPress={() => navigation.navigate('RjiPhone')} /> : null}
    {f.rjiVision === true ? <Row title={$t('app.screens.RjiVision.title', 'Photo and video tools')} sub={$t('app.screens.RjiVision.entry', 'What is ready and what waits for a model')} onPress={() => navigation.navigate('RjiVision')} /> : null}
    {f.rjiTeam === true ? <Row title={$t('app.screens.RjiTeam.title', 'Team seats')} sub={$t('app.screens.RjiTeam.entry', 'Share a Business plan with people you invite')} onPress={() => navigation.navigate('RjiTeam')} /> : null}
  </>;
}

// Pets, part 2 (owner 15 Dec 2026; switches petRoutine, petWeight, petHelp, all OFF): the owner's care list with reminders, a weight log, and Help now.
// Only the owner opens this page. The owner writes every care item and time; the app gives no dose or schedule. A lost notice is shared by the owner only.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Share, StyleSheet, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen } from '../components/UI';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { cap } from '../lib/petCare';
import { date, dateTime } from '../lib/locale';
import { dueLine, planTabs, type Plan } from '../lib/petPlan';

const st = liveSheet(() => StyleSheet.create({ wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }, gap: { marginBottom: S.md }, top: { marginTop: S.md }, left: { marginTop: S.sm, alignSelf: 'flex-start' }, err: { color: C.danger, marginTop: S.sm } }));
const TAB = { routine: () => $t("app.screens.PetPlan.tab_care", "Care list"), weight: () => $t("app.screens.PetPlan.tab_weight", "Weight"), help: () => $t("app.screens.PetPlan.tab_help", "Help now") };

/** The button on the owner's own pet. Nothing is shown while every part is off. */
export function PetPlanEntry({ id, name }: { id: string; name: string }) {
  const nav = require('@react-navigation/native').useNavigation(); const [p, setP] = useState<Plan | null>(null);
  useEffect(() => { call<Plan>('GET', `/pets/plan/${id}`).then(setP).catch(() => setP(null)); }, [id]);
  if (!p || !planTabs(p.parts).length) return null;
  return <Card style={st.top}><Row icon="calendar" title={$t("app.screens.PetPlan.entry", "Care list, weight and help")} sub={p.today.length ? dueLine(p.today.length) : name} onPress={() => nav.navigate('PetPlan', { id })} /></Card>;
}

export function PetPlan({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined; const [p, setP] = useState<Plan | null>(null); const [err, setErr] = useState<string | null>(null); const [tab, setTab] = useState<'routine' | 'weight' | 'help' | null>(null);
  const load = () => { setErr(null); if (id) call<Plan>('GET', `/pets/plan/${id}`).then(setP).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(load, [id]);
  if (!id) return <Screen><Header title={$t("app.screens.PetPlan.title", "Pet care list")} /><Text style={T.small}>{$t("app.screens.PetPlan.open_first", "Open a pet from Pet Corner.")}</Text></Screen>;
  const tabs = p ? planTabs(p.parts) : []; const t = tab ?? tabs[0];
  return <Screen>
    <Header title={p?.name ?? $t("app.screens.PetPlan.title", "Pet care list")} sub={p ? cap(p.species) : undefined} />
    <LoadState loading={!p && !err} err={err} onRetry={load} />
    {p ? <>
      {tabs.length > 1 ? <View style={[st.wrap, st.gap, { marginTop: 0 }]}>{tabs.map(x => <Chip key={x} label={TAB[x]()} active={x === t} onPress={() => setTab(x)} />)}</View> : null}
      {t === 'routine' ? <Routine p={p} onPlan={setP} /> : t === 'weight' ? <Weight p={p} onPlan={setP} /> : t === 'help' ? <Help p={p} toMap={() => navigation.navigate('CityMap', { side: 'glow', layer: 'near:pets' })} /> : null}
    </> : null}
  </Screen>;
}

function useGo() {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (f: () => Promise<void>) => { setBusy(true); setMsg(''); try { await f(); } catch (e: any) { setMsg(e?.message ?? 'That did not work. Try again.'); } finally { setBusy(false); } };
  return { busy, msg, setMsg, go };
}

function Routine({ p, onPlan }: { p: Plan; onPlan: (p: Plan) => void }) {
  const { busy, msg, go } = useGo(); const [kind, setKind] = useState('tablet'); const [title, setTitle] = useState(''); const [every, setEvery] = useState('1'); const [start, setStart] = useState('0');
  const put = (care: Plan['care']) => onPlan({ ...p, care, today: care.filter(c => c.next <= Date.now() + 86_400_000).sort((a, b) => a.next - b.next) });
  const add = () => go(async () => { const first = Date.now() + Math.max(0, Number(start) || 0) * 86_400_000; put((await call<{ care: Plan['care'] }>('POST', `/pets/plan/${p.id}/care`, { kind, title: title.trim() || cap(kind), first, every: Math.max(0, Number(every) || 0) })).care); setTitle(''); });
  const done = (cid: string) => go(async () => put((await call<{ care: Plan['care'] }>('POST', `/pets/plan/${p.id}/care/${cid}/done`)).care));
  const del = async (cid: string) => { if (await confirm({ title: $t("app.screens.PetPlan.del_q", "Delete this care item?"), message: '', ok: $t("app.screens.PetPlan.delete", "Delete"), destructive: true })) go(async () => put((await call<{ care: Plan['care'] }>('DELETE', `/pets/plan/${p.id}/care/${cid}`)).care)); };
  return <>
    <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.today", "Today")}</Text>
      {p.today.length ? p.today.map(c => <Row key={c.id} title={c.title} sub={dateTime(c.next)} right={<Btn small title={$t("app.screens.PetPlan.done", "Done")} disabled={busy} onPress={() => done(c.id)} />} />)
        : <Text style={T.small}>{$t("app.screens.PetPlan.today_none", "Nothing due today.")}</Text>}</Card>
    <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.all", "Care list")}</Text>
      {p.care.map(c => <Row key={c.id} title={c.title} sub={c.every === 1 ? $t("app.screens.PetPlan.every_day", "Every day") : c.every ? $t("app.screens.PetPlan.every", "Every {n} days").replace('{n}', String(c.every)) : $t("app.screens.PetPlan.once", "Once")} right={<Btn small kind="ghost" title={$t("app.screens.PetPlan.delete", "Delete")} disabled={busy} onPress={() => del(c.id)} />} />)}
      {p.care.length ? null : <Text style={T.small}>{$t("app.screens.PetPlan.none", "No care items yet. Your vet's advice comes first.")}</Text>}</Card>
    <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.add", "Add a care item")}</Text>
      <View style={st.wrap}>{p.kinds.map(k => <Chip key={k} label={k === 'vet' ? $t("app.screens.PetPlan.vet_visit", "Vet visit") : cap(k)} active={k === kind} onPress={() => setKind(k)} />)}</View>
      <Field label={$t("app.screens.PetPlan.what", "What")} value={title} onChangeText={setTitle} maxLength={60} />
      <Field label={$t("app.screens.PetPlan.every_days", "Every how many days (0 = once)")} value={every} onChangeText={setEvery} keyboardType="number-pad" />
      <Field label={$t("app.screens.PetPlan.starts", "Starts in how many days")} value={start} onChangeText={setStart} keyboardType="number-pad" />
      <Btn style={st.top} title={$t("app.screens.PetPlan.add_btn", "Add")} disabled={busy} onPress={add} />
      <Text style={[T.tiny, st.top]}>{$t("app.screens.PetPlan.remind_note", "You get a reminder when an item is due.")}</Text>
      {msg ? <Text accessibilityRole="alert" style={[T.small, st.err]}>{msg}</Text> : null}</Card>
  </>;
}

function Weight({ p, onPlan }: { p: Plan; onPlan: (p: Plan) => void }) {
  const { busy, msg, go } = useGo(); const [kg, setKg] = useState('');
  const add = () => go(async () => { onPlan({ ...p, weights: (await call<{ weights: Plan['weights'] }>('POST', `/pets/plan/${p.id}/weights`, { kg: Number(kg.replace(',', '.')) })).weights }); setKg(''); });
  return <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.weight", "Weight log")}</Text>
    <Field label={$t("app.screens.PetPlan.kg", "Weight in kg")} value={kg} onChangeText={setKg} keyboardType="decimal-pad" />
    <Btn style={st.top} title={$t("app.screens.PetPlan.save", "Save")} disabled={busy || !(Number(kg.replace(',', '.')) > 0)} onPress={add} />
    {p.weights.map(w => <Row key={w.at} title={`${w.kg} kg`} sub={date(w.at)} />)}
    {p.weights.length ? null : <Text style={[T.small, st.top]}>{$t("app.screens.PetPlan.weight_none", "Nothing written yet.")}</Text>}
    {msg ? <Text accessibilityRole="alert" style={[T.small, st.err]}>{msg}</Text> : null}</Card>;
}

function Help({ p, toMap }: { p: Plan; toMap: () => void }) {
  const { busy, msg, go } = useGo(); const [f, setF] = useState({ seen: '', when: '', contact: '', more: '' }); const [text, setText] = useState('');
  const make = () => go(async () => setText((await call<{ text: string }>('POST', `/pets/help/${p.id}/lost`, f)).text));
  return <>
    <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.unwell", "Is your pet unwell?")}</Text>
      <Text style={T.small}>{$t("app.screens.PetPlan.vet_now", "If it is urgent, call a vet now.")}</Text>
      <Btn small icon="pin" style={st.left} title={$t("app.screens.PetPlan.find_vet", "Find a vet on the map")} onPress={toMap} /></Card>
    <Card style={st.gap}><Text style={T.h3}>{$t("app.screens.PetPlan.lost", "Is your pet lost?")}</Text>
      <Text style={T.small}>{$t("app.screens.PetPlan.lost_s", "Make a notice and share it yourself. Nothing is posted for you.")}</Text>
      <Field label={$t("app.screens.PetPlan.seen", "Last seen where")} value={f.seen} onChangeText={seen => setF({ ...f, seen })} maxLength={120} />
      <Field label={$t("app.screens.PetPlan.when", "When")} value={f.when} onChangeText={when => setF({ ...f, when })} maxLength={60} />
      <Field label={$t("app.screens.PetPlan.contact", "Contact to show")} value={f.contact} onChangeText={contact => setF({ ...f, contact })} maxLength={80} />
      <Field label={$t("app.screens.PetPlan.more", "More about your pet")} value={f.more} onChangeText={more => setF({ ...f, more })} maxLength={300} multiline />
      <Btn style={st.top} title={$t("app.screens.PetPlan.make", "Make notice")} disabled={busy} onPress={make} />
      {text ? <View accessibilityLiveRegion="polite" style={st.top}><Text style={T.body}>{text}</Text>
        <Btn small icon="send" style={st.left} title={$t("app.screens.PetPlan.share", "Share")} onPress={() => { Share.share({ message: text }).catch(() => undefined); }} /></View> : null}
      {msg ? <Text accessibilityRole="alert" style={[T.small, st.err]}>{msg}</Text> : null}</Card>
  </>;
}

import { confirm } from '../lib/dialog';
// R78 for verified winners (all OFF): prizes (gameRewards), their details (winnerDetails) and internships. Servers: r78_rewards.py, internships.py.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { PhoneField, validPhone } from '../components/PhoneField';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { useGet } from '../lib/useGet';
import { APPLY_STATUS, canWithdraw, fromSaved, rewardLine, toSend, type Details } from '../lib/competitions';
import { Ev } from '../lib/motionEvent';
import { date } from '../lib/locale';
import { count } from '../lib/plural';

const useOn = (k: 'gameRewards' | 'internships') => useConfig(s => (s.cfg.features as Record<string, unknown>)[k] === true) && online();
const day = (t: number) => date(new Date(t), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.Winners.off", "This isn't switched on right now.")} of={of} /></Screen>;

export function GamePrizes() {
  const on = useOn('gameRewards'); const { d, err, load } = useGet<{ items: { key: string; type: string; name: string; amount?: number | null; status: string; at: number }[]; note: string }>(on ? '/me/r78/rewards' : null); const title = $t("app.screens.Winners.prizes", "My prizes");
  if (!on) return <Off title={title} of={['gameRewards']} />;
  return <Screen onRefresh={load}><Header title={title} />
    {d?.items.length ? <Card>{d.items.map(r => <Ev key={r.key} motionKey="glow.game_shared_reward" kind="pop"><Row icon="gift" title={r.name} sub={`${rewardLine(r)} · ${day(r.at)}`} /></Ev>)}</Card> : <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? $t("app.screens.Winners.no_prizes", "No prizes yet.") : null} />}
    {d ? <Text style={[T.small, { marginTop: S.md }]}>{d.note}</Text> : null}<DetailsForm /></Screen>;
}

const sure = async (go: () => void) => { if (await confirm({ title: 'Delete your saved details?', ok: 'Delete', cancel: 'Keep', destructive: true })) go(); };
/** What a winner shares with LoopVib staff. Address, phone and email are kept encrypted and never shown to anybody else. */
export function DetailsForm({ savedOnly }: { savedOnly?: boolean }) {
  const { d, err, load } = useGet<any>(online() ? '/me/r78/details' : null); const [edit, setEdit] = useState<Details | null>(null); const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  if (!d) return err ? <LoadState err={err} onRetry={load} /> : null;
  if (savedOnly ? !d.saved : !d.saved && !d.can) return null;   // the form is only for winners of 18 or over; what is saved can always be seen and deleted
  const f = edit ?? fromSaved(d); const set = (k: keyof Details) => (v: string) => setEdit({ ...f, [k]: v });
  const run = async (method: string, body?: object) => { setBusy(true); try { await call(method, '/me/r78/details', body); await load(); setEdit(null); setOk(false); show(body ? 'Saved' : 'Deleted'); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return <Section title={$t("app.screens.Winners.details", "My details")}><Card>{d.can ? <>
    <Field label={$t("app.screens.Winners.name", "Name")} value={f.name} onChangeText={set('name')} maxLength={80} /><Field label={$t("app.screens.Winners.location", "City")} value={f.location} onChangeText={set('location')} maxLength={80} />
    <Field label={$t("app.screens.Winners.profession", "Work or study")} value={f.profession} onChangeText={set('profession')} maxLength={80} /><Field label={$t("app.screens.Winners.skills", "Skills, with commas between them")} value={f.skills} onChangeText={set('skills')} maxLength={400} />
    <Text style={T.small}>{$t("app.screens.Winners.private", "Only LoopVib staff can read the next three, and each time is recorded.")}</Text>
    <PhoneField label={$t("app.screens.Winners.phone", "Phone (optional)")} value={f.phone} onChange={set('phone')} /><Field label={$t("app.screens.Winners.email", "Email (optional)")} value={f.email} onChangeText={set('email')} maxLength={120} keyboardType="email-address" autoCapitalize="none" />
    <Field label={$t("app.screens.Winners.address", "Address for prizes (optional)")} value={f.address} onChangeText={set('address')} maxLength={300} multiline />
    <Row title={$t("app.screens.Winners.agree", "I agree that LoopVib staff use these for my prizes and applications")} right={<Toggle value={ok} onChange={setOk} label={$t("app.screens.Winners.agree", "I agree that LoopVib staff use these for my prizes and applications")} />} />
    <View style={{ flexDirection: 'row', gap: S.sm }}><Btn small title={$t("app.screens.Winners.save", "Save")} disabled={busy || !ok || f.name.trim().length < 2 || (!!f.phone && !validPhone(f.phone))} onPress={() => run('PUT', toSend(f))} /></View></>
      : <Text selectable style={T.body}>{[f.name, f.location, f.profession, f.skills, f.phone, f.email, f.address].filter(Boolean).join('\n')}</Text>}
    {d.saved ? <Btn small kind="danger" style={{ marginTop: S.sm }} title={$t("app.screens.Winners.delete", "Delete my details")} disabled={busy} onPress={() => sure(() => run('DELETE'))} /> : null}</Card>{toast}</Section>;
}

type Prog = { id: string; title: string; partner: string; about: string; seats: number | null; closesAt: number; applied: string | null };
type App = { programme: string; status: string; at: number; history: { status: string; at: number }[]; certificate: string | null };
export function Internships() {
  const on = useOn('internships'); const p = useGet<{ eligible: boolean; items: Prog[]; note: string }>(on ? '/internships' : null); const a = useGet<{ items: App[] }>(on ? '/me/internships' : null);
  const [ask, setAsk] = useState<string | null>(null); const [sent, setSent] = useState<string | null>(null); const [ok, setOk] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast(); const title = $t("app.screens.Winners.internships", "Internships"); if (!on) return <Off title={title} of={['internships']} />;
  const reload = () => Promise.all([p.load(), a.load()]);
  const run = async (method: string, path: string, body?: object) => { if (busy) return; setBusy(true); try { await call(method, path, body); setSent(method === 'POST' ? ask : null); await reload(); setAsk(null); setOk(false); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const name = (id: string) => p.d?.items.find(x => x.id === id)?.title ?? id.replace(/-/g, ' ');
  return <View style={{ flex: 1 }}><Screen onRefresh={reload}><Header title={title} />
    {a.d?.items.length ? <Section title={$t("app.screens.Winners.mine", "My applications")}>{a.d.items.map(x => <Card key={x.programme} style={{ marginBottom: S.sm }}><Text style={T.h3}>{name(x.programme)}</Text>
      {x.history.map((h, i) => <Text key={i} style={T.small}>{`${APPLY_STATUS[h.status] ?? h.status} · ${day(h.at)}`}</Text>)}{x.certificate ? <Text selectable style={[T.body, { marginTop: 4 }]}>{`Certificate ${x.certificate}`}</Text> : null}
      {canWithdraw(x.status) ? <Btn small kind="ghost" title={$t("app.screens.Winners.withdraw", "Withdraw")} disabled={busy} onPress={() => run('DELETE', `/me/internships/${encodeURIComponent(x.programme)}`)} /> : null}</Card>)}</Section> : a.err ? <LoadState err={a.err} onRetry={a.load} /> : null}
    {!p.d ? <LoadState loading={!p.err} err={p.err} onRetry={p.load} /> : !p.d.eligible ? <Text style={T.body}>{$t("app.screens.Winners.who", "Internships are for verified competition winners aged 18 or over.")}</Text>
      : p.d.items.map(x => <Card key={x.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{x.title}</Text><Text style={T.small}>{[x.partner, x.seats ? count(x.seats, $t("app.screens.Winners.place_one", "place"), $t("app.screens.Winners.place_other", "places")) : '', `apply by ${day(x.closesAt)}`].filter(Boolean).join(' · ')}</Text>{x.about ? <Text style={[T.body, { marginTop: 4 }]}>{x.about}</Text> : null}
        {x.applied && x.applied !== 'withdrawn' ? <Ev motionKey="both.apply_sent" kind="pop" when={sent === x.id}><Text style={[T.small, { marginTop: S.sm }]}>{APPLY_STATUS[x.applied] ?? x.applied}</Text></Ev> : ask === x.id ? <><Row title={$t("app.screens.Winners.share", "Share my saved details with LoopVib staff for this")} right={<Toggle value={ok} onChange={setOk} label={$t("app.screens.Winners.share", "Share my saved details with LoopVib staff for this")} />} />
          <Btn small title={$t("app.screens.Winners.send", "Send application")} disabled={busy || !ok} onPress={() => run('POST', `/internships/${encodeURIComponent(x.id)}/apply`, { consent: true })} /></> : <Btn small title={$t("app.screens.Winners.apply", "Apply")} style={{ marginTop: S.sm }} onPress={() => { setAsk(x.id); setOk(false); }} />}</Card>)}
    {p.d?.eligible && !p.d.items.length ? <Text style={T.small}>{$t("app.screens.Winners.none", "No internships are open right now.")}</Text> : null}
    {p.d?.eligible ? <><Text style={[T.small, { marginTop: S.sm }]}>{p.d.note}</Text><DetailsForm /></> : null}</Screen>{toast}</View>;
}

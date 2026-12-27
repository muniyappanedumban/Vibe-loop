// Creator tools, part 2 (backend/app/routes_creator_tools.py, switch creatorTools, OFF): series and outlines, reviews between creators,
// a soft launch of one's own Drop, and asking somebody to take theirs down.
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Row, Screen, Section, Segmented, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useSwitch } from '../lib/config';
import { useGet } from './CreatorBooks';
import { PlannerDates } from './CreatorLearn';
import { dateTime } from '../lib/locale';

const useRun = () => { const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (f: () => Promise<unknown>, done?: string) => { if (busy) return; setBusy(true); try { await f(); if (done) show(done); } catch (e: any) { show(e?.message ?? 'That did not work', 'err'); } finally { setBusy(false); } };
  return { toast, busy, run }; };
type Tab = 'series' | 'dates' | 'outlines' | 'reviews';

/** Starts again for another account. */
export function CreatorPlan(p: any) { const me = useSession(s => s.activeId); return <Plan key={me} {...p} />; }
function Plan({ navigation, route }: any) {
  const [tab, setTab] = useState<Tab>(route?.params?.tab ?? 'series'); const u = useRun();
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorPlan.planning", "Planning")} sub={$t("app.screens.CreatorPlan.series_outlines_reviews", "Series, outlines and reviews")} />
    <Segmented<Tab> value={tab} onChange={setTab} options={[{ key: 'series', label: $t("app.screens.CreatorPlan.series", "Series") }, { key: 'dates', label: $t("app.screens.CreatorPlan.dates", "Dates") }, { key: 'outlines', label: $t("app.screens.CreatorPlan.outlines", "Outlines") }, { key: 'reviews', label: $t("app.screens.CreatorPlan.reviews", "Reviews") }]} />
    <View style={{ height: S.md }} />{tab === 'series' ? <SeriesList navigation={navigation} u={u} /> : tab === 'dates' ? <PlannerDates busy={u.busy} act={u.run} /> : tab === 'outlines' ? <Outlines u={u} /> : <Reviews navigation={navigation} u={u} />}</Screen>{u.toast}</View>;
}

type Episode = { title: string; note: string };
type Series = { id: string; title: string; plan: Episode[]; posts: string[] };
function SeriesList({ navigation, u: { busy, run } }: any) {
  const { a, load, wait } = useGet<{ items: Series[] }>('/me/series');
  const [title, setTitle] = useState(''); const [open, setOpen] = useState(''); const [ep, setEp] = useState(''); const [sure, setSure] = useState('');
  const drops = useSwitch('dropSeries');   // S20.7: series made of posts that are out already; a list of its own, so both are shown
  const plan = (s: Series, next: Episode[]) => run(async () => { await call('PUT', `/me/series/${s.id}`, { plan: next }); setEp(''); load(); });
  return <>{wait ?? <>
    {a!.items.map(s => <Card key={s.id} style={{ marginBottom: 10 }}>
      <Row icon="film" title={s.title} sub={[s.plan.length === 1 ? '1 episode planned' : `${s.plan.length} episodes planned`, `${s.posts.length} out`].join(', ')} onPress={() => { setOpen(open === s.id ? '' : s.id); setEp(''); setSure(''); }} />
      {open === s.id ? <>
        {s.plan.map((e, i) => <Row key={i} icon="book" title={e.title} sub={e.note || undefined} right={<Btn small kind="ghost" title={$t("app.screens.CreatorPlan.remove", "Remove")} disabled={busy} onPress={() => plan(s, s.plan.filter((_, k) => k !== i))} />} />)}
        {s.posts.map((id, i) => <Row key={id} icon="play" title={`Episode ${i + 1}`} onPress={() => navigation.navigate('PostDetail', { id })} />)}
        <Field placeholder={$t("app.screens.CreatorPlan.next_episode", "Next episode")} value={ep} onChangeText={setEp} maxLength={80} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t("app.screens.CreatorPlan.add_episode", "Add episode")} disabled={busy || !ep.trim()} onPress={() => plan(s, [...s.plan, { title: ep.trim(), note: '' }])} />
          <Btn small kind="danger" title={sure === s.id ? 'Yes, delete the series' : 'Delete'} disabled={busy} onPress={() => { if (sure !== s.id) return setSure(s.id); run(async () => { await call('DELETE', `/me/series/${s.id}`); load(); }, 'Deleted. Your posts stay.'); }} /></View></> : null}
    </Card>)}
    <Section title={$t("app.screens.CreatorPlan.new_series", "New series")}><Card><Field placeholder={$t("app.screens.CreatorPlan.name_of_the_series", "Name of the series")} value={title} onChangeText={setTitle} maxLength={80} />
      <Btn small title={$t("app.screens.CreatorPlan.create", "Create")} disabled={busy || title.trim().length < 2} onPress={() => run(async () => { await call('POST', '/me/series', { title: title.trim() }); setTitle(''); load(); })} /></Card></Section></>}
    {drops ? <Card style={{ marginTop: S.md }}><Row icon="layers" title={$t("app.screens.CreatorPlan.post_series", "Series of your posts")} sub={$t("app.screens.CreatorPlan.post_series_sub", "Put posts that are already out in order")} onPress={() => navigation.navigate('DropSeries')} /></Card> : null}</>;
}

type Part = { heading: string; notes: string; researchIds: string[] };
function Outlines({ u: { busy, run } }: { u: ReturnType<typeof useRun> }) {
  const { a, load, wait } = useGet<{ items: { id: string; title: string }[] }>('/me/outlines'); const [o, setO] = useState<{ id: string; title: string; sections: Part[] } | null>(null);
  const part = (i: number, x: Partial<Part>) => setO({ ...o!, sections: o!.sections.map((s, k) => (k === i ? { ...s, ...x } : s)) });
  if (o) return <><Card><Field label={$t("app.screens.CreatorPlan.title", "Title")} value={o.title} onChangeText={title => setO({ ...o, title })} maxLength={120} />
    {o.sections.map((s, i) => <View key={i} style={{ marginTop: S.md }}><Field label={`Part ${i + 1}`} value={s.heading} onChangeText={heading => part(i, { heading })} maxLength={120} /><Field multiline placeholder={$t("app.screens.CreatorPlan.what_you_want_to_say", "What you want to say")} value={s.notes} onChangeText={notes => part(i, { notes })} maxLength={4000} />
      <Btn small kind="ghost" title={$t("app.screens.CreatorPlan.remove_part", "Remove part")} onPress={() => setO({ ...o, sections: o.sections.filter((_, k) => k !== i) })} /></View>)}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}><Btn small kind="ghost" title={$t("app.screens.CreatorPlan.add_part", "Add part")} disabled={o.sections.length >= 60} onPress={() => setO({ ...o, sections: [...o.sections, { heading: '', notes: '', researchIds: [] }] })} />
      <Btn small title={$t("app.screens.CreatorPlan.save", "Save")} disabled={busy || o.title.trim().length < 2} onPress={() => run(async () => { await call('PUT', `/me/outlines/${o.id}`, { title: o.title.trim(), sections: o.sections.map(({ heading, notes, researchIds }) => ({ heading, notes, researchIds })) }); setO(null); load(); }, 'Saved')} />
      <Btn small kind="ghost" title={$t("app.screens.CreatorPlan.close", "Close without saving")} onPress={() => setO(null)} />
      {a?.items.some(x => x.id === o.id) ? <Btn small kind="danger" title={$t("app.screens.CreatorPlan.delete", "Delete")} disabled={busy} onPress={() => run(async () => { await call('DELETE', `/me/outlines/${o.id}`); setO(null); load(); }, 'Deleted')} /> : null}</View></Card></>;
  return <>{wait ?? <>{a!.items.length ? <Card>{a!.items.map(x => <Row key={x.id} icon="book" title={x.title} onPress={() => run(async () => { const r = await call<any>('GET', `/me/outlines/${x.id}`); setO({ id: x.id, title: r.title, sections: r.sections }); })} />)}</Card> : <Text style={T.small}>{$t("app.screens.CreatorPlan.no_outlines_yet", "No outlines yet.")}</Text>}
    <Btn small title={$t("app.screens.CreatorPlan.new_outline", "New outline")} icon="plus" style={{ marginTop: S.md }} onPress={() => setO({ id: `o${Date.now().toString(36)}`, title: '', sections: [{ heading: '', notes: '', researchIds: [] }] })} /></>}</>;
}

type Review = { id: string; postId: string; note: string; status: 'open' | 'approved' | 'changes'; reply: string; with: string };
const SAID = { open: 'Waiting', approved: 'Looks good', changes: 'Asked for changes' };
function Reviews({ navigation, u: { busy, run } }: any) {
  const { a, load, wait } = useGet<{ toMe: Review[]; byMe: Review[] }>('/me/reviews'); const [note, setNote] = useState<Record<string, string>>({});
  const say = (r: Review, status: string) => run(async () => { await call('POST', `/reviews/${r.id}`, { status, note: note[r.id] ?? '' }); load(); }, 'Sent');
  const see = (r: Review) => navigation.navigate('PostDetail', { id: r.postId });
  return <>{wait ?? <>
    <Section title={$t("app.screens.CreatorPlan.asked_of_you", "Asked of you")}>{a!.toMe.length ? a!.toMe.slice().reverse().map(r => <Card key={r.id} style={{ marginBottom: 10 }}><Row icon="eye" title={`${r.with}’s post`} sub={r.note || undefined} onPress={() => see(r)} />
      {r.status === 'open' ? <><Field placeholder={$t("app.screens.CreatorPlan.your_answer", "Your answer (optional)")} value={note[r.id] ?? ''} onChangeText={v => setNote({ ...note, [r.id]: v })} maxLength={1000} multiline /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={SAID.approved} disabled={busy} onPress={() => say(r, 'approved')} /><Btn small kind="ghost" title={$t("app.screens.CreatorPlan.ask_for_changes", "Ask for changes")} disabled={busy} onPress={() => say(r, 'changes')} /></View></> : <Text style={T.small}>{SAID[r.status]}</Text>}</Card>) : <Text style={T.small}>{$t("app.screens.CreatorPlan.nobody_asked_you", "Nobody has asked you yet.")}</Text>}</Section>
    <Section title={$t("app.screens.CreatorPlan.your_drops", "Your Drops")}>{a!.byMe.length ? <Card>{a!.byMe.slice().reverse().map(r => <Row key={r.id} icon="eye" title={`${r.with}: ${SAID[r.status]}`} sub={r.reply || undefined} onPress={() => see(r)} />)}</Card> : <Text style={T.small}>{$t("app.screens.CreatorPlan.ask_from_the_menu", "Open the menu of a Drop and choose Drop tools to ask somebody.")}</Text>}</Section></>}</>;
}

/** Of one's own Drop, from its menu. */
export function DropTools({ route }: any) {
  const id = String(route?.params?.id ?? ''); const { a, load, wait } = useGet<{ experimental: boolean }>(`/posts/${encodeURIComponent(id)}/creator-tags`); const { toast, busy, run } = useRun(); const [who, setWho] = useState(''); const [note, setNote] = useState(''); const { a: launches } = useGet<{ items: { postId: string; state: string; publicAt: number }[] }>('/me/soft-launches'); const [soft, setSoft] = useState<number | null>(null);
  const going = launches?.items.find(x => x.postId === id && x.state === 'circle'); useEffect(() => { if (going) setSoft(going.publicAt); }, [going?.publicAt]);
  const start = (hours: number) => run(async () => { const r = await call<{ publicAt: number }>('POST', `/posts/${id}/soft-launch`, { hours }); setSoft(r.publicAt); });
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorPlan.drop_tools", "Drop tools")} />{wait ?? <>
    <Section title={$t("app.screens.CreatorPlan.ask_for_a_review", "Ask for a review")}><Card><Field label={$t("app.screens.CreatorPlan.username", "Username")} autoCapitalize="none" value={who} onChangeText={setWho} maxLength={40} placeholder="@name" /><Field label={$t("app.screens.CreatorPlan.what_should_they_look_at", "What should they look at?")} value={note} onChangeText={setNote} maxLength={500} multiline />
      <Btn small title={$t("app.screens.CreatorPlan.ask", "Ask")} disabled={busy || who.trim().replace('@', '').length < 2} onPress={() => run(async () => { await call('POST', `/posts/${id}/review-request`, { reviewer: who.trim(), note: note.trim() }); setWho(''); setNote(''); }, 'Asked')} /></Card></Section>
    <Section title={$t("app.screens.CreatorPlan.close_friends_first", "Close friends first")}><Card>{soft ? <><Text style={T.body}>{sayWith($t('app.screens.CreatorPlan.only_your_close_circle_sees_it_until', "Only your close circle sees it until {x}"), dateTime(new Date(soft), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' }))}.</Text><Btn small kind="ghost" title={$t("app.screens.CreatorPlan.open_to_everyone_now", "Open to everyone now")} disabled={busy} onPress={() => run(async () => { await call('DELETE', `/posts/${id}/soft-launch`); setSoft(null); }, 'Everyone can see it')} style={{ marginTop: S.sm }} /></>
      : <><Text style={T.small}>{$t("app.screens.CreatorPlan.soft_launch_text", "Only your close circle sees the Drop at first. Then it opens to everyone by itself.")}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{[1, 6, 24].map(h => <Chip key={h} label={h === 1 ? 'For 1 hour' : `For ${h} hours`} onPress={() => start(h)} />)}</View></>}</Card></Section>
    <Section title={$t("app.screens.CreatorPlan.a_test", "A test")}><Card><Text style={T.small}>{$t("app.screens.CreatorPlan.mark_text", "A test Drop isn’t counted when we check what you can earn.")}</Text>
      <Btn small kind="ghost" title={a!.experimental ? 'It is no test' : 'Mark as a test'} disabled={busy} onPress={() => run(async () => { await call('PUT', `/posts/${id}/experimental`, { on: !a!.experimental }); load(); })} style={{ marginTop: S.sm }} /></Card></Section></>}
  </Screen>{toast}</View>;
}

const WHY: [string, string][] = [['i_am_in_it', 'I am in it'], ['private_info', 'It shows something private'], ['my_content', 'It is mine'], ['outdated', 'It is out of date'], ['other', 'Something else']];
/** Of somebody else's Drop, from its menu: a polite question. Reporting to LoopVib stays as it is. */
export function AskRemoval({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const [why, setWhy] = useState(''); const [note, setNote] = useState(''); const { toast, busy, run } = useRun();
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.CreatorPlan.ask_them_to_take_it_down", "Ask them to take it down")} sub={$t("app.screens.CreatorPlan.they_see_your_name", "They see your name and decide. To tell LoopVib, use Report instead.")} /><Card>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{WHY.map(([k, l]) => <Chip key={k} label={l} active={why === k} onPress={() => setWhy(k)} />)}</View>
    <Field placeholder={$t("app.screens.CreatorPlan.say_more", "Say more (optional)")} value={note} onChangeText={setNote} maxLength={300} multiline />
    <Btn title={$t("app.screens.CreatorPlan.send", "Send")} disabled={busy || !why} onPress={() => run(async () => { await call('POST', `/posts/${id}/removal-request`, { reason: why, note: note.trim() }); navigation.goBack(); })} /></Card></Screen>{toast}</View>;
}

import { SessionsLink } from '../LoopSessions';
import { OnMap } from '../../components/OnMap';
import { SkyGlyph } from '../../components/SkyGlyph';
import { t as $t, useConfig } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { ReportFlag } from '../../components/ReportFlag';
import { FixedFooter, FooterHost } from '../../components/UI';
import { CollapsibleSection } from '../../components/Collapsible';
// Add-on batch 13 (Glow): Curious Corner · Wander Lists · Tongue Swap · Lend-a-Hand.
// Every screen talks to /addons/b13/* — the server enforces each switch (addons.glow.*), every limit and every privacy rule.
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text, ActivityIndicator, Pressable } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../../theme/tokens';
import { Screen, Header, Card, Row, Section, Btn, Field, Chip, Tag, useToast } from '../../components/UI';
import { call, useSession } from '../../lib/api';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { ago } from '../../lib/util';
import { parseWhen } from '../../lib/whenField';
import type { AddonEntry } from './B2';
import { Mo } from '../../lib/motionKit';

type U = { id: string; name: string; handle: string } | null;

function useLoad<X>(path: string | null): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!path) return; setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  usePulled(load);
  useFocusEffect(load);
  return [d, err, load];
}
const Wait = ({ err, retry }: { err: string | null; retry: () => void }) => err
  ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.extras.B13.try_again", "Try again")} onPress={retry} style={{ marginTop: 10 }} /></Card>
  : <ActivityIndicator style={{ marginTop: 30 }} color={C.violet} />;
const Empty = ({ text }: { text: string }) => <Text style={T.small}>{text}</Text>;
function useAct(show: (m: string, k?: 'ok' | 'err') => void, after: () => void) {
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<any>, ok?: string) => { setBusy(true); try { await fn(); after(); if (ok) show(ok); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return { busy, run };
}
const Pill = ({ label, onPress, active, a11y }: { label: string; onPress: () => void; active?: boolean; a11y: string }) =>
  <Pressable accessibilityRole="button" accessibilityLabel={a11y} onPress={onPress} hitSlop={6}>
    <Tag label={label} color={active ? C.violet : C.inkSoft} bg={active ? C.violetSoft : C.track} /></Pressable>;
const Chips = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{children}</View>;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

// ---------------- Curious Corner (Q&A) ----------------
type Ans = { id: string; text: string; at: number; user: U; mine: boolean; upvotes: number; upvoted: boolean; best: boolean };
type Q = { id: string; title: string; body: string; tags: string[]; at: number; user: U; mine: boolean; answers: number; solved: boolean; list?: Ans[]; myAnswer?: Ans | null };
type Leader = { user: U; best: number; points: number };
export function CuriousCorner({ navigation }: any) {
  const { toast, show } = useToast();
  const [tag, setTag] = useState<string | null>(null); const [filter, setFilter] = useState<'all' | 'open' | 'solved' | 'mine'>('all'); const [search, setSearch] = useState(''); const [q, setQ] = useState('');
  const path = `/addons/b13/questions?filter=${filter}${tag ? `&tag=${encodeURIComponent(tag)}` : ''}${q ? `&q=${encodeURIComponent(q)}` : ''}`;
  const [d, err, reload] = useLoad<{ questions: Q[]; tags: string[]; myPoints: number }>(path);
  const [lb, lbErr, reloadLb] = useLoad<{ perBest: number; leaders: Leader[]; myPoints: number }>('/addons/b13/questions/leaders');
  const { busy, run } = useAct(show, () => { reload(); reloadLb(); });
  const [f, setF] = useState({ title: '', body: '', tags: '' });
  const ask = () => run(async () => {
    const tags = f.tags.split(/[,\s]+/).map(t => t.trim()).filter(Boolean);
    const r = await call<Q>('POST', '/addons/b13/questions', { title: f.title.trim(), body: f.body.trim(), tags });
    setF({ title: '', body: '', tags: '' }); navigation.navigate('CuriousQuestion', { id: r.id });
  }, 'Question posted');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B13.curious_corner", "Curious Corner")} sub={`Ask the community · best answers earn points${d ? ` · you have ${d.myPoints}` : ''}`} />
    <Card>
      <Field label={$t("app.screens.extras.B13.your_question", "Your question")} value={f.title} onChangeText={v => setF({ ...f, title: v })} maxLength={140} placeholder={$t("app.screens.extras.B13.where_s_the_best_filter_coffee_near_mg_r", "Where's the best filter coffee near MG Road?")} />
      <Field label={$t("app.screens.extras.B13.details_optional", "Details (optional)")} value={f.body} onChangeText={v => setF({ ...f, body: v })} maxLength={1000} multiline placeholder={$t("app.screens.extras.B13.add_context_so_people_can_help", "Add context so people can help")} />
      <Field label={$t("app.screens.extras.B13.tags_1_5_comma_separated", "Tags (1–5, comma separated)")} value={f.tags} onChangeText={v => setF({ ...f, tags: v })} maxLength={140} autoCapitalize="none" placeholder={$t("app.screens.extras.B13.coffee_bengaluru", "coffee, bengaluru")} />
      <Btn title={busy ? 'Posting…' : 'Ask'} icon="bulb" disabled={busy || f.title.trim().length < 10 || !f.tags.trim()} onPress={ask} />
    </Card>
    <Section title={$t("app.screens.extras.B13.questions", "Questions")}>
      <Field value={search} onChangeText={setSearch} onSubmitEditing={() => setQ(search.trim())} returnKeyType="search" maxLength={80} placeholder={$t("app.screens.extras.B13.search_questions", "Search questions")} />
      <Chips>{(['all', 'open', 'solved', 'mine'] as const).map(x => <Chip key={x} label={x[0].toUpperCase() + x.slice(1)} active={filter === x} onPress={() => setFilter(x)} />)}</Chips>
      {d?.tags.length ? <Chips>{d.tags.map(t => <Pill key={t} label={`#${t}`} active={tag === t} a11y={`Filter by ${t}`} onPress={() => setTag(tag === t ? null : t)} />)}</Chips> : null}
      {!d ? <Wait err={err} retry={reload} /> : <Card>
        {d.questions.map(x => <Row key={x.id} icon={x.solved ? 'check' : 'bulb'} title={x.title}
          sub={`${x.user?.name ?? 'Someone'} · ${x.answers} answer${x.answers === 1 ? '' : 's'} · ${x.tags.map(t => '#' + t).join(' ')} · ${ago(x.at)}`}
          right={x.solved ? <Tag label={$t("app.screens.extras.B13.solved", "SOLVED")} color={C.money} bg={C.moneySoft} /> : undefined} onPress={() => navigation.navigate('CuriousQuestion', { id: x.id })} />)}
        {!d.questions.length ? <Empty text={q || tag || filter !== 'all' ? 'Nothing matches — try another filter.' : 'No questions yet — ask the first one.'} /> : null}
      </Card>}
    </Section>
    <Section title={`Top helpers${lb ? ` · ${lb.perBest} pts per best answer` : ''}`}><Card>
      {(lb?.leaders ?? []).map((l, i) => <Row key={l.user?.id ?? i} icon="trophy" title={`#${i + 1} ${l.user?.name ?? 'Someone'}`} sub={`${l.best} best answer${l.best === 1 ? '' : 's'}`} right={<Tag label={`${l.points} pts`} />} />)}
      {lb && !lb.leaders.length ? <Empty text="No best answers picked yet." /> : null}
      {!lb ? <Wait err={lbErr} retry={reloadLb} /> : null}
    </Card></Section>
  </Screen>{toast}</View>;
}
export function CuriousQuestion({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Q>(id ? `/addons/b13/questions/${id}` : null); const { busy, run } = useAct(show, reload);
  const [txt, setTxt] = useState('');
  if (!id) return <Screen><Header title={$t("app.screens.extras.B13.question", "Question")} /><Card><Empty text="Open a question from Curious Corner." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B13.question", "Question")} sub={d ? `${d.answers} answer${d.answers === 1 ? '' : 's'}${d.solved ? ' · solved' : ''}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }}>
        <Text style={T.h2}>{d.title}</Text>
        {d.body ? <Text style={[T.body, { marginTop: 6 }]}>{d.body}</Text> : null}
        <Text style={[T.small, { marginTop: 6 }]}>{d.user?.name ?? 'Someone'} · {ago(d.at)}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{d.tags.map(t => <Tag key={t} label={`#${t}`} />)}<ReportFlag id={`question:${d.id}`} mine={d.mine} /></View>
      </Card>
      {!d.mine ? <Card style={{ marginTop: S.md }}>
        <Field label={d.myAnswer ? 'Edit your answer' : 'Your answer'} value={txt} onChangeText={setTxt} multiline maxLength={1000} placeholder={d.myAnswer?.text ?? 'Share what you know'} />
        <Btn title={busy ? 'Sending…' : d.myAnswer ? 'Update answer' : 'Answer'} disabled={busy || txt.trim().length < 2}
          onPress={() => run(() => call('POST', `/addons/b13/questions/${id}/answer`, { text: txt.trim() }).then(() => setTxt('')), 'Answer saved')} />
      </Card> : <Card style={{ marginTop: S.md }}><Empty text="Tap “Pick best” on the answer that helped you most — its author earns points." /></Card>}
      <CollapsibleSection screen="CuriousQuestion" id="answers" index={0} title={$t("app.screens.extras.B13.answers", "Answers")}><Card>
        {(d.list ?? []).map(a => <View key={a.id} style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.line }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            <Text style={[T.tiny, { flex: 1 }]}>{a.user?.name ?? 'Someone'}{a.mine ? ' (you)' : ''} · {ago(a.at)}</Text>
            {a.best ? <Tag label={$t("app.screens.extras.B13.best_answer", "BEST ANSWER")} color={C.money} bg={C.moneySoft} /> : null}
          </View>
          <Text style={[T.body, { marginTop: 4 }]}>{a.text}</Text>
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
            {a.mine ? <Tag label={`▲ ${a.upvotes}`} /> : <Pill label={`${a.upvoted ? '▲' : '△'} ${a.upvotes}`} active={a.upvoted} a11y="Upvote answer" onPress={() => !busy && run(() => call('POST', `/addons/b13/answers/${a.id}/upvote`))} />}
            {d.mine ? <Pill label={a.best ? 'Unmark best' : 'Pick best'} active={a.best} a11y="Mark best answer" onPress={() => !busy && run(() => call('POST', `/addons/b13/answers/${a.id}/best`), a.best ? 'Unmarked' : 'Marked as best')} /> : null}
            {a.mine ? <Pill label={$t("app.screens.extras.B13.delete", "Delete")} a11y="Delete my answer" onPress={() => !busy && run(() => call('DELETE', `/addons/b13/answers/${a.id}`), 'Answer deleted')} /> : null}<ReportFlag id={`answer:${a.id}`} mine={a.mine} />
          </View>
        </View>)}
        {!(d.list ?? []).length ? <Empty text="No answers yet." /> : null}
      </Card></CollapsibleSection>
      {d.mine ? <Btn kind="danger" title={$t("app.screens.extras.B13.delete_question", "Delete question")} disabled={busy} style={{ marginTop: S.lg }} onPress={() => run(() => call('DELETE', `/addons/b13/questions/${id}`).then(() => navigation.goBack()), 'Deleted')} /> : null}
    </>}
  </Screen>{toast}</View>;
}

// ---------------- Wander Lists (Local Guides) ----------------
type Stop = { name: string; note: string; gemId: string | null; area: string; gem: { id: string; category: string; why: string; upvotes: number } | null };
type Guide = { id: string; title: string; city: string; blurb: string; at: number; updatedAt: number; user: U; mine: boolean; stopCount: number; followers: number; following: boolean; stops?: Stop[] };
export function WanderLists({ navigation }: any) {
  const [view, setView] = useState<'all' | 'following' | 'mine'>('all'); const [city, setCity] = useState<string | null>(null);
  const [d, err, reload] = useLoad<{ cities: string[]; guides: Guide[] }>(`/addons/b13/guides?view=${view}${city ? `&city=${encodeURIComponent(city)}` : ''}`);
  return <Screen>
    <Header title={$t("app.screens.extras.B13.wander_lists", "Wander Lists")} sub={$t("app.screens.extras.B13.curated_routes_through_a_city_by_people_", "Curated routes through a city, by people who know it")} />
    <Btn title={$t("app.screens.extras.B13.make_a_list", "Make a list")} icon="plus" onPress={() => navigation.navigate('WanderListEdit')} />
    <CollapsibleSection screen="WanderLists" id="lists" index={0} title={$t("app.screens.extras.B13.lists", "Lists")}>
      <Chips>{(['all', 'following', 'mine'] as const).map(x => <Chip key={x} label={x === 'all' ? 'All' : x === 'following' ? 'Following' : 'Mine'} active={view === x} onPress={() => setView(x)} />)}</Chips>
      {d?.cities.length ? <Chips>{d.cities.map(c => <Pill key={c} label={c} active={city === c} a11y={`Filter by ${c}`} onPress={() => setCity(city === c ? null : c)} />)}</Chips> : null}
      {!d ? <Wait err={err} retry={reload} /> : <Card>
        {d.guides.map(g => <Row key={g.id} icon="compass" title={g.title} sub={`${g.city} · ${g.stopCount} stops · ${g.followers} following · by ${g.mine ? 'you' : g.user?.name ?? 'someone'}`}
          right={g.following ? <Tag label={$t("app.screens.extras.B13.following", "FOLLOWING")} /> : undefined} onPress={() => navigation.navigate('WanderList', { id: g.id })} />)}
        {!d.guides.length ? <Empty text={view === 'following' ? "You aren't following any lists yet." : view === 'mine' ? "You haven't made a list yet." : 'No lists yet — make the first one.'} /> : null}
      </Card>}
    </CollapsibleSection>
  </Screen>;
}
/** features.wanderVisited (OFF): tick the stops you've been to. Kept on this phone only, per account and list; nothing is sent. */
function useVisited(id: string | undefined): [string[], (k: string) => void] {
  const on = useConfig(c => (c.cfg.features as any).wanderVisited === true); const who = useSession(x => x.activeId); const key = `vl.wander.visited.${who}.${id}`;
  const [v, setV] = useState<string[]>([]);
  useEffect(() => { setV([]); if (on && id) AsyncStorage.getItem(key).then(x => setV(x ? JSON.parse(x) : [])).catch(() => {}); }, [key, on]);   // eslint-disable-line react-hooks/exhaustive-deps
  const flip = (k: string) => setV(cur => { const n = cur.includes(k) ? cur.filter(x => x !== k) : [...cur, k]; AsyncStorage.setItem(key, JSON.stringify(n)).catch(() => {}); return n; });
  return [on ? v : [], on ? flip : (() => {}) as any];
}
export function WanderList({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined; const [visited, flipVisited] = useVisited(id); const visitOn = useConfig(c => (c.cfg.features as any).wanderVisited === true);
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<Guide>(id ? `/addons/b13/guides/${id}` : null); const { busy, run } = useAct(show, reload);
  if (!id) return <Screen><Header title={$t("app.screens.extras.B13.wander_list", "Wander List")} /><Card><Empty text="Open a list from Wander Lists." /></Card></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d?.title ?? 'Wander List'} sub={d ? `${d.city} · by ${d.mine ? 'you' : d.user?.name ?? 'someone'} · updated ${ago(d.updatedAt)}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      {d.blurb ? <Card style={{ backgroundColor: C.violetSoft }}><Text style={T.body}>{d.blurb}</Text></Card> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md }}>
        {d.mine ? <>
          <Btn small title={$t("app.screens.extras.B13.edit", "Edit")} icon="wand" style={{ flex: 1 }} onPress={() => navigation.navigate('WanderListEdit', { id })} />
          <Btn small kind="danger" title={$t("app.screens.extras.B13.delete", "Delete")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b13/guides/${id}`).then(() => navigation.goBack()), 'List deleted')} />
        </> : <Btn small kind={d.following ? 'ghost' : 'prism'} title={d.following ? `Following · ${d.followers}` : `Follow · ${d.followers}`} style={{ flex: 1 }} disabled={busy}
          onPress={() => run(() => call('POST', `/addons/b13/guides/${id}/follow`), d.following ? 'Unfollowed' : "Following — we'll tell you when it changes")} />}<ReportFlag id={`guide:${d.id}`} mine={d.mine} />
      </View>
      <CollapsibleSection screen="WanderList" id="stops" index={0} title={`${d.stops?.length ?? 0} stops`}><Card>
        {(d.stops ?? []).map((s, i) => { const k = `${i}-${s.name}`; const been = visited.includes(k); return <Mo key={k} motionKey="glow.r72_glow_extras_wander_list_check_map" trigger={been}><Row icon={been ? 'check' : s.gem ? 'star' : 'pin'} title={`${i + 1}. ${s.name}`}
          sub={[s.area, s.note, s.gem ? `Hidden Gem · ▲ ${s.gem.upvotes}` : ''].filter(Boolean).join(' · ')}
          right={visitOn ? <Chip label={been ? 'Been there' : 'Mark visited'} active={been} onPress={() => flipVisited(k)} /> : undefined} /></Mo>; })}
      </Card></CollapsibleSection>
    </>}
  </Screen>{toast}</View>;
}
type Draft = { gemId: string | null; name: string; area: string; note: string };
export function WanderListEdit({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast();
  const [f, setF] = useState({ title: '', city: '', blurb: '' }); const [stops, setStops] = useState<Draft[]>([]);
  const [loaded, setLoaded] = useState(!id); const [loadErr, setLoadErr] = useState<string | null>(null);
  const [s, setS] = useState({ name: '', area: '', note: '' }); const [gq, setGq] = useState(''); const [busy, setBusy] = useState(false);
  const [gems, setGems] = useState<{ enabled: boolean; gems: { id: string; name: string; area: string }[] } | null>(null);
  const loadGuide = useCallback(() => {
    if (!id) return; setLoadErr(null);
    call<Guide>('GET', `/addons/b13/guides/${id}`).then(g => { setF({ title: g.title, city: g.city, blurb: g.blurb }); setStops((g.stops ?? []).map(x => ({ gemId: x.gemId, name: x.name, area: x.area, note: x.note }))); setLoaded(true); })
      .catch(e => setLoadErr(e.message));
  }, [id]);
  useEffect(loadGuide, [loadGuide]);
  const findGems = () => call<typeof gems>('GET', `/addons/b13/guides/gem-picks?q=${encodeURIComponent(gq.trim())}`).then(setGems).catch(e => show(e.message, 'err'));
  const move = (i: number, by: number) => { const n = [...stops]; const j = i + by; if (j < 0 || j >= n.length) return; [n[i], n[j]] = [n[j], n[i]]; setStops(n); };
  const save = async () => {
    setBusy(true);
    try {
      const body = { title: f.title.trim(), city: f.city.trim(), blurb: f.blurb.trim(), stops: stops.map(x => x.gemId ? { gemId: x.gemId, note: x.note } : { name: x.name, area: x.area, note: x.note }) };
      const g = await call<Guide>(id ? 'PUT' : 'POST', id ? `/addons/b13/guides/${id}` : '/addons/b13/guides', body);
      show(id ? 'List updated' : 'List published'); navigation.replace('WanderList', { id: g.id });
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  if (!loaded) return <Screen><Header title={$t("app.screens.extras.B13.edit_list", "Edit list")} />{<Wait err={loadErr} retry={loadGuide} />}</Screen>;
  return <FooterHost><Screen>
    <Header title={id ? 'Edit list' : 'New Wander List'} sub={$t("app.screens.extras.B13.order_matters_it_s_the_route_people_will", "Order matters — it's the route people will follow")} />
    <Card>
      <Field label={$t("app.screens.extras.B13.title", "Title")} value={f.title} onChangeText={v => setF({ ...f, title: v })} maxLength={80} placeholder={$t("app.screens.extras.B13.slow_sunday_in_the_old_city", "Slow Sunday in the old city")} />
      <Field label={$t("app.screens.extras.B13.city", "City")} value={f.city} onChangeText={v => setF({ ...f, city: v })} maxLength={60} placeholder={$t("app.screens.extras.B13.bengaluru", "Bengaluru")} />
      <Field label={$t("app.screens.extras.B13.about_this_list_optional", "About this list (optional)")} value={f.blurb} onChangeText={v => setF({ ...f, blurb: v })} maxLength={300} multiline placeholder={$t("app.screens.extras.B13.best_done_on_foot_before_11am", "Best done on foot before 11am")} />
    </Card>
    <CollapsibleSection screen="WanderListEdit" id="stops" index={0} title={`Stops (${stops.length})`}><Card>
      {stops.map((x, i) => <View key={`${i}-${x.name}`} style={{ paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: C.line }}>
        <Text style={T.body}>{i + 1}. {x.name}{x.gemId ? <> <SkyGlyph name="star" off="★" tone="accent" /></> : ''}</Text>
        {x.area || x.note ? <Text style={T.small}>{[x.area, x.note].filter(Boolean).join(' · ')}</Text> : null}
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}>
          <Pill label="↑ Up" a11y={`Move ${x.name} up`} onPress={() => move(i, -1)} />
          <Pill label="↓ Down" a11y={`Move ${x.name} down`} onPress={() => move(i, 1)} />
          <Pill label={$t("app.screens.extras.B13.remove", "Remove")} a11y={`Remove ${x.name}`} onPress={() => setStops(stops.filter((_, k) => k !== i))} />
        </View>
      </View>)}
      {!stops.length ? <Empty text="Add at least one stop below." /> : null}
    </Card></CollapsibleSection>
    <CollapsibleSection screen="WanderListEdit" id="add-a-place" index={1} title={$t("app.screens.extras.B13.add_a_place", "Add a place")}><Card>
      <Field label={$t("app.screens.extras.B13.place_name", "Place name")} value={s.name} onChangeText={v => setS({ ...s, name: v })} maxLength={80} placeholder={$t("app.screens.extras.B13.ctr", "CTR")} />
      <Field label={$t("app.screens.extras.B13.area_optional", "Area (optional)")} value={s.area} onChangeText={v => setS({ ...s, area: v })} maxLength={60} placeholder={$t("app.screens.extras.B13.malleshwaram", "Malleshwaram")} />
      <Field label={$t("app.screens.extras.B13.tip_optional", "Tip (optional)")} value={s.note} onChangeText={v => setS({ ...s, note: v })} maxLength={200} placeholder={$t("app.screens.extras.B13.order_the_benne_dosa", "Order the benne dosa")} />
      <Btn small kind="ghost" title={$t("app.screens.extras.B13.add_stop", "Add stop")} icon="plus" disabled={s.name.trim().length < 2} onPress={() => { setStops([...stops, { gemId: null, name: s.name.trim(), area: s.area.trim(), note: s.note.trim() }]); setS({ name: '', area: '', note: '' }); }} />
    </Card></CollapsibleSection>
    <CollapsibleSection screen="WanderListEdit" id="or-pick-a-hidden-gem" index={2} title={$t("app.screens.extras.B13.or_pick_a_hidden_gem", "Or pick a Hidden Gem")}><Card>
      <Field value={gq} onChangeText={setGq} onSubmitEditing={findGems} returnKeyType="search" maxLength={60} placeholder={$t("app.screens.extras.B13.search_hidden_gems_by_name_or_area", "Search Hidden Gems by name or area")} />
      <Btn small kind="ghost" title={$t("app.screens.extras.B13.search_gems", "Search gems")} icon="search" onPress={findGems} />
      {gems && !gems.enabled ? <Empty text="Hidden Gems is turned off — add places as free text." /> : null}
      {(gems?.gems ?? []).map(g => <Row key={g.id} icon="star" title={g.name} sub={g.area}
        right={stops.some(x => x.gemId === g.id) ? <Tag label={$t("app.screens.extras.B13.added", "ADDED")} /> : <Pill label={$t("app.screens.extras.B13.add", "Add")} a11y={`Add ${g.name}`} onPress={() => setStops([...stops, { gemId: g.id, name: g.name, area: g.area, note: '' }])} />} />)}
      {gems?.enabled && !gems.gems.length ? <Empty text="No gems match." /> : null}
    </Card></CollapsibleSection>
  </Screen><FixedFooter><Btn style={{ flex: 1 }} title={busy ? 'Saving…' : id ? 'Save changes' : 'Publish list'} disabled={busy || f.title.trim().length < 3 || f.city.trim().length < 2 || !stops.length} onPress={save} /></FixedFooter>{toast}</FooterHost>;
}

// ---------------- Tongue Swap (Language Buddy Board) ----------------
type LProfile = { user: U; speaks: string[]; learning: string[]; note: string; open: boolean; at: number; mine: boolean };
type LReq = { id: string; message: string; status: string; at: number; incoming: boolean; user: U };
type LHome = { languages: Record<string, string>; profile: LProfile | null; incoming: LReq[]; outgoing: LReq[]; buddies: LReq[] };
type LMatch = LProfile & { teachesYou: string[]; learnsFromYou: string[]; request: string | null };
/** features.wordCards (OFF): word cards the team wrote and a named person checked (decision 6); tap one to turn it to its other language. */
function WordCards() {
  const on = useConfig(c => (c.cfg.features as any).wordCards === true); const [items, setItems] = useState<{ word: string; lang: string; other: string; otherLang: string; note: string }[]>([]); const [flipped, setFlipped] = useState<Record<number, boolean>>({});
  useEffect(() => { setItems([]); if (on) call<any>('GET', '/word-cards').then(r => setItems(r.items ?? [])).catch(() => setItems([])); }, [on]);
  if (!on || !items.length) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{items.slice(0, 12).map((c, i) => { const f = !!flipped[i]; return (
    <Pressable key={i} accessibilityRole="button" accessibilityLabel={`${f ? c.other : c.word}, tap to turn`} onPress={() => setFlipped(x => ({ ...x, [i]: !f }))}>
      <Mo motionKey="glow.r72_glow_extras_word_flip_language" trigger={f}><Card style={{ minWidth: 96, alignItems: 'center' }}><Text style={T.h3}>{f ? c.other : c.word}</Text><Text style={T.tiny}>{(f ? c.otherLang : c.lang).toUpperCase()}</Text></Card></Mo>
    </Pressable>); })}</View>;
}
export function TongueSwap({ navigation }: any) {
  const { toast, show } = useToast();
  const [d, err, reload] = useLoad<LHome>('/addons/b13/lang');
  const [m, mErr, reloadM] = useLoad<LMatch[]>(d?.profile ? '/addons/b13/lang/matches' : null);
  const { busy, run } = useAct(show, () => { reload(); if (d?.profile) reloadM(); });
  const [edit, setEdit] = useState(false); const [speaks, setSpeaks] = useState<string[]>([]); const [learning, setLearning] = useState<string[]>([]);
  const [note, setNote] = useState(''); const [open, setOpen] = useState(true); const [msg, setMsg] = useState('');
  const startEdit = () => { setSpeaks(d?.profile?.speaks ?? []); setLearning(d?.profile?.learning ?? []); setNote(d?.profile?.note ?? ''); setOpen(d?.profile?.open ?? true); setEdit(true); };
  const toggle = (list: string[], set: (v: string[]) => void, c: string, max: number) => set(list.includes(c) ? list.filter(x => x !== c) : list.length >= max ? list : [...list, c]);
  const L = (codes: string[]) => codes.map(c => d?.languages[c] ?? c).join(', ');
  if (!d) return <Screen><Header title={$t("app.screens.extras.B13.tongue_swap", "Tongue Swap")} /><Wait err={err} retry={reload} /></Screen>;
  const editing = edit || !d.profile;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B13.tongue_swap", "Tongue Swap")} sub={$t("app.screens.extras.B13.teach_what_you_speak_learn_what_they_spe", "Teach what you speak, learn what they speak")} />
    <WordCards />
    {editing ? <Card>
      <Text style={T.tiny}>{$t("app.screens.extras.B13.i_speak_up_to_8", "I SPEAK (UP TO 8)")}</Text>
      <Chips>{Object.entries(d.languages).map(([c, n]) => <Chip key={c} label={n} active={speaks.includes(c)} onPress={() => { toggle(speaks, setSpeaks, c, 8); setLearning(learning.filter(x => x !== c)); }} />)}</Chips>
      <Text style={T.tiny}>{$t("app.screens.extras.B13.i_m_learning_up_to_5", "I'M LEARNING (UP TO 5)")}</Text>
      <Chips>{Object.entries(d.languages).filter(([c]) => !speaks.includes(c)).map(([c, n]) => <Chip key={c} label={n} active={learning.includes(c)} onPress={() => toggle(learning, setLearning, c, 5)} />)}</Chips>
      <Field label={$t("app.screens.extras.B13.about_you_optional", "About you (optional)")} value={note} onChangeText={setNote} maxLength={200} placeholder={$t("app.screens.extras.B13.free_most_evenings_prefer_voice_notes", "Free most evenings · prefer voice notes")} />
      <Chips><Chip label={$t("app.screens.extras.B13.open_to_new_buddies", "Open to new buddies")} active={open} onPress={() => setOpen(true)} /><Chip label={$t("app.screens.extras.B13.hidden_from_the_board", "Hidden from the board")} active={!open} onPress={() => setOpen(false)} /></Chips>
      <Btn title={busy ? 'Saving…' : 'Save my languages'} icon="globe" disabled={busy || !speaks.length || !learning.length}
        onPress={() => run(() => call('PUT', '/addons/b13/lang/profile', { speaks, learning, note: note.trim(), open }).then(() => setEdit(false)), 'Saved')} />
      {d.profile ? <Btn small kind="ghost" title={$t("app.screens.extras.B13.cancel", "Cancel")} style={{ marginTop: 8 }} onPress={() => setEdit(false)} /> : null}
    </Card> : <Card>
      <Row icon="globe" title={`Speaks ${L(d.profile!.speaks)}`} sub={`Learning ${L(d.profile!.learning)}${d.profile!.open ? '' : ' · hidden from the board'}`} />
      {d.profile!.note ? <Text style={T.small}>{d.profile!.note}</Text> : null}
      <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
        <Btn small kind="ghost" title={$t("app.screens.extras.B13.edit", "Edit")} style={{ flex: 1 }} onPress={startEdit} />
        <Btn small kind="danger" title={$t("app.screens.extras.B13.leave_board", "Leave board")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('DELETE', '/addons/b13/lang/profile'), 'You left the board')} />
      </View>
    </Card>}
    {d.incoming.length ? <CollapsibleSection screen="TongueSwap" id="requests-for-you" index={0} title={$t("app.screens.extras.B13.requests_for_you", "Requests for you")}><Card>
      {d.incoming.map(r => <View key={r.id} style={{ paddingVertical: 8 }}>
        <Row icon="users" title={r.user?.name ?? 'Someone'} sub={`${r.message || 'Wants to swap languages'} · ${ago(r.at)}`} />
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Btn small title={$t("app.screens.extras.B13.accept", "Accept")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('POST', `/addons/b13/lang/requests/${r.id}/respond`, { accept: true }), 'New buddy!')} />
          <Btn small kind="ghost" title={$t("app.screens.extras.B13.decline", "Decline")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('POST', `/addons/b13/lang/requests/${r.id}/respond`, { accept: false }), 'Declined')} /><ReportFlag id={`langreq:${r.id}`} />
        </View>
      </View>)}
    </Card></CollapsibleSection> : null}
    {d.buddies.length ? <CollapsibleSection screen="TongueSwap" id="your-buddies" index={1} title={$t("app.screens.extras.B13.your_buddies", "Your buddies")}><Card>
      {d.buddies.map(r => <Row key={r.id} icon="chat" title={r.user?.name ?? 'Buddy'} sub={`${r.user?.handle ?? ''} · say hi in chat`}
        onPress={() => r.user && navigation.navigate('CreatorProfile', { id: r.user.id })}
        right={<Pill label={$t("app.screens.extras.B13.end", "End")} a11y={`End buddy pair with ${r.user?.name ?? 'buddy'}`} onPress={() => !busy && run(() => call('DELETE', `/addons/b13/lang/requests/${r.id}`), 'Buddy pair ended')} />} />)}
    </Card></CollapsibleSection> : null}
    {d.profile ? <CollapsibleSection screen="TongueSwap" id="matches-for-you" index={2} title={$t("app.screens.extras.B13.matches_for_you", "Matches for you")}>
      <Field value={msg} onChangeText={setMsg} maxLength={200} placeholder={$t("app.screens.extras.B13.optional_hello_to_send_with_requests", "Optional hello to send with requests")} />
      {!m ? <Wait err={mErr} retry={reloadM} /> : <Card>
        {m.map((x, i) => <Row key={x.user?.id ?? i} icon="globe" title={x.user?.name ?? 'Someone'} sub={`Teaches you ${L(x.teachesYou)} · learns ${L(x.learnsFromYou)}${x.note ? ' · ' + x.note : ''}`}
          right={x.request ? <Tag label={x.request === 'incoming' ? 'ASKED YOU' : x.request.toUpperCase()} color={C.inkSoft} bg={C.track} />
            : <Btn small title={$t("app.screens.extras.B13.ask", "Ask")} disabled={busy} onPress={() => x.user && run(() => call('POST', '/addons/b13/lang/requests', { to: x.user!.id, message: msg.trim() }), 'Request sent')} />} />)}
        {!m.length ? <Empty text="No complementary partners yet — check back as more people join." /> : null}
      </Card>}
    </CollapsibleSection> : null}
    {d.outgoing.length ? <CollapsibleSection screen="TongueSwap" id="waiting-for-a-reply" index={3} title={$t("app.screens.extras.B13.waiting_for_a_reply", "Waiting for a reply")}><Card>
      {d.outgoing.map(r => <Row key={r.id} icon="clock" title={r.user?.name ?? 'Someone'} sub={`Sent ${ago(r.at)}`}
        right={<Pill label={$t("app.screens.extras.B13.cancel", "Cancel")} a11y="Cancel request" onPress={() => !busy && run(() => call('DELETE', `/addons/b13/lang/requests/${r.id}`), 'Request cancelled')} />} />)}
    </Card></CollapsibleSection> : null}
  </Screen>{toast}</View>;
}

// ---------------- Lend-a-Hand (Volunteer Board) ----------------
type Signup = { id: string; user: U; note: string; status: 'pending' | 'confirmed' | 'declined'; at: number };
type VNeed = { id: string; cause: string; causeLabel: string; title: string; place: string; details: string; startsAt: number; slots: number; confirmed: number; pending: number;
  full: boolean; status: 'open' | 'closed'; past: boolean; at: number; organiser: U; mine: boolean; mySignup: Signup | null; signups?: Signup[] };
export function LendAHand({ navigation }: any) {
  const { toast, show } = useToast();
  const [view, setView] = useState<'upcoming' | 'joined' | 'mine'>('upcoming'); const [cause, setCause] = useState<string | null>(null);
  const [d, err, reload] = useLoad<{ causes: Record<string, string>; needs: VNeed[] }>(`/addons/b13/needs?view=${view}${cause ? `&cause=${cause}` : ''}`);
  const { busy, run } = useAct(show, reload);
  const [f, setF] = useState({ cause: 'community', title: '', place: '', details: '', when: '', slots: '5' }); const [form, setForm] = useState(false);
  const post = () => { const t = parseWhen(f.when, 9); if (isNaN(t)) return show('Use the format 24-12-2026 09:30', 'err');
    const slots = parseInt(f.slots, 10); if (!(slots >= 1)) return show('Slots must be a number', 'err');
    run(() => call<VNeed>('POST', '/addons/b13/needs', { cause: f.cause, title: f.title.trim(), place: f.place.trim(), details: f.details.trim(), startsAt: t, slots })
      .then(n => { setForm(false); setF({ ...f, title: '', place: '', details: '', when: '' }); navigation.navigate('LendAHandNeed', { id: n.id }); }), 'Need posted'); };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.extras.B13.lend_a_hand", "Lend-a-Hand")} sub={$t("app.screens.extras.B13.volunteer_near_you_or_ask_for_helping_ha", "Volunteer near you — or ask for helping hands")} />
    <SessionsLink module="volunteerNow" navigation={navigation} />
    {!form ? <Btn title={$t("app.screens.extras.B13.post_a_need", "Post a need")} icon="plus" onPress={() => setForm(true)} /> : <Card>
      <Text style={T.tiny}>{$t("app.screens.extras.B13.cause", "CAUSE")}</Text>
      <Chips>{Object.entries(d?.causes ?? {}).map(([k, n]) => <Chip key={k} label={n} active={f.cause === k} onPress={() => setF({ ...f, cause: k })} />)}</Chips>
      <Field label={$t("app.screens.extras.B13.what_help_do_you_need", "What help do you need?")} value={f.title} onChangeText={v => setF({ ...f, title: v })} maxLength={80} placeholder={$t("app.screens.extras.B13.lake_clean_up_drive", "Lake clean-up drive")} />
      <Field label={$t("app.screens.extras.B13.where", "Where")} value={f.place} onChangeText={v => setF({ ...f, place: v })} maxLength={120} placeholder={$t("app.screens.extras.B13.ulsoor_lake_north_gate", "Ulsoor Lake, north gate")} />
      <Field label={$t("app.screens.extras.B13.when_dd_mm_yyyy_hh_mm", "When (DD-MM-YYYY HH:MM)")} value={f.when} onChangeText={v => setF({ ...f, when: v })} autoCapitalize="none" placeholder="24-12-2026 09:30" />
      <Field label={$t("app.screens.extras.B13.volunteer_slots", "Volunteer slots")} value={f.slots} onChangeText={v => setF({ ...f, slots: v.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={3} />
      <Field label={$t("app.screens.extras.B13.details_optional", "Details (optional)")} value={f.details} onChangeText={v => setF({ ...f, details: v })} maxLength={500} multiline placeholder={$t("app.screens.extras.B13.gloves_and_bags_provided", "Gloves and bags provided")} />
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Btn small kind="ghost" title={$t("app.screens.extras.B13.cancel", "Cancel")} style={{ flex: 1 }} onPress={() => setForm(false)} />
        <Btn small title={busy ? 'Posting…' : 'Post'} style={{ flex: 1 }} disabled={busy || f.title.trim().length < 5 || f.place.trim().length < 2 || !f.when.trim()} onPress={post} />
      </View>
    </Card>}
    <CollapsibleSection screen="LendAHand" id="needs" index={0} title={$t("app.screens.extras.B13.needs", "Needs")}>
      <Chips>{(['upcoming', 'joined', 'mine'] as const).map(x => <Chip key={x} label={x === 'upcoming' ? 'Upcoming' : x === 'joined' ? 'Signed up' : 'Organising'} active={view === x} onPress={() => setView(x)} />)}</Chips>
      {d ? <Chips>{Object.entries(d.causes).map(([k, n]) => <Pill key={k} label={n} active={cause === k} a11y={`Filter by ${n}`} onPress={() => setCause(cause === k ? null : k)} />)}</Chips> : null}
      {!d ? <Wait err={err} retry={reload} /> : <Card>
        {d.needs.map(n => <Row key={n.id} icon="heart" title={n.title} sub={`${n.causeLabel} · ${n.place} · ${when(n.startsAt)} · ${n.confirmed}/${n.slots} confirmed`}
          right={n.mySignup ? <Tag label={n.mySignup.status.toUpperCase()} /> : n.full ? <Tag label={$t("app.screens.extras.B13.full", "FULL")} color={C.inkSoft} bg={C.track} /> : n.status === 'closed' ? <Tag label={$t("app.screens.extras.B13.closed", "CLOSED")} color={C.inkSoft} bg={C.track} /> : undefined}
          onPress={() => navigation.navigate('LendAHandNeed', { id: n.id })} />)}
        {!d.needs.length ? <Empty text={view === 'upcoming' ? 'No upcoming needs — post one if you need hands.' : view === 'joined' ? "You haven't signed up for anything yet." : "You aren't organising anything."} /> : null}
      </Card>}
    </CollapsibleSection>
  </Screen>{toast}</View>;
}
export function LendAHandNeed({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined;
  const { toast, show } = useToast(); const [d, err, reload] = useLoad<VNeed>(id ? `/addons/b13/needs/${id}` : null); const { busy, run } = useAct(show, reload);
  const [note, setNote] = useState('');
  if (!id) return <Screen><Header title={$t("app.screens.extras.B13.volunteer_need", "Volunteer need")} /><Card><Empty text="Open a need from Lend-a-Hand." /></Card></Screen>;
  const closed = d ? d.status === 'closed' || d.past : false;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={d?.title ?? 'Volunteer need'} sub={d ? `${d.causeLabel} · by ${d.mine ? 'you' : d.organiser?.name ?? 'someone'}` : ''} />
    {!d ? <Wait err={err} retry={reload} /> : <>
      <Card style={{ backgroundColor: C.violetSoft }}>
        <Row icon="pin" title={d.place} sub={when(d.startsAt)} />
        <OnMap place={d.place} />
        <Row icon="users" title={`${d.confirmed} of ${d.slots} slots confirmed`} sub={`${d.pending} waiting for the organiser${d.past ? ' · this date has passed' : d.status === 'closed' ? ' · sign-ups closed' : ''}`} />
        {d.details ? <Text style={[T.body, { marginTop: 6 }]}>{d.details}</Text> : null}<ReportFlag id={`need:${d.id}`} mine={d.mine} />
      </Card>
      {!d.mine ? <Card style={{ marginTop: S.md }}>
        {d.mySignup ? <>
          <Row icon={d.mySignup.status === 'confirmed' ? 'check' : 'clock'} title={d.mySignup.status === 'confirmed' ? "You're confirmed" : d.mySignup.status === 'declined' ? 'The organiser couldn’t fit you in' : 'Waiting for the organiser'} sub={d.mySignup.note || undefined} />
          {d.mySignup.status !== 'declined' ? <Btn small kind="ghost" title={$t("app.screens.extras.B13.withdraw", "Withdraw")} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b13/needs/${id}/signup`), 'Withdrawn')} /> : null}
        </> : closed || d.full ? <Empty text={d.full ? 'All slots are filled.' : 'Sign-ups are closed.'} /> : <>
          <Field label={$t("app.screens.extras.B13.note_for_the_organiser_optional", "Note for the organiser (optional)")} value={note} onChangeText={setNote} maxLength={140} placeholder={$t("app.screens.extras.B13.i_can_bring_a_first_aid_kit", "I can bring a first-aid kit")} />
          <Btn title={busy ? 'Signing up…' : 'Sign me up'} icon="heart" disabled={busy} onPress={() => run(() => call('POST', `/addons/b13/needs/${id}/signup`, { note: note.trim() }).then(() => setNote('')), 'Signed up — the organiser will confirm')} />
        </>}
      </Card> : <>
        <CollapsibleSection screen="LendAHandNeed" id="volunteers" index={0} title={`Volunteers (${d.signups?.length ?? 0})`}><Card>
          {(d.signups ?? []).map(s => <View key={s.id} style={{ paddingVertical: 6 }}>
            <Row icon="user" title={s.user?.name ?? 'Volunteer'} sub={`${s.status}${s.note ? ' · ' + s.note : ''} · ${ago(s.at)}`} right={s.note ? <ReportFlag id={`signup:${s.id}`} /> : undefined} />
            {s.status !== 'declined' || !d.full ? <View style={{ flexDirection: 'row', gap: 8 }}>
              {s.status !== 'confirmed' ? <Btn small title={$t("app.screens.extras.B13.confirm", "Confirm")} style={{ flex: 1 }} disabled={busy || d.full} onPress={() => run(() => call('POST', `/addons/b13/signups/${s.id}/decide`, { confirm: true }), 'Confirmed')} /> : null}
              {s.status !== 'declined' ? <Btn small kind="ghost" title={$t("app.screens.extras.B13.decline", "Decline")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('POST', `/addons/b13/signups/${s.id}/decide`, { confirm: false }), 'Declined')} /> : null}
            </View> : null}
          </View>)}
          {!(d.signups ?? []).length ? <Empty text="No sign-ups yet." /> : null}
        </Card></CollapsibleSection>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: S.lg }}>
          {!d.past ? <Btn small kind="ghost" title={d.status === 'open' ? 'Close sign-ups' : 'Reopen sign-ups'} style={{ flex: 1 }} disabled={busy}
            onPress={() => run(() => call('POST', `/addons/b13/needs/${id}/status`, { status: d.status === 'open' ? 'closed' : 'open' }), 'Updated')} /> : null}
          <Btn small kind="danger" title={$t("app.screens.extras.B13.cancel_need", "Cancel need")} style={{ flex: 1 }} disabled={busy} onPress={() => run(() => call('DELETE', `/addons/b13/needs/${id}`).then(() => navigation.goBack()), 'Need cancelled')} />
        </View>
      </>}
    </>}
  </Screen>{toast}</View>;
}

export const SCREENS: Record<string, React.ComponentType<any>> = {
  CuriousCorner, CuriousQuestion, WanderLists, WanderList, WanderListEdit, TongueSwap, LendAHand, LendAHandNeed,
};
export const ENTRIES: AddonEntry[] = [
  { route: 'CuriousCorner', title: 'Curious Corner', sub: 'Ask the community · best answers earn points', icon: 'bulb', module: 'glow', flag: 'glow.curiousCorner' },
  { route: 'WanderLists', title: 'Wander Lists', sub: 'Curated routes through a city — follow one', icon: 'compass', module: 'glow', flag: 'glow.wanderLists' },
  { route: 'TongueSwap', title: 'Tongue Swap', sub: 'Find a language exchange buddy', icon: 'globe', module: 'glow', flag: 'glow.tongueSwap' },
  { route: 'LendAHand', title: 'Lend-a-Hand', sub: 'Volunteer near you or ask for help', icon: 'heart', module: 'glow', flag: 'glow.lendAHand' },
];

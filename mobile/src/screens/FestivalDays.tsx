// Festivals: the coming days of this person's state, a card and ready words to send, and what they want of it (features.festivalLooks, OFF; server backend/app/festival_looks.py).
// A state, a community, a district or a language counts only when the person picks it here; nothing is worked out about anyone.
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Pressable, Share, Text, View } from 'react-native';
import { AppIconPicker } from '../components/AppIconPicker';
import { FestArt, FestPic } from '../components/FestivalDay';
import { FestivalMake } from '../components/FestivalMake';
import { EmptyNote, ListLoading } from '../components/ListStates';
import { useNavigation } from '@react-navigation/native';
import { Btn, Card, Chip, Choices, Field, Header, LoadError, Row, Screen, Section, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call } from '../lib/api';
import { LANG_NAMES, loadConfig, t as $t, useConfig, useSwitch } from '../lib/config';
import { IN_STATES, stateName } from '../lib/india';
import { linkInk } from '../lib/linkInk';
import { date } from '../lib/locale';
import { wearNow } from '../theme/festivalWear';
import type { Festival, Why } from '../theme/festivalLook';
import { C, S, T } from '../theme/tokens';
const K = 'app.screens.FestivalDays.';
type Item = { id: string; name: string; date: string; kind: string; states: string[]; colors: string[]; pat: number[]; hidden?: boolean; greet: string; own?: string; type?: string; calm?: boolean; pic?: string; why?: Why; /** a day of their own district, by its own name */ local?: boolean };
/** The coming days banks and state offices are closed, from the state's own list; null: nobody has compared a list of this state yet. */
export type Closed = { state: string; rows: { date: string; name: string; bank: boolean; office: boolean; moon?: boolean; part?: string }[]; source: string; url: string; /** the list names the days of the banks too */ banks: boolean };
/** id, name, its states (none: all India), whether it has a picture, a quiet day */
type Known = [string, string, string[], boolean, boolean];
type Mine = { noFestivals?: boolean; mode?: string; one?: string; home?: string; hide?: string[]; communities?: string[]; district?: string; districtState?: string; lang?: string; raji?: boolean };
type Page = { state: string; closed?: Closed | null; now: Festival | null; mine: Mine; communities: string[]; pics: string; names: Known[]; items: Item[] };
type Words = { who: string; lang: string; text: string }[];
const day = (d: string) => date(new Date(d + 'T00:00:00+05:30'), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
const MODES = () => [{ key: 'region', label: $t(K + 'region', 'My state and all India') }, { key: 'india', label: $t(K + 'india', 'All India only') }, { key: 'one', label: $t(K + 'one', 'One festival I pick') }, { key: 'still', label: $t(K + 'still', 'Colours and words, no falling shapes') }, { key: 'original', label: $t(K + 'original', 'Always the original LoopVib look') }];
export const WHO: () => Record<string, string> = () => ({ person: $t(K + 'who_person', 'From you'), creator: $t(K + 'who_creator', 'For your followers'), business: $t(K + 'who_business', 'From a business'), organisation: $t(K + 'who_org', 'From an organisation') });

/** Why the app looks like this today: the kind of day, where the day was checked, and the moon. */
export function whyLine(w: Why | undefined, state?: string | null): string {
  if (!w) return ''; const kind = ({ public: $t(K + 'cls_public', 'Public holiday'), optional: $t(K + 'cls_optional', 'Optional holiday'), bank: $t(K + 'cls_bank', 'Bank holiday'), observance: $t(K + 'cls_observance', 'A day we remember'), education: $t(K + 'cls_education', 'A day for schools') } as Record<string, string>)[w.cls] ?? $t(K + 'cls_cultural', 'Cultural festival');
  return [kind, w.states.length ? $t(K + 'why_state', 'kept in {states}').replace('{states}', state && w.states.includes(state) ? stateName(state) ?? state : w.states.slice(0, 3).map(s => stateName(s) ?? s).join(', ')) : $t(K + 'india_day', 'All India'), w.source ? $t(K + 'why_source', 'date from: {source}').replace('{source}', w.source) : $t(K + 'why_fixed', 'the same day every year'), w.moon ? $t(K + 'why_moon', 'the moon can move it by a day') : ''].filter(Boolean).join(' · ');
}

/** A mail in the person's own mail app, written but not sent: they choose who gets it, and LoopVib sends nothing. */
export const mailOf = (name: string, text: string) => `mailto:?subject=${encodeURIComponent(name)}&body=${encodeURIComponent(text.replace(/\r?\n/g, '\r\n'))}`;
function Ready({ id, name, onUsed }: { id: string; name: string; onUsed: () => void }) {
  const slides = useSwitch('storyMaker'), nav = useNavigation<any>(), [w, setW] = useState<Words | null>(null), [err, setErr] = useState<string | null>(null), [noMail, setNoMail] = useState<string | null>(null), who = WHO();
  const load = useCallback(() => { setErr(null); call<{ items: Words }>('GET', `/me/festivals/words?id=${encodeURIComponent(id)}`).then(r => setW(r.items)).catch(e => setErr(e?.message ?? '')); }, [id]); useEffect(load, [load]);
  if (err !== null) return <LoadError msg={err} onRetry={load} />;
  if (!w) return <ListLoading rows={2} />;
  return <View style={{ gap: S.sm }}>{w.map(x => <View key={x.who + x.lang} style={{ gap: 4 }}><Text style={T.tiny}>{who[x.who] ?? x.who} · {LANG_NAMES[x.lang] ?? x.lang}</Text><Text style={T.body} selectable>{x.text}</Text>
    <Btn small kind="ghost" icon="send" title={$t(K + 'send', 'Send these words')} onPress={() => { Share.share({ message: x.text }).then(r => { if (r.action !== Share.dismissedAction) onUsed(); }).catch(() => {}); }} style={{ alignSelf: 'flex-start' }} /><Btn small kind="ghost" icon="send" title={$t(K + 'mail', 'As a mail')} onPress={() => { setNoMail(null); Linking.openURL(mailOf(name, x.text)).then(onUsed, () => setNoMail(x.who + x.lang)); }} style={{ alignSelf: 'flex-start' }} />{noMail === x.who + x.lang ? <Text style={T.small} accessibilityLiveRegion="polite">{$t(K + 'no_mail', 'No mail app opened on this phone. You can send the words another way.')}</Text> : null}{slides ? <Btn small kind="ghost" icon="image" title={$t(K + 'slides', 'Make slides')} onPress={() => { onUsed(); nav.navigate('StoryMaker', { text: x.text.replace(/([.!?।])\s+/g, '$1\n\n') }); }} style={{ alignSelf: 'flex-start' }} /> : null}</View>)}</View>;
}

export function FestivalDays({ navigation }: any) {
  const on = useSwitch('festivalLooks'), scene = useSwitch('festivalScene'), posters = useSwitch('posterMaker'), stickers = useSwitch('photoSticker'), writer = useSwitch('festivalMaker'), local = useSwitch('festivalDistricts'), says = useSwitch('festivalRaji'), uid = useConfig(s => s.loadedAt); const { toast, show } = useToast();
  const tpl = useSwitch('studioTemplates'), films = useSwitch('studioProjects') && tpl, plans = useSwitch('rjiVideo'), writes = useSwitch('rjiSocial');
  const [d, setD] = useState<Page | null>(null), [err, setErr] = useState<string | null>(null), [open, setOpen] = useState<string | null>(null), [busy, setBusy] = useState(false), [more, setMore] = useState(false), [all, setAll] = useState(12);
  const load = useCallback(() => { if (!on) return; setErr(null); call<Page>('GET', '/me/festivals').then(setD).catch(e => setErr(e?.message ?? '')); }, [on]); useEffect(load, [load, uid === 0]);
  const put = async (b: Record<string, unknown>) => { if (busy) return; setBusy(true); try { setD(await call<Page>('PUT', '/me/festivals', b)); await loadConfig().catch(() => {}); const c = useConfig.getState().cfg; await wearNow(c.festival ?? null); } catch (e: any) { show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err'); } finally { setBusy(false); } };
  const used = (id: string, what: string) => { call('POST', '/me/festivals/used', { id, what }).catch(() => {}); };
  const card = (id: string) => { used(id, 'card'); navigation.push('Engines', { kind: 'festivalScene', id }); };
  const poster = (x: { id: string; name: string; greet?: string; own?: string; type?: string; pic?: string; calm?: boolean }) => { used(x.id, 'poster'); navigation.navigate('PosterMaker', { lines: { title: x.calm ? x.name : x.own ?? x.greet ?? x.name, detail: !x.calm && x.own ? x.greet : '' }, scene: x.pic, type: x.type }); };
  const sticker = async (id: string) => { if (busy) return; setBusy(true); try { await call('POST', '/me/festivals/sticker', { id }); show($t(K + 'sticker_ready', 'It is with your own stickers in Hush.')); } catch (e: any) { show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err'); } finally { setBusy(false); } };
  /** What can be made of its scene; nothing is posted or sent by itself. A quiet day keeps only the poster, and only where the festival has a quiet scene of its own: its name, no greeting. No sticker (the server gives none). */
  const go = { film: useSwitch('avatarUse') && films, script: useSwitch('rji') && plans, tags: useSwitch('rji') && writes }, idea = (x: { name: string; greet?: string; own?: string }) => [x.name, x.own ?? x.greet].filter(Boolean).join(': ');
  const makes = (x: { id: string; name: string; greet?: string; own?: string; pic?: string; calm?: boolean; scene?: string }) => x.calm && x.scene !== 'page:quiet' ? null : <>{x.calm ? null : <>{go.film ? <Btn small kind="ghost" icon="film" title={$t(K + 'film', 'Film with a person')} onPress={() => navigation.navigate('StudioTemplates', { template: 'personWish', fest: x.id, words: { wish: (x.own ?? x.greet ?? x.name).slice(0, 40) } })} /> : null}{go.script ? <Btn small kind="ghost" icon="text" title={$t(K + 'script', 'Write a Flick script')} onPress={() => navigation.navigate('RjiCreate', { tab: 'video', idea: idea(x) })} /> : null}{go.tags ? <Btn small kind="ghost" icon="spark" title={$t(K + 'tags', 'Hashtags')} onPress={() => navigation.navigate('RjiCreate', { tab: 'write', kind: 'hashtags', idea: idea(x) })} /> : null}</>}{posters && x.pic ? <Btn small kind="ghost" icon="palette" title={$t(K + 'poster', 'Make a poster')} onPress={() => poster(x)} /> : null}{stickers && x.pic && !x.calm ? <Btn small kind="ghost" icon="smile" disabled={busy} title={$t(K + 'sticker', 'Make a Hush sticker')} onPress={() => void sticker(x.id)} /> : null}</>;
  if (!on) return <Screen><Header title={$t(K + 'title', 'Festivals')} /><OffNote text={$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")} of={['festivalLooks']} /></Screen>;
  const m = d?.mine ?? {}, hide = m.hide ?? [], mode = m.noFestivals ? 'original' : m.mode ?? 'region';
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => load()}><Header title={$t(K + 'title', 'Festivals')} sub={d?.state ? stateName(d.state) ?? undefined : $t(K + 'no_state', 'Choose your state in your profile to see its own festivals')} />
    {err !== null ? <LoadError msg={err} onRetry={load} /> : !d ? <ListLoading /> : <>
      {d.now ? <Card style={{ marginBottom: S.md, gap: S.sm, alignItems: 'center' }}>{d.now.pic ? <FestPic pic={d.now.pic} style={{ width: 132, height: 176, borderRadius: 16 }} /> : <FestArt f={d.now} size={84} />}<Text style={[T.h2, { textAlign: 'center' }]} accessibilityRole="header">{d.now.own ?? d.now.greet}</Text>
        {d.now.own ? <Text style={[T.small, { textAlign: 'center' }]}>{d.now.greet}</Text> : null}{d.now.also?.length ? <Text style={T.small}>{$t(K + 'also', 'Also today')}: {d.now.also.join(', ')}</Text> : null}
        {d.now.why ? <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'why', 'Why this look')}: {whyLine(d.now.why, d.state)}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'center' }}>{d.now.local ? null : <>{scene ? <Btn small icon="spark" title={$t(K + 'card', 'Make a card')} onPress={() => card(d.now!.id)} /> : null}{makes(d.now)}<Btn small kind="ghost" title={$t(K + 'words', 'Ready words')} onPress={() => setOpen(o => (o === d.now!.id ? null : d.now!.id))} /></>}
          <Btn small kind="ghost" title={$t(K + 'hide', 'Hide this one')} disabled={busy} onPress={() => void put({ hide: [...hide, d.now!.id] })} /></View>
        {open === d.now.id && !d.now.local ? <View style={{ alignSelf: 'stretch' }}><Ready id={d.now.id} name={d.now.name} onUsed={() => used(d.now!.id, 'words')} /></View> : null}{writer && !d.now.local ? <FestivalMake id={d.now.id} name={d.now.name} film={go.film} /> : null}</Card> : null}
      <Section title={$t(K + 'coming', 'Coming up')}><Card>
        {d.items.filter(x => x.id !== d.now?.id).slice(0, all).map(x => <View key={x.id + x.date}><Row title={x.name} sub={`${day(x.date)} · ${x.states.length ? $t(K + 'state_day', 'State festival') : $t(K + 'india_day', 'All India')}${x.hidden ? ' · ' + $t(K + 'hidden', 'hidden') : ''}`} right={<FestArt f={x} size={32} />} onPress={() => setOpen(o => (o === x.id ? null : x.id))} />
          {open === x.id && x.local ? <View style={{ gap: S.sm, paddingBottom: S.md, alignItems: 'flex-start' }}><Text style={T.small}>{$t(K + 'local', 'A day of your district')}: {m.district}</Text><Btn small kind="ghost" disabled={busy} title={x.hidden ? $t(K + 'show', 'Show it again') : $t(K + 'hide', 'Hide this one')} onPress={() => void put({ hide: x.hidden ? hide.filter(i => i !== x.id) : [...hide, x.id] })} /></View> : open === x.id ? <View style={{ gap: S.sm, paddingBottom: S.md }}>{x.why ? <Text style={T.small}>{whyLine(x.why, d.state)}</Text> : null}<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{scene && !x.calm && x.kind !== 'day' ? <Btn small icon="spark" title={$t(K + 'card', 'Make a card')} onPress={() => card(x.id)} /> : null}{makes(x)}
            <Btn small kind="ghost" disabled={busy} title={x.hidden ? $t(K + 'show', 'Show it again') : $t(K + 'hide', 'Hide this one')} onPress={() => void put({ hide: x.hidden ? hide.filter(i => i !== x.id) : [...hide, x.id] })} /></View>{x.calm ? <Text style={T.small}>{$t(K + 'quiet', 'A quiet day. LoopVib keeps its usual look, without effects or greetings.')}</Text> : <><Ready id={x.id} name={x.name} onUsed={() => used(x.id, 'words')} />{writer ? <FestivalMake id={x.id} name={x.name} film={go.film} /> : null}</>}</View> : null}</View>)}
        {!d.items.length ? <EmptyNote text={$t(K + 'none', 'No confirmed festival day is near. Days appear here after our team has checked them.')} /> : null}
        {d.items.length > all ? <Btn small kind="ghost" title={$t(K + 'more_days', 'More days')} onPress={() => setAll(n => n + 20)} /> : null}</Card></Section>
      {d.closed?.rows.length ? <Shut c={d.closed} /> : null}
      <Find d={d} busy={busy} makes={makes} onOne={i => void put({ mode: 'one', one: i, noFestivals: null })} />
      <Section title={$t(K + 'choice', 'What you want to see')}><Card style={{ gap: S.sm }}>
        <Choices options={MODES()} value={mode} onChange={(v: string) => { if (v === 'one' && !m.one) { setMore(true); } void put({ mode: v === 'region' ? null : v, noFestivals: null }); }} />
        <Text style={T.small}>{$t(K + 'first', 'Your own colours, strong contrast and less motion always go first.')}</Text>
        {mode === 'one' ? <><Text style={T.small}>{$t(K + 'which', 'Which festival')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{d.names.filter(([i]) => i === m.one || more).map(([i, n]) => <Chip key={i} label={n} active={i === m.one} onPress={() => { setMore(false); void put({ one: i }); }} />)}{more ? null : <Chip label={$t(K + 'change', 'Change')} onPress={() => setMore(true)} />}</View></> : null}
        <Pick title={$t(K + 'home', 'Festivals of another state too')} note={$t(K + 'home_note', 'For example the state your family comes from')} value={m.home ? stateName(m.home) ?? m.home : null} options={IN_STATES.map(s => [s.code, s.name])} on={v => void put({ home: v })} />
        <Pick title={$t(K + 'lang', 'Language of the greeting')} value={m.lang ? LANG_NAMES[m.lang] ?? m.lang : null} options={Object.entries(LANG_NAMES)} on={v => void put({ lang: v })} />
        {local ? <Districts states={[...new Set([d.state, m.home ?? ''])].filter(Boolean)} value={m.district ?? null} at={m.districtState ?? m.home ?? d.state} on={(v, s) => void put({ district: v, districtState: s })} /> : null}
        {says ? <ToggleRow label={$t(K + 'raji', 'RAJI greets me on a festival')} value={m.raji !== false} onChange={v => void put({ raji: v ? null : false })} /> : null}
        {d.communities.length ? <Pick title={$t(K + 'community', 'Only these community days')} note={$t(K + 'community_note', 'You choose; we never guess it.')} value={m.communities?.length ? m.communities.join(', ') : null} options={d.communities.map(c => [c, c])} many={m.communities ?? []} on={v => void put({ communities: v ? ((m.communities ?? []).includes(v) ? (m.communities ?? []).filter(c => c !== v) : [...(m.communities ?? []), v]) : [] })} /> : null}
      </Card></Section>
      <AppIconPicker /></>}
  </Screen>{toast}</View>;
}
/** Banks and offices: which are closed on which day, and where that is written. */
function Shut({ c }: { c: Closed }) {
  const [all, setAll] = useState(false), what = (r: Closed['rows'][number]) => (r.bank && r.office ? $t(K + 'shut_both', 'Banks and state offices are closed') : r.bank ? $t(K + 'shut_banks', 'Banks are closed') : $t(K + 'shut_offices', 'State offices are closed'));
  return <Section title={$t(K + 'shut', 'Banks and offices')}><Card style={{ gap: S.sm }}>
    {c.rows.slice(0, all ? undefined : 4).map(r => <View key={r.date + r.name + (r.part ?? '')} style={{ gap: 2 }}><Text style={T.body}>{r.name}</Text><Text style={T.small}>{[day(r.date), what(r), r.part, r.moon ? $t(K + 'why_moon', 'the moon can move it by a day') : ''].filter(Boolean).join(' · ')}</Text></View>)}
    {!all && c.rows.length > 4 ? <Btn small kind="ghost" title={$t(K + 'more_days', 'More days')} onPress={() => setAll(true)} /> : null}
    <Text style={T.small}>{$t(K + 'shut_rest', 'Sundays, and the second and fourth Saturday for banks, are not listed.')}{c.banks ? '' : ' ' + $t(K + 'shut_no_banks', 'This list names only the offices, not the banks.')}</Text>
    <Pressable onPress={() => { Linking.openURL(c.url).catch(() => {}); }} accessibilityRole="link" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={[T.small, { color: linkInk() }]}>{$t(K + 'shut_from', 'From the official list')}: {c.source}</Text></Pressable></Card></Section>;
}
/** The days of one district: chosen here by hand, from the lists of the state they live in and the one they call home. It is kept with its state: two states can have a district of one name. */
function Districts({ states, value, at, on }: { states: string[]; value: string | null; at: string; on: (v: string | null, state: string | null) => void }) {
  const [names, setNames] = useState<[string, string][]>([]), all = states.join(',');
  useEffect(() => { let live = true; setNames([]); void Promise.all(all.split(',').filter(Boolean).map(s => call<{ name: string }[]>('GET', `/geo/states/${encodeURIComponent(s)}/districts`).then(r => r.map(x => [s, x.name] as [string, string])).catch(() => []))).then(r => { if (live) setNames(r.flat()); }); return () => { live = false; }; }, [all]);
  const label = (s: string, n: string) => (states.length > 1 || !states.includes(s) ? `${n}, ${stateName(s) ?? s}` : n), list = value && !names.some(([s, n]) => s === at && n === value) ? [[at, value] as [string, string], ...names] : names;
  return list.length ? <Pick title={$t(K + 'district', 'Days of my district')} note={$t(K + 'district_note', 'Only if you choose one. Nobody sees it.')} value={value ? label(at, value) : null} options={list.map(([s, n]) => [`${s}|${n}`, label(s, n)] as const)} on={v => { const i = v?.indexOf('|') ?? -1; on(v ? v.slice(i + 1) : null, v ? v.slice(0, i) : null); }} /> : null;
}
/** Every festival LoopVib knows, by its name or its state, with its picture. */
function Find({ d, busy, makes, onOne }: { d: Page; busy: boolean; makes: (x: { id: string; name: string; pic?: string }) => React.ReactNode; onOne: (id: string) => void }) {
  const [q, setQ] = useState(''), [most, setMost] = useState(0), [pick, setPick] = useState<string | null>(null); const w = q.trim().toLowerCase();
  const hits = w.length > 1 ? d.names.filter(([, n, st]) => n.toLowerCase().includes(w) || st.some(s => (stateName(s) ?? s).toLowerCase().includes(w))) : most ? d.names : [], shown = hits.slice(0, Math.max(12, most)), x = pick ? hits.find(n => n[0] === pick) : undefined, next = x ? d.items.find(i => i.id === x[0]) : undefined;
  return <Section title={$t(K + 'find', 'Find a festival')}><Card style={{ gap: S.sm }}>
    <Field label={$t(K + 'find_by', 'Its name or its state')} value={q} onChangeText={v => { setQ(v); setPick(null); setMost(0); }} autoCorrect={false} />
    {x ? <View style={{ gap: S.sm }}><View style={{ flexDirection: 'row', gap: S.md }}>{x[3] ? <FestPic pic={`${d.pics}${x[0]}.webp`} style={{ width: 96, height: 128, borderRadius: 14 }} /> : null}<View style={{ flex: 1, minWidth: 0, gap: 4 }}><Text style={T.h3}>{x[1]}</Text><Text style={T.small}>{x[2].length ? x[2].map(s => stateName(s) ?? s).join(', ') : $t(K + 'india_day', 'All India')}</Text><Text style={T.small}>{next ? day(next.date) : $t(K + 'no_day', 'Its next day shows after our team has checked it.')}</Text></View></View>
      {x[4] ? <Text style={T.small}>{$t(K + 'quiet', 'A quiet day. LoopVib keeps its usual look, without effects or greetings.')}</Text> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{makes({ id: x[0], name: x[1], ...(next ? { greet: next.greet, own: next.own } : {}), pic: x[3] ? `${d.pics}${x[0]}.webp` : undefined })}<Btn small kind="ghost" disabled={busy || d.mine.one === x[0] && d.mine.mode === 'one'} title={$t(K + 'only_this', 'Wear only this one, on its days')} onPress={() => onOne(x[0])} /></View>}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{shown.map(n => <Pressable key={n[0]} onPress={() => setPick(n[0])} accessibilityRole="button" accessibilityState={{ selected: pick === n[0] }} accessibilityLabel={n[1]} style={{ width: 96, gap: 4 }}>{n[3] ? <FestPic pic={`${d.pics}${n[0]}.webp`} style={{ width: 96, height: 96, borderRadius: 14, borderWidth: pick === n[0] ? 2 : 0, borderColor: C.violet }} /> : null}<Text style={T.tiny}>{n[1]}</Text></Pressable>)}</View>
    {w.length > 1 && !hits.length ? <EmptyNote text={$t(K + 'not_found', 'No festival with that name or state.')} /> : null}
    {hits.length > shown.length || !hits.length && w.length < 2 ? <Btn small kind="ghost" title={most || w.length > 1 ? $t(K + 'more_fest', 'More festivals') : $t(K + 'see_all', 'See all festivals')} onPress={() => setMost(m => Math.max(12, m) + (m ? 24 : 0))} /> : null}</Card></Section>;
}
/** A closed line with the choice; opened, the list. The first chip takes it away again. */
function Pick({ title, note, value, options, on, many }: { title: string; note?: string; value: string | null; options: (readonly [string, string])[]; on: (v: string | null) => void; many?: string[] }) {
  const [open, setOpen] = useState(false);
  return <View style={{ gap: 6 }}><Row title={title} sub={value ?? note ?? $t(K + 'not_set', 'Not chosen')} onPress={() => setOpen(o => !o)} />
    {open ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Chip label={$t(K + 'nothing', 'None')} active={!value} color={C.violet} onPress={() => { setOpen(false); on(null); }} />{options.map(([k, n]) => <Chip key={k} label={n} active={many ? many.includes(k) : value === n} onPress={() => { if (!many) setOpen(false); on(k); }} />)}</View> : null}</View>;
}

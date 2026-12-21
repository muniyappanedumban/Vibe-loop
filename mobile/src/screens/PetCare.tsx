// Pets, part 1: one pet's feelings, health signs and food (owner 15 Dec 2026; OFF). Opened from the owner's own pet in Pet Corner.
// A feeling is always shown as a guess, health never as a diagnosis. Only the owner opens this page; ticked health signs are not kept.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen } from '../components/UI';
import { TourSpot } from '../components/Tour';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { MOODS, cap, guessLine, tabsOf, week, words, type Care, type Food, type Guess, type Kept, type Mood } from '../lib/petCare';

const K = 'app.screens.PetCare.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const; const gap = { marginBottom: S.md } as const;
const TAB = { mood: () => $t(K + 'feelings', 'Feelings'), health: () => $t(K + 'health', 'Health signs'), food: () => $t(K + 'food', 'Food') };
const ASK: Record<string, () => string> = { sound: () => $t(K + 'sound', 'What do you hear?'), look: () => $t(K + 'look', 'What do you see?'), now: () => $t(K + 'now', 'What is happening?') };

/** The button on the owner's own pet. Nothing is shown while every part is off. */
/** Reference book: every health or food answer shows who checked it, when, and the source. */
type Checked = { by: string; on: string; source: string };
const checkedLine = (c: Checked) => $t('app.screens.PetCare.checked', 'Checked by {by} on {on}. Source: {source}').replace('{by}', c.by).replace('{on}', c.on).replace('{source}', c.source);

export function PetCareEntry({ id, name }: { id: string; name: string }) {
  const nav = require('@react-navigation/native').useNavigation(); const [c, setC] = useState<Care | null>(null);
  useEffect(() => { call<Care>('GET', `/pets/care/${id}`).then(setC).catch(() => setC(null)); }, [id]);
  if (!c || !tabsOf(c.parts).length) return null;
  return <TourSpot id="pets.care"><Card style={{ marginTop: S.md }}><Row icon="heart" title={$t(K + 'entry', 'Feelings, health and food')} sub={name} onPress={() => nav.navigate('PetCare', { id })} /></Card></TourSpot>;
}

export function PetCare({ route, navigation }: any) {
  const id = route?.params?.id as string | undefined; const [c, setC] = useState<Care | null>(null); const [err, setErr] = useState<string | null>(null); const [tab, setTab] = useState<'mood' | 'health' | 'food' | null>(null);
  const load = () => { setErr(null); if (id) call<Care>('GET', `/pets/care/${id}`).then(setC).catch(e => setErr(e?.message ?? $t('app.screens.PetCare.fb1', 'Could not load'))); };
  useEffect(load, [id]);
  if (!id) return <Screen><Header title={$t(K + 'title', 'Pet care')} /><Text style={T.small}>{$t(K + 'open_first', 'Open a pet from Pet Corner.')}</Text></Screen>;
  const tabs = c ? tabsOf(c.parts) : []; const t = tab ?? tabs[0];
  return <Screen>
    <Header title={c?.name ?? $t(K + 'title', 'Pet care')} sub={c ? cap(c.species) : undefined} />
    <LoadState loading={!c && !err} err={err} onRetry={load} />
    {c ? <>
      {tabs.length > 1 ? <View style={[wrap, gap, { marginTop: 0 }]}>{tabs.map(x => <Chip key={x} label={TAB[x]()} active={x === t} onPress={() => setTab(x)} />)}</View> : null}
      {t === 'mood' ? <Feelings c={c} onMoods={moods => setC({ ...c, moods })} /> : t === 'health' ? <Health c={c} toMap={() => navigation.navigate('CityMap', { side: 'glow', layer: 'near:pets' })} /> : t === 'food' ? <Foods c={c} toMap={() => navigation.navigate('CityMap', { side: 'glow', layer: 'near:pets' })} /> : null}
      <PetFun toCamera={l => navigation.navigate('NewPost', { petLook: l })} toMotion={() => navigation.navigate('StudioFx')} />
      <PetStories id={id} open={pid => navigation.navigate('PostDetail', { id: pid })} />
      {c.parts.raji ? <Btn kind="ghost" icon="spark" title={$t(K + 'ask_raji', 'Ask RAJI')} onPress={() => navigation.navigate('RajiAsk')} /> : null}
    </> : null}
  </Screen>;
}

function Feelings({ c, onMoods }: { c: Care; onMoods: (m: Kept[]) => void }) {
  const [pick, setPick] = useState<Record<string, string>>({}); const [g, setG] = useState<Guess | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false); const w = week(c.moods, Date.now());
  const go = async (f: () => Promise<void>) => { setBusy(true); setMsg(''); try { await f(); } catch (e: any) { setMsg(e?.message ?? $t('app.screens.PetCare.fb2', 'That did not work. Try again.')); } finally { setBusy(false); } };
  const keep = (mood: Mood) => go(async () => { onMoods((await call<{ moods: Kept[] }>('POST', `/pets/care/${c.id}/moods`, { mood })).moods); setG(null); setPick({}); setMsg($t(K + 'kept', 'Kept in the diary.')); });
  const clear = async () => { if (await confirm({ title: $t(K + 'clear_q', 'Delete the whole diary?'), message: $t(K + 'clear_s', 'This cannot be undone.'), ok: $t(K + 'delete', 'Delete'), destructive: true })) go(async () => { await call('DELETE', `/pets/care/${c.id}/moods`); onMoods([]); }); };
  return <>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'how', 'How does your pet feel?')}</Text>
      <Text style={T.small}>{$t(K + 'how_s', 'Choose two or three clues. The answer is a guess, not a fact.')}</Text>
      {Object.entries(c.clues).map(([k, list]) => <View key={k} style={{ marginTop: S.md }}><Text style={T.body}>{ASK[k]?.() ?? words(k)}</Text>
        <View style={wrap}>{list.map(x => <Chip key={x} label={words(x)} active={pick[k] === x} onPress={() => { setG(null); setPick(p => ({ ...p, [k]: p[k] === x ? '' : x })); }} />)}</View></View>)}
      <Btn style={{ marginTop: S.md }} title={$t(K + 'guess', 'Make a guess')} disabled={busy || !Object.values(pick).some(Boolean)} onPress={() => go(async () => setG(await call<Guess>('POST', `/pets/care/${c.id}/understand`, Object.fromEntries(Object.entries(pick).filter(([, v]) => v)))))} />
      {g ? <View accessibilityLiveRegion="polite" style={{ marginTop: S.md }}><Text style={T.h3}>{guessLine(g, c.name)}</Text>
        {g.mood ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'right', 'That is right')} disabled={busy} onPress={() => keep(g.mood!)} /> : null}</View> : null}</Card>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'you_know', 'You know best')}</Text><View style={wrap}>{MOODS.map(m => <Chip key={m} label={cap(m)} onPress={() => { if (!busy) keep(m); }} />)}</View>
      {msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{msg}</Text> : null}</Card>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'week', 'Last 7 days')}</Text>
      {w.length ? w.map(([m, n]) => <View key={m} accessible accessibilityLabel={`${cap(m)}, ${n}`} style={{ marginTop: S.sm }}><Text style={T.small}>{cap(m)} · {n}</Text><View style={{ height: 8, borderRadius: 4, backgroundColor: C.violet, width: `${Math.max(6, Math.round(n / w[0][1] * 100))}%` }} /></View>)
        : <Text style={T.small}>{$t(K + 'week_none', 'Nothing kept yet. Only feelings you confirm are shown here.')}</Text>}
      {c.moods.length ? <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'clear', 'Delete diary')} disabled={busy} onPress={clear} /> : null}</Card>
  </>;
}

function Health({ c, toMap }: { c: Care; toMap: () => void }) {
  const [on, setOn] = useState<string[]>([]); const [r, setR] = useState<{ level: string; say: string; note: string; checked?: Checked } | null>(null); const [err, setErr] = useState('');
  const go = () => { setErr(''); call<{ level: string; say: string; note: string; checked?: Checked }>('POST', `/pets/care/${c.id}/health`, { signs: on }).then(setR).catch(e => setErr(e?.message ?? $t('app.screens.PetCare.fb3', 'That did not work. Try again.'))); };
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'signs', 'What do you notice?')}</Text><Text style={T.small}>{$t(K + 'signs_s', 'What you tick is used for this answer only and is not kept.')}</Text>
    <View style={wrap}>{c.signs.map(s => <Chip key={s.id} label={s.name} active={on.includes(s.id)} onPress={() => { setR(null); setOn(x => x.includes(s.id) ? x.filter(i => i !== s.id) : [...x, s.id]); }} />)}</View>
    <Btn style={{ marginTop: S.md }} title={$t(K + 'check', 'Check')} onPress={go} />
    {r ? <View accessibilityLiveRegion="polite" style={{ marginTop: S.md, padding: S.md, borderRadius: 14, backgroundColor: r.level === 'vet' ? C.dangerSoft : r.level === 'watch' ? C.warnSoft : C.moneySoft }}>
      <Text style={[T.h3, { color: r.level === 'vet' ? C.danger : r.level === 'watch' ? C.warn : C.money }]}>{r.say}</Text><Text style={[T.small, { color: r.level === 'vet' ? C.danger : r.level === 'watch' ? C.warn : C.money }]}>{r.note}</Text>{r.checked ? <Text style={[T.tiny, { marginTop: 4 }]}>{checkedLine(r.checked)}</Text> : null}</View> : null}
    {r && r.level !== 'fine' ? <Btn small icon="pin" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'find_vet', 'Find a vet on the map')} onPress={toMap} /> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}</Card>;
}

function Foods({ c, toMap }: { c: Care; toMap: () => void }) {
  const [d, setD] = useState<{ foods: Food[]; note: string; checked?: Checked } | null>(null); const [err, setErr] = useState<string | null>(null); const [q, setQ] = useState('');
  const load = () => { setErr(null); call<{ foods: Food[]; note: string; checked?: Checked }>('GET', `/pets/food?species=${encodeURIComponent(c.species)}`).then(setD).catch(e => setErr(e?.message ?? $t('app.screens.PetCare.fb4', 'Could not load'))); };
  useEffect(load, [c.species]); const list = (d?.foods ?? []).filter(f => f.name.toLowerCase().includes(q.trim().toLowerCase()));
  return <><LoadState loading={!d && !err} err={err} onRetry={load} />{d ? <Card style={gap}>
    <Field label={$t(K + 'search_food', 'Search a food')} value={q} onChangeText={setQ} />
    {list.map(f => <Row key={f.name} title={f.name} sub={f.say} tint={f.verdict === 'never' ? C.danger : f.verdict === 'little' ? C.warn : C.money} />)}
    {list.length ? null : <Text style={T.small}>{$t(K + 'food_none', 'Not in the list. Ask a vet before you give it.')}</Text>}
    <Text style={[T.small, { marginTop: S.sm }]}>{d.note}</Text>
    {d.checked ? <Text style={[T.tiny, { marginTop: 4 }]}>{checkedLine(d.checked)}</Text> : null}
    <Btn small kind="ghost" icon="pin" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'find_vet', 'Find a vet on the map')} onPress={toMap} /></Card> : null}</>;
}

/** Pets, part 3: word stickers, sound library and photo looks (petStickers / petSounds / petMagic, OFF). A part that is off answers 404 and is not shown. */
export function PetFun({ toCamera, toMotion }: { toCamera: (look: string) => void; toMotion: () => void }) {
  const [st, setSt] = useState<Record<string, string[]> | null>(null); const [snd, setSnd] = useState<{ name: string; url: string }[] | null>(null); const [kind, setKind] = useState<'home' | 'wild'>('home'); const [looks, setLooks] = useState<string[] | null>(null);
  useEffect(() => { call<{ stickers: Record<string, string[]> }>('GET', '/pets/fun/stickers').then(r => setSt(r.stickers)).catch(() => setSt(null)); call<{ looks: string[] }>('GET', '/pets/fun/magic').then(r => setLooks(r.looks)).catch(() => setLooks(null)); }, []);
  useEffect(() => { call<{ sounds: { name: string; url: string }[] }>('GET', `/pets/fun/sounds?kind=${kind}`).then(r => setSnd(r.sounds)).catch(() => setSnd(null)); }, [kind]);
  const play = (url: string) => require('react-native').Linking.openURL(url);
  return <>
    {st ? <Card style={gap}><Text style={T.h3}>{$t(K + 'stickers', 'Stickers with words')}</Text><View style={wrap}>{Object.values(st).flat().map(w => <Chip key={w} label={w} onPress={() => require('react-native').Share.share({ message: w })} />)}</View></Card> : null}
    {snd ? <Card style={gap}><Text style={T.h3}>{$t(K + 'sounds', 'Sound library')}</Text>
      <View style={wrap}><Chip label={$t(K + 'home', 'Home')} active={kind === 'home'} onPress={() => setKind('home')} /><Chip label={$t(K + 'wild', 'Wild')} active={kind === 'wild'} onPress={() => setKind('wild')} /></View>
      {snd.length ? snd.map(s => <Row key={s.url} icon="play" title={s.name} onPress={() => play(s.url)} />) : <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'sounds_none', 'No sounds here yet.')}</Text>}</Card> : null}
    {looks ? <Card style={gap}><Text style={T.h3}>{$t(K + 'magic', 'Magic looks')}</Text><View style={wrap}>{looks.map(l => <Chip key={l} label={cap(l)} onPress={() => toCamera(l)} />)}</View>
      <Btn small kind="ghost" icon="film" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'move', 'Make a photo move')} onPress={toMotion} /></Card> : null}
  </>;
}

/** Pet stories (petStories, OFF): the owner's own posts linked to this pet; each opens through the normal post page. */
function PetStories({ id, open }: { id: string; open: (post: string) => void }) {
  const [ids, setIds] = useState<string[] | null>(null); const [link, setLink] = useState(''); const [err, setErr] = useState('');
  useEffect(() => { call<{ posts: string[] }>('GET', `/pets/fun/${id}/posts`).then(r => setIds(r.posts)).catch(() => setIds(null)); }, [id]);
  if (!ids) return null;
  const add = () => { setErr(''); const p = link.trim().split('/').pop() ?? ''; call<{ posts: string[] }>('POST', `/pets/fun/${id}/posts`, { post: p }).then(r => { setIds(r.posts); setLink(''); }).catch(e => setErr(e?.message ?? $t(K + 'fb5', 'That did not work. Try again.'))); };
  const drop = (p: string) => call<{ posts: string[] }>('DELETE', `/pets/fun/${id}/posts/${p}`).then(r => setIds(r.posts)).catch(() => {});
  return <Card style={gap}><Text style={T.h3}>{$t(K + 'stories', 'Pet stories and Loops')}</Text>
    {ids.length ? ids.map((p, i) => <Row key={p} icon="image" title={$t(K + 'post_n', 'Post {n}').replace('{n}', String(ids.length - i))} onPress={() => open(p)} onLongPress={() => drop(p)} />) : <Text style={T.small}>{$t(K + 'stories_none', 'Link your own posts to this pet.')}</Text>}
    <Field label={$t(K + 'post_link', 'Your post link')} value={link} onChangeText={setLink} />
    <Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'link', 'Link')} disabled={!link.trim()} onPress={add} />
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}</Card>;
}

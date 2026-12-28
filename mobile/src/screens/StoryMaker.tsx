// Story maker (owner 13 and 14 Dec 2026; server switch storyMaker, OFF): the person's own words become slides, a map, a timeline, a quiz or a
// comic (lib/storyKinds; each has its own switch), and any of them a short video (storyVideo, /maker/story/video). Saved as
// pictures or as one PDF, or carried on into a story post. Nothing is written for the person: no model is used here, and the page says so.
// One finished set counts once (free ones a day, then the admin's price: asked before paying).
import { t as $t, useFeature } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ScrollView, View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, LoadState, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call, online, useSession } from '../lib/api';
import { savePng, saveFile } from '../lib/savePng';
import { RajiDraft } from '../components/RajiDraft';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { LOOKS, lookOf, SLIDE, SLIDE_PX, STORY_TEXT_MAX } from '../lib/designKinds';
import { mediaUri } from '../components/AudioPlayer';
import { PersonPick } from '../components/PersonPick';
import { dataOf } from '../lib/dataOf';
import { picsOf, type People, type Who } from '../lib/people';
import { usePeople } from '../lib/usePeople';
import { comicOf, leftOut, PLACES, quizOf, STORY_KINDS, storyPages, wasCut, type Cast, type Place, type StoryKind } from '../lib/storyKinds';
import { MapVideo } from '../components/MapVideo';
import { PostCard } from '../components/PostCard';
import { Story3D } from '../components/Story3D';
import { StoryQuizPlay } from '../components/StoryQuizPlay';
import { useMaker } from '../lib/useMaker';
import { leftLine, canMake, PriceAsk, newIdem, askFrom, canPay, askLine } from '../lib/maker';
import { rupeeText } from '../lib/applyFee';

const K = 'app.screens.StoryMaker.';
const NAME: Record<StoryKind, () => string> = { slides: () => $t('app.screens.StoryMaker.kind_slides', 'Slides'), map: () => $t('app.screens.StoryMaker.kind_map', 'Map'), timeline: () => $t('app.screens.StoryMaker.kind_timeline', 'Timeline'), quiz: () => $t('app.screens.StoryMaker.kind_quiz', 'Quiz'), comic: () => $t('app.screens.StoryMaker.kind_comic', 'Comic') };
const HINT: Record<StoryKind, () => string> = {
  slides: () => $t('app.screens.StoryMaker.words_hint', 'Leave an empty line to start a new slide. The first line of each part is its heading.'),
  map: () => $t('app.screens.StoryMaker.hint_map', 'First line: the main idea. Then one part on each line, like “Food: rice, fish, sweets”.'),
  timeline: () => $t('app.screens.StoryMaker.hint_timeline', 'One event on each line, like “2019 - We opened the shop”. A first line without a date is the heading.'),
  quiz: () => $t('app.screens.StoryMaker.hint_quiz', 'A question, then 2 to 4 answers on their own lines. Put * before the right one. Leave an empty line before the next question.'),
  comic: () => $t('app.screens.StoryMaker.hint_comic', 'Write “Asha: Good morning!” and Asha says it. A line without a name is told above the picture. Leave an empty line for a new picture.') };
const SAMPLE: Record<StoryKind, () => string> = {
  slides: () => $t('app.screens.StoryMaker.sample_slides', 'Our shop\nIt opened in 2019.\n\nToday\nFive people work here.'),
  map: () => $t('app.screens.StoryMaker.sample_map', 'Family trip\nFood: rice, fish, sweets\nPlaces: beach, fort\nTo pack: water, caps, medicine\nPeople: four'),
  timeline: () => $t('app.screens.StoryMaker.sample_timeline', 'Our shop\n2019 - We opened on Market Road\n2021 - The second shop\n2024 - Ten people work with us'),
  quiz: () => $t('app.screens.StoryMaker.sample_quiz', 'Which is the largest planet?\nMars\n*Jupiter\nVenus\n\nHow many days are in a week?\n*Seven\nEight'),
  comic: () => $t('app.screens.StoryMaker.sample_comic', 'Early in the morning\nAsha: Are we late?\nRavi: The bus is here!\n\nAsha: Run!') };
const PLACE: Record<Place, () => string> = { outside: () => $t('app.screens.StoryMaker.place_outside', 'Outside'), room: () => $t('app.screens.StoryMaker.place_room', 'In a room'), night: () => $t('app.screens.StoryMaker.place_night', 'At night') };
/** The chosen drawn people as pictures of the pages: loaded first, so a page never becomes a file with a hole in it. */
function useCast(names: string[], who: Record<string, Who>, p: People | null): { cast: Cast; photos?: string[] } {
  const [got, setGot] = useState<{ cast: Cast; photos?: string[] }>({ cast: {} }), key = JSON.stringify(names.map(n => [n, who[n], who[n] ? picsOf(p, who[n].who, who[n].wear)?.pics.plain?.split('?')[0] : ''])), word = $t('app.screens.MyAvatar.mark', 'Avatar');
  useEffect(() => { let on = true; void (async () => { const cast: Cast = {}, photos: string[] = []; for (const n of names) { const w = who[n], x = w && picsOf(p, w.who, w.wear); if (!x?.pics.plain) continue; try { const l = await Promise.all([x.pics.plain, x.pics.laugh ?? x.pics.plain, x.pics.talk ?? x.pics.plain, ...(x.over ? [x.over] : [])].map(u => dataOf(mediaUri(u)))); cast[n] = { n: photos.length, ratio: x.ratio, ...(x.over ? { over: photos.length + 3 } : {}), ...(w.who === 'mine' ? { mark: word } : {}) }; photos.push(...l); } catch { /* not loaded: this one stays as it was drawn before */ } } if (on) setGot(photos.length ? { cast, photos } : { cast: {} }); })(); return () => { on = false; }; }, [key]);
  return got;
}
export function StoryMaker({ navigation, route }: any) {
  const { st, setSt, no: noSt, read: readSt } = useMaker(); const [text, setText] = useState<string>(typeof route?.params?.text === 'string' ? route.params.text.slice(0, STORY_TEXT_MAX) : '');
  const [from, setFrom] = useState(''); const [look, setLook] = useState('sky'); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<PriceAsk | null>(null); const { toast, show } = useToast();
  const sheets = useRef<(SheetRef | null)[]>([]); const idem = useRef(newIdem()); const counted = useRef(false); const want = useRef<number | 'pdf' | 'video'>('pdf');
  const [film, setFilm] = useState(!!route?.params?.mapVideo); const f1 = useFeature('travelMapVideo'), f2 = useFeature('travelCity3d'), filmOn = f1 && f2; const myId = useSession(x => x.accounts.find(a => a.id === x.activeId)?.handle);      // map video (16 Dec): the flight over a 3D place; its own page part
  useEffect(() => { if (route?.params?.mapVideo) setFilm(true); }, [route?.params?.mapVideo]);
  const threeOn = useFeature('story3d'); const [three, setThree] = useState(!!route?.params?.scene3d); useEffect(() => { if (route?.params?.scene3d) { setThree(true); setFilm(false); } }, [route?.params?.scene3d]);      // 3D story (16 Dec): its own page part too
  // Sound under the video: only our own library sounds (staff-added, rights in order). None chosen = a silent video, and the page says so.
  const [sounds, setSounds] = useState<{ id: string; title: string; source: string }[]>([]); const [sound, setSound] = useState<string | null>(null);
  useEffect(() => { if (st?.video || filmOn || threeOn) call<{ items: { id: string; title: string; source: string }[] }>('GET', '/sounds').then(r => setSounds(r.items.filter(x => x.source === 'library').slice(0, 8))).catch(() => setSounds([])); }, [st?.video, filmOn, threeOn]);
  const [kind, setKind] = useState<StoryKind>('slides'); const [place, setPlace] = useState<Place>('outside'); const [play, setPlay] = useState(false);
  const outs = st?.outputs ?? {}; const kinds = STORY_KINDS.filter(k => k === 'slides' || outs[k as 'map'] === true);
  const names = useMemo(() => (kind === 'comic' ? comicOf(text).people : []), [kind, text]), [sel, setSel] = useState<string | null>(null), [people4, setPeople4] = useState<Record<string, Who>>({}), { people } = usePeople('stories', kind === 'comic'), cast = useCast(names, people4, people);
  const L = lookOf(look); const mine = st?.story; const slides = useMemo(() => storyPages(kind, text, lookOf(look), from, place, cast.cast), [kind, text, look, from, place, cast]);
  const quiz = useMemo(() => quizOf(kind === 'quiz' ? text : ''), [kind, text]); const crowded = useMemo(() => (kind === 'comic' ? comicOf(text).crowded : []), [kind, text]); const lost = leftOut(kind, text);
  useEffect(() => { setPlay(false); }, [kind, text]);      // a game of other words is not this one
  const png = (i: number) => sheets.current[i]!.png(SLIDE_PX.width, SLIDE_PX.height);
  // which: a slide number saves that slide as a picture; 'pdf' saves all of them as one file. The first save counts the set.
  const save = async (which: number | 'pdf' | 'video', payPaise?: number) => {
    if (busy || !slides.length) return; want.current = which; setBusy(true);
    try {
      if (!counted.current) { const now = await call<any>('POST', '/maker/use', { tool: 'story', idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setSt(s => (s ? { ...s, story: now } : s)); counted.current = true; setAsk(null); }
      if (typeof which === 'number') { if (await savePng(await png(which), `story-${kind === 'slides' ? 'slide' : kind}-${which + 1}`)) show($t(K + 'saved_png', 'Picture saved')); return; }
      const all: string[] = []; for (let i = 0; i < slides.length; i++) all.push((await png(i)).replace(/\s/g, ''));
      if (which === 'video') {      // the same slides, one after another, 60 seconds at most, no sound; made by the server, which keeps nothing
        const v = await call<{ mp4: string; seconds: number; sound: boolean }>('POST', '/maker/story/video', { slides: all, secEach: Math.max(2, Math.min(8, Math.floor(60 / all.length))), ...(sound ? { sound } : {}) }, 120000);
        if (await saveFile(v.mp4, `story-${kind}`, 'mp4', 'video/mp4')) show((v.sound ? $t(K + 'saved_video_sound', 'Video saved: {n} seconds, with sound') : $t(K + 'saved_video', 'Video saved: {n} seconds, no sound')).replace('{n}', String(v.seconds))); return;
      }
      const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind: 'slide', png: all[0], more: all.slice(1) }, 45000);
      if (await saveFile(r.pdf, `story-${kind}`, 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved'));
    } catch (e: any) {
      const price = askFrom(e?.status, e?.body);
      if (price) setAsk(price);
      else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); }
      else show(e?.message ?? 'Not saved. Please try again.', 'err');
    } finally { setBusy(false); }
  };
  const cardOn = useFeature('postCards'); const [card, setCard] = useState(!!route?.params?.card); useEffect(() => { if (route?.params?.card) setCard(true); }, [route?.params?.card]);      // a post as a card for a story (17 Dec)
  const cardChip = cardOn ? <Chip label={$t(K + 'kind_card', 'Post card')} active={card} onPress={() => { if (!busy) setCard(!card); }} /> : null;
  if (card && cardOn) return <View style={{ flex: 1 }}><Screen><Header title={$t(K + 'card_title', 'Post card')} sub={$t(K + 'card_sub', 'A post or your own words as a picture for your story.')} /><PostCard key={String(route?.params?.card?.of ?? '')} start={route?.params?.card} show={show} navigation={navigation} /></Screen>{toast}</View>;
  if (st === undefined || noSt) return <Screen><Header title={$t(K + 'title', 'Story maker')} /><LoadState loading={!noSt} err={noSt} onRetry={readSt} /></Screen>;
  if (!mine?.on) return <Screen><Header title={$t(K + 'title', 'Story maker')} /><OffNote text={$t(K + 'off', "The story maker isn't available right now.")} of={['storyMaker']} /></Screen>;
  const may = counted.current || canMake(mine); const stop = busy || !slides.length || !may || !!ask;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Story maker')} sub={st?.raji?.story ? $t(K + 'sub_raji', 'Your words, made into pictures. RAJI drafts only when you ask.') : $t(K + 'sub', 'Your own words, made into pictures. Nothing is written for you.')} />
    {kinds.length > 1 || filmOn || threeOn || cardOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }} accessibilityRole="radiogroup">{kinds.map(k => <Chip key={k} label={NAME[k]()} active={!film && !three && kind === k} onPress={() => { if (!busy) { setFilm(false); setThree(false); setKind(k); } }} />)}{cardChip}{filmOn ? <Chip label={$t('app.screens.StoryMaker.kind_flight', 'Map video')} active={film && !three} onPress={() => { if (!busy) { setFilm(true); setThree(false); } }} /> : null}{threeOn ? <Chip label={$t('app.screens.StoryMaker.kind_3d', '3D story')} active={three} onPress={() => { if (!busy) { setThree(true); setFilm(false); } }} /> : null}</View> : null}
    {three && threeOn ? <Story3D key={String(route?.params?.scene3d?.ask ?? '')} navigation={navigation} start={route?.params?.scene3d} show={show} sounds={sounds} myId={myId} /> : film && filmOn ? <MapVideo navigation={navigation} start={route?.params?.mapVideo} show={show} sounds={sounds} myId={myId} /> : <>
    {st?.raji?.story ? <RajiDraft tool="story" hint={$t(K + 'raji_hint', 'What the story is about, in a line or two')} useTitle={$t(K + 'raji_use', 'Use as my story')} use={t => setText(t.slice(0, STORY_TEXT_MAX))} /> : null}
    <Text style={[T.small, { marginBottom: S.sm }]}>{HINT[kind]()}</Text>
    <Field label={$t(K + 'words', 'Your story')} value={text} onChangeText={setText} multiline numberOfLines={7} maxLength={STORY_TEXT_MAX} />
    <Field label={$t(K + 'from', 'From')} value={from} onChangeText={setFrom} maxLength={44} />
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'colour', 'Colour')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{LOOKS.map(l => <Chip key={l.key} label={$t(`app.screens.DesignMaker.look_${l.key}`, l.name)} color={l.accent} active={look === l.key} onPress={() => setLook(l.key)} />)}</View>
    {kind === 'comic' ? <><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'place', 'Where it happens')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{PLACES.map(p => <Chip key={p} label={PLACE[p]()} active={place === p} onPress={() => setPlace(p)} />)}</View>
      {people && names.length && (people.items.length || people.mine) ? <><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'cast', 'Who plays whom? Tap a name to choose a drawn person.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{names.map(n => <Chip key={n} label={n} icon={people4[n] ? 'check' : undefined} active={sel === n} onPress={() => setSel(sel === n ? null : n)} />)}</View>
        {sel && names.includes(sel) ? <><PersonPick key={sel} place="stories" value={people4[sel] ?? null} onChange={v => setPeople4(m => ({ ...m, [sel]: v }))} title={sel} />{people4[sel] ? <Btn small kind="ghost" title={$t(K + 'cast_none', 'As it was drawn before')} onPress={() => setPeople4(m => { const n = { ...m }; delete n[sel]; return n; })} style={{ alignSelf: 'flex-start', marginBottom: S.md }} /> : null}</> : null}</> : null}</> : null}
    {text.trim() ? <View accessibilityLiveRegion="polite">
      {quiz.wrong.length ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{$t(K + 'quiz_fix', 'Not a question yet: part {n}. It needs 2 to 4 answers and one * before the right one.').replace('{n}', quiz.wrong.join(', '))}</Text> : null}
      {crowded.length ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{$t(K + 'comic_fix', 'Picture {n}: two people can speak in one picture. Leave an empty line to start the next one.').replace('{n}', crowded.join(', '))}</Text> : null}
      {lost ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{$t(K + 'too_many', '{n} more don’t fit in one story. Make a second story for them.').replace('{n}', String(lost))}</Text> : null}
      {wasCut(slides, text) ? <Text style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{$t(K + 'cut', 'Some words don’t fit where you see “…”. Make them shorter.')}</Text> : null}</View>
      : <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={$t(K + 'sample', 'Show me an example')} onPress={() => setText(SAMPLE[kind]())} />}
    {slides.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md }}>
      {slides.map((sl, i) => <View key={i}><Card style={{ padding: 0, overflow: 'hidden' }}><DesignSheet ref={r => { sheets.current[i] = r; }} ops={sl} w={SLIDE.w} h={SLIDE.h} shown={240} photos={cast.photos} /></Card>
        <Btn small kind="ghost" icon="image" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={busy && want.current === i ? '…' : $t(K + 'save_one', 'Save this picture')} disabled={stop || (!counted.current && !online())} onPress={() => save(i)} /></View>)}
    </ScrollView> : <Text style={T.small}>{$t(K + 'empty', 'Type your story above to see it here.')}</Text>}
    {kind === 'quiz' && quiz.questions.length ? (play ? <StoryQuizPlay questions={quiz.questions} onClose={() => setPlay(false)} /> : <Btn small icon="play" style={{ alignSelf: 'flex-start', marginTop: S.md }} title={$t(K + 'play', 'Play the quiz')} onPress={() => setPlay(true)} />) : null}
    <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted.current ? $t(K + 'counted', 'This story is counted. Change it and save again as often as you like.') : leftLine(mine)}</Text>
    {st?.video ? <View style={{ marginTop: S.md }}><Text style={T.small}>{sounds.length ? $t(K + 'video_sound', 'Sound for the video') : $t(K + 'video_silent', 'The video has no sound.')}</Text>
      {sounds.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: 6 }}><Chip label={$t(K + 'no_sound', 'No sound')} active={!sound} onPress={() => setSound(null)} />
        {sounds.map(x => <Chip key={x.id} label={x.title} active={sound === x.id} onPress={() => setSound(x.id)} />)}</View> : null}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      <Btn title={busy && want.current === 'pdf' ? '…' : $t(K + 'save_pdf', 'Save all as PDF')} icon="download" disabled={stop || !online()} onPress={() => save('pdf')} />
      {st?.video ? <Btn kind="ghost" icon="play" title={busy && want.current === 'video' ? '…' : $t(K + 'save_video', 'Save as a video')} disabled={stop || !online() || slides.length > 10} onPress={() => save('video')} /> : null}
      <Btn kind="ink" icon="spark" title={$t(K + 'to_post', 'Use as a story post')} disabled={!text.trim()} onPress={() => navigation.navigate('NewPost', { mode: 'story', text: (kind === 'quiz' ? text.replace(/^\s*\*\s*/gm, '') : text).trim().slice(0, 300) })} /></View>
    {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
      <Text style={T.body}>{askLine(ask)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {canPay(ask) ? <Btn small title={`${$t(K + 'pay_and_save', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={busy} onPress={() => save(want.current, ask.paise)} /> : null}
        <Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} disabled={busy} onPress={() => setAsk(null)} /></View>
      {canPay(ask) ? null : <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'need_credits', 'Add credits first, or come back tomorrow for the free ones.')}</Text>}
    </View> : null}</>}
  </Screen>{toast}</View>;
}

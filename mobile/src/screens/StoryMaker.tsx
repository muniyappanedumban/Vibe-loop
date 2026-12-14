// Story maker, slides (owner 13 Dec 2026; server switch storyMaker, OFF): the person's own words become slides, one part on each. Saved as
// pictures or as one PDF, or carried on into a story post. Nothing is written for the person: no model is used here, and the page says so.
// One finished set counts once (free ones a day, then the admin's price: asked before paying).
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ScrollView, View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { savePng, saveFile } from '../lib/savePng';
import { RajiDraft } from '../components/RajiDraft';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { LOOKS, lookOf, SLIDE, SLIDE_PX, STORY_TEXT_MAX, slidesOf, slideOps } from '../lib/designKinds';
import { MakerState, leftLine, canMake, PriceAsk, newIdem, askFrom, canPay, askLine } from '../lib/maker';
import { rupeeText } from '../lib/applyFee';

const K = 'app.screens.StoryMaker.';
export function StoryMaker({ navigation, route }: any) {
  const [st, setSt] = useState<MakerState | null | undefined>(undefined); const [text, setText] = useState<string>(typeof route?.params?.text === 'string' ? route.params.text.slice(0, STORY_TEXT_MAX) : '');
  const [from, setFrom] = useState(''); const [look, setLook] = useState('sky'); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<PriceAsk | null>(null); const { toast, show } = useToast();
  const sheets = useRef<(SheetRef | null)[]>([]); const idem = useRef(newIdem()); const counted = useRef(false); const want = useRef<number | 'pdf' | 'video'>('pdf');
  // Sound under the video: only our own library sounds (staff-added, rights in order). None chosen = a silent video, and the page says so.
  const [sounds, setSounds] = useState<{ id: string; title: string; source: string }[]>([]); const [sound, setSound] = useState<string | null>(null);
  useEffect(() => { if (st?.video) call<{ items: { id: string; title: string; source: string }[] }>('GET', '/sounds').then(r => setSounds(r.items.filter(x => x.source === 'library').slice(0, 8))).catch(() => setSounds([])); }, [st?.video]);
  useEffect(() => { call<MakerState>('GET', '/maker').then(setSt).catch(() => setSt(null)); }, []);
  const slides = useMemo(() => slidesOf(text), [text]); const L = lookOf(look); const mine = st?.story;
  const png = (i: number) => sheets.current[i]!.png(SLIDE_PX.width, SLIDE_PX.height);
  // which: a slide number saves that slide as a picture; 'pdf' saves all of them as one file. The first save counts the set.
  const save = async (which: number | 'pdf' | 'video', payPaise?: number) => {
    if (busy || !slides.length) return; want.current = which; setBusy(true);
    try {
      if (!counted.current) { const now = await call<any>('POST', '/maker/use', { tool: 'story', idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setSt(s => (s ? { ...s, story: now } : s)); counted.current = true; setAsk(null); }
      if (typeof which === 'number') { if (await savePng(await png(which), `story-slide-${which + 1}`)) show($t(K + 'saved_png', 'Picture saved')); return; }
      const all: string[] = []; for (let i = 0; i < slides.length; i++) all.push((await png(i)).replace(/\s/g, ''));
      if (which === 'video') {      // the same slides, one after another, 60 seconds at most, no sound; made by the server, which keeps nothing
        const v = await call<{ mp4: string; seconds: number; sound: boolean }>('POST', '/maker/story/video', { slides: all, secEach: Math.max(2, Math.min(8, Math.floor(60 / all.length))), ...(sound ? { sound } : {}) }, 120000);
        if (await saveFile(v.mp4, 'story-slides', 'mp4', 'video/mp4')) show((v.sound ? $t(K + 'saved_video_sound', 'Video saved: {n} seconds, with sound') : $t(K + 'saved_video', 'Video saved: {n} seconds, no sound')).replace('{n}', String(v.seconds))); return;
      }
      const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind: 'slide', png: all[0], more: all.slice(1) }, 45000);
      if (await saveFile(r.pdf, 'story-slides', 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved'));
    } catch (e: any) {
      const price = askFrom(e?.status, e?.body);
      if (price) setAsk(price);
      else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); }
      else show(e?.message ?? 'Not saved. Please try again.', 'err');
    } finally { setBusy(false); }
  };
  if (st === undefined) return <Screen><Header title={$t(K + 'title', 'Story maker')} /></Screen>;
  if (!mine?.on) return <Screen><Header title={$t(K + 'title', 'Story maker')} /><Text style={T.small}>{$t(K + 'off', "The story maker isn't available right now.")}</Text></Screen>;
  const may = counted.current || canMake(mine); const stop = busy || !slides.length || !may || !!ask;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Story maker')} sub={st?.raji?.story ? $t(K + 'sub_raji', 'Your words, made into slides. RAJI drafts only when you ask.') : $t(K + 'sub', 'Your words, made into slides. Nothing is written for you.')} />
    {st?.raji?.story ? <RajiDraft tool="story" hint={$t(K + 'raji_hint', 'What the story is about, in a line or two')} useTitle={$t(K + 'raji_use', 'Use as my story')} use={t => setText(t.slice(0, STORY_TEXT_MAX))} /> : null}
    <Field label={$t(K + 'words', 'Your story')} placeholder={$t(K + 'words_hint', 'Leave an empty line to start a new slide. The first line of each part is its heading.')} value={text} onChangeText={setText} multiline numberOfLines={7} maxLength={STORY_TEXT_MAX} />
    <Field label={$t(K + 'from', 'From')} value={from} onChangeText={setFrom} maxLength={44} />
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'colour', 'Colour')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{LOOKS.map(l => <Chip key={l.key} label={$t(`app.screens.DesignMaker.look_${l.key}`, l.name)} color={l.accent} active={look === l.key} onPress={() => setLook(l.key)} />)}</View>
    {slides.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md }}>
      {slides.map((sl, i) => <View key={i}><Card style={{ padding: 0, overflow: 'hidden' }}><DesignSheet ref={r => { sheets.current[i] = r; }} ops={slideOps(sl, i, slides.length, L, from)} w={SLIDE.w} h={SLIDE.h} shown={240} /></Card>
        <Btn small kind="ghost" icon="image" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={busy && want.current === i ? '…' : $t(K + 'save_one', 'Save this slide')} disabled={stop || (!counted.current && !online())} onPress={() => save(i)} /></View>)}
    </ScrollView> : <Text style={T.small}>{$t(K + 'empty', 'Type your story above to see the slides.')}</Text>}
    <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted.current ? $t(K + 'counted', 'This story is counted. Change it and save again as often as you like.') : leftLine(mine)}</Text>
    {st?.video ? <View style={{ marginTop: S.md }}><Text style={T.small}>{sounds.length ? $t(K + 'video_sound', 'Sound for the video') : $t(K + 'video_silent', 'The video has no sound.')}</Text>
      {sounds.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: 6 }}><Chip label={$t(K + 'no_sound', 'No sound')} active={!sound} onPress={() => setSound(null)} />
        {sounds.map(x => <Chip key={x.id} label={x.title} active={sound === x.id} onPress={() => setSound(x.id)} />)}</View> : null}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      <Btn title={busy && want.current === 'pdf' ? '…' : $t(K + 'save_pdf', 'Save all as PDF')} icon="download" disabled={stop || !online()} onPress={() => save('pdf')} />
      {st?.video ? <Btn kind="ghost" icon="play" title={busy && want.current === 'video' ? '…' : $t(K + 'save_video', 'Save as a video')} disabled={stop || !online() || slides.length > 10} onPress={() => save('video')} /> : null}
      <Btn kind="ink" icon="spark" title={$t(K + 'to_post', 'Use as a story post')} disabled={!text.trim()} onPress={() => navigation.navigate('NewPost', { mode: 'story', text: text.trim().slice(0, 300) })} /></View>
    {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
      <Text style={T.body}>{askLine(ask)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {canPay(ask) ? <Btn small title={`${$t(K + 'pay_and_save', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={busy} onPress={() => save(want.current, ask.paise)} /> : null}
        <Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} disabled={busy} onPress={() => setAsk(null)} /></View>
      {canPay(ask) ? null : <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'need_credits', 'Add credits first, or come back tomorrow for the free ones.')}</Text>}
    </View> : null}
  </Screen>{toast}</View>;
}

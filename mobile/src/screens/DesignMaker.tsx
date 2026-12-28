// Design maker (owner 13 Dec 2026; server switch designMaker, OFF): the person's own words become a resume, an invitation, a visiting card
// or a photo card, saved as a picture (PNG) or a PDF. The picture is drawn on this phone; the PDF is that same picture put on a page by
// the server, which keeps nothing. One finished design counts once (free ones a day, then the admin's price: asked before paying).
import { Ev } from '../lib/motionEvent';
import { t as $t, useFeature, useSwitch } from '../lib/config';
import { switchModule } from '../components/ModuleSwitch';
import React, { useMemo, useRef, useState } from 'react';
import { Platform, View, Text, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, LoadState, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call, online } from '../lib/api';
import { madeFrom } from '../lib/mineMark';
import { PersonPick } from '../components/PersonPick';
import { pickMedia } from '../lib/media';
import { savePng, saveFile } from '../lib/savePng';
import { RajiDraft } from '../components/RajiDraft';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { DesignKind, KINDS, KIND_ORDER, LOOKS, layout, lookOf, pixels, ready, fileName } from '../lib/designKinds';
import { LSet, Template, drawTemplate, templateFile, templatePixels, templateReady } from '../lib/designLibrary';
import { TemplatePicker } from '../components/TemplatePicker';
import { useMaker } from '../lib/useMaker';
import { leftLine, canMake, PriceAsk, newIdem, askFrom, canPay, askLine } from '../lib/maker';
import { rupeeText } from '../lib/applyFee';

type SizeKey = 'post' | 'story' | 'square' | 'cover';
const SIZES: Record<SizeKey, { width: number; height: number }> = { post: { width: 1080, height: 1350 }, story: { width: 1080, height: 1920 }, square: { width: 1080, height: 1080 }, cover: { width: 1600, height: 900 } };
const SIZE_NAMES: [SizeKey | '', string][] = [['', 'As designed'], ['post', 'Post'], ['story', 'Story'], ['square', 'Square'], ['cover', 'Cover']];
const K = 'app.screens.DesignMaker.';
export function DesignMaker({ route, navigation }: any) {
  const two = useSwitch('sideBySide'), order = KIND_ORDER.filter(x => x !== 'compare' || two); const start: DesignKind = order.includes(route?.params?.kind) ? route.params.kind : 'resume';
  const { st, setSt, no: noSt, read: readSt } = useMaker(); const [kind, setKind] = useState<DesignKind>(start); const [look, setLook] = useState<string>(route?.params?.template?.t?.look ?? 'sky');
  const [v, setV] = useState<Record<string, string>>(route?.params?.values ?? {}); const [photo, setPhoto] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<PriceAsk | null>(null); const { toast, show } = useToast(); const { width } = useWindowDimensions();
  const sheet = useRef<SheetRef>(null); const idem = useRef(newIdem()); const counted = useRef(false); const want = useRef<'png' | 'pdf'>('png');
  const [tpl, setTpl] = useState<{ t: Template; set: LSet } | null>(route?.params?.template?.t?.ops && route.params.template.set ? route.params.template : null); const [browse, setBrowse] = useState(!!route?.params?.find);      // a ready-made design (designLibrary); null = the four plain kinds
  const k = tpl ? tpl.set : KINDS[kind]; const part = tpl ? tpl.t.set : kind; const mine = st?.design;
  const realOn = useSwitch('photorealStyle');      // owner 29 Dec: the photoreal style; a template that has a page for it is drawn with that page
  const ops = useMemo(() => (tpl ? drawTemplate(tpl.t, tpl.set, v, lookOf(look), !Object.values(v).some(x => x?.trim()), realOn) : layout(kind, v, lookOf(look))), [tpl, kind, v, look, realOn]);
  const another = () => { counted.current = false; idem.current = newIdem(); setAsk(null); };
  const pickTpl = (t: Template, set: LSet) => { if (t.id !== tpl?.t.id) another(); setTpl({ t, set }); setLook(t.look); setBrowse(false); };
  const pickKind = (n: DesignKind) => { if (n === kind && !tpl) return; setTpl(null); setKind(n); another(); };      // another kind is another design
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (m) setPhoto(m.uri); } catch (e: any) { show(e.message, 'err'); } };
  const ok = tpl ? templateReady(tpl.set, v, !!photo) : ready(kind, v, !!photo);
  // The first save of a design counts it. Past the free ones the server answers with the price; nothing is paid until the person taps the price.
  const sizesOn = useSwitch('designSizes');
  const [size, setSize] = useState<SizeKey | ''>(route?.params?.size ?? '');
  const moodOn = useFeature('moodMedia'), videoOn = useFeature('storyVideo');      // owner 27 Dec: the same picture as a Hush Mood, or as a short video for the Motion feed
  const profileOn = useFeature('designToProfile');      // owner 28 Dec: a poster as my profile picture (square) or my cover; sent only when the person taps Save on the profile page
  const share = async (to: 'create' | 'mood' | 'video' | 'avatar' | 'cover' = 'create') => { if (busy || !ok || (to === 'create' && !size)) return; setBusy(true);      // one editor for every size: straight into Create as a Post, Story or Blink
    try { const px = size ? SIZES[size] : tpl ? templatePixels(tpl.set) : pixels(kind); const png = (await sheet.current!.png(px.width, px.height)).replace(/\s/g, '').replace(/^data:image\/png;base64,/, ''); let uri = `data:image/png;base64,${png}`;
      const toFile = async (data: string, ext: string) => { if (Platform.OS === 'web') return `data:${ext === 'mp4' ? 'video/mp4' : 'image/png'};base64,${data}`; const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `design-${Date.now()}.${ext}`); await f.write(data, { encoding: 'base64' }); return f.uri as string; };
      if (to === 'video') {      // the server puts the picture into a short clip (features.storyVideo) and keeps nothing
        const v = await call<{ mp4: string; seconds: number }>('POST', '/maker/story/video', { slides: [png], secEach: 6 }, 120000);
        const vu = await toFile(v.mp4.replace(/\s/g, '').replace(/^data:video\/mp4;base64,/, ''), 'mp4'); madeFrom(vu, photo);
        navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri: vu, mime: 'video/mp4', kind: 'video', name: 'design.mp4', durationSec: v.seconds, ...px }] } }, { pop: true }); return;
      }
      uri = await toFile(png, 'png'); madeFrom(uri, photo);
      if (to === 'avatar' || to === 'cover') { navigation.navigate('EditProfile', { made: { field: to === 'cover' ? 'cover' : 'avatar_social', uri } }); return; }
      if (to === 'mood') { switchModule(navigation, 'chat', { screen: 'StatusCompose', params: { captured: [{ uri, mime: 'image/png', kind: 'image', name: 'design.png', ...px }] } }); return; }
      navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, mime: 'image/png', kind: 'image', name: 'design.png', ...px }], ...(size === 'story' ? { mode: 'story' } : {}) } }, { pop: true });
    } catch (e: any) { show(e?.message ?? 'Not ready. Please try again.', 'err'); } finally { setBusy(false); } };
  const save = async (as: 'png' | 'pdf', payPaise?: number) => {
    if (busy || !ok) return; want.current = as; setBusy(true);
    try {
      if (!counted.current) { const now = await call<any>('POST', '/maker/use', { tool: 'design', idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setSt(s => (s ? { ...s, design: now } : s)); counted.current = true; setAsk(null); }
      const px = size ? SIZES[size] : tpl ? templatePixels(tpl.set) : pixels(kind); const png = await sheet.current!.png(px.width, px.height); const name = tpl ? templateFile(tpl.set, v) : fileName(kind, v);
      if (as === 'png') { if (await savePng(png, name)) show($t(K + 'saved_png', 'Picture saved')); return; }
      const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind: part, png: png.replace(/\s/g, '') }, 30000);
      if (await saveFile(r.pdf, name, 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved'));
    } catch (e: any) {
      const price = askFrom(e?.status, e?.body);
      if (price) setAsk(price);
      else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); }
      else show(e?.message ?? 'Not saved. Please try again.', 'err');
    } finally { setBusy(false); }
  };
  if (st === undefined || noSt) return <Screen><Header title={$t(K + 'title', 'Design maker')} /><LoadState loading={!noSt} err={noSt} onRetry={readSt} /></Screen>;
  if (!mine?.on) return <Screen><Header title={$t(K + 'title', 'Design maker')} /><OffNote text={$t(K + 'off', "The design maker isn't available right now.")} of={['designMaker']} /></Screen>;
  const shown = Math.min(width - S.lg * 2, 420); const may = counted.current || canMake(mine);
  if (browse) return <Screen><Header title={$t(K + 'lib_title', 'Ready-made designs')} sub={$t(K + 'lib_sub', 'Tap one, then put in your own words.')} onBack={() => setBrowse(false)} /><TemplatePicker first={route?.params?.find} onPick={pickTpl} /></Screen>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Design maker')} sub={$t(K + 'sub', 'Your words, made into a design. Save it as a picture or a PDF.')} />
    {st?.library ? <View style={{ marginBottom: S.md }}>
      <Btn kind={tpl ? 'ghost' : 'prism'} icon="layers" title={tpl ? $t(K + 'lib_change', 'Choose another design') : $t(K + 'lib_open', 'Start from a ready-made design')} onPress={() => setBrowse(true)} />
      {tpl ? <Text style={[T.small, { marginTop: 6 }]}>{`${tpl.set.name}: ${tpl.t.name}`}</Text> : null}</View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{order.map(n => <Chip key={n} label={$t(`${K}kind_${n}`, KINDS[n].name)} active={!tpl && kind === n} onPress={() => pickKind(n)} />)}</View>
    {k.fields.map(f => <Field key={`${part}.${f.key}`} label={$t(`${K}f_${part}_${f.key}`, f.label)} placeholder={f.hint ? $t(`${K}h_${part}_${f.key}`, f.hint) : undefined} value={v[f.key] ?? ''} maxLength={f.max}
      multiline={!!f.lines} numberOfLines={f.lines} onChangeText={(t: string) => setV(o => ({ ...o, [f.key]: t }))} />)}
    {!tpl && kind === 'resume' && st?.raji?.design ? <RajiDraft tool="design" hint={$t(K + 'raji_hint', 'Your work and what you are good at, in a line or two')} useTitle={$t(K + 'raji_use', 'Use as “About you”')} use={t => setV(o => ({ ...o, about: t.slice(0, 300) }))} /> : null}
    {k.photo ? <Btn small kind="ghost" icon="image" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={photo ? $t(K + 'change_photo', 'Change photo') : $t(K + 'add_photo', 'Add your photo')} onPress={pick} /> : null}{k.photo ? <PersonPick place="pictures" then={pick} /> : null}
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'colour', 'Colour')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{LOOKS.map(l => <Ev key={l.key} motionKey="glow.r132_studio_graphics_theme" kind="slide" when={look === l.key} trigger={look === l.key}><Chip label={$t(`${K}look_${l.key}`, l.name)} color={l.accent} active={look === l.key} onPress={() => setLook(l.key)} /></Ev>)}</View>
    {sizesOn ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{SIZE_NAMES.map(([k2, l]) => <Chip key={k2 || 'own'} label={$t(K + 'size_' + (k2 || 'own'), l)} active={size === k2} onPress={() => setSize(k2)} />)}</View> : null}
    <Card style={{ padding: 0, overflow: 'hidden', alignSelf: 'center' }}><DesignSheet ref={sheet} ops={ops} w={k.w} h={k.h} shown={shown} photoUri={photo} frame={size ? { w: SIZES[size].width, h: SIZES[size].height, bg: lookOf(look).bg } : undefined} /></Card>
    <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted.current ? $t(K + 'counted', 'This design is counted. Change it and save again as often as you like.') : leftLine(mine)}</Text>
    {!ok ? <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{k.photo && !photo ? $t(K + 'need_photo', 'Add your photo and the big line first.') : $t(K + 'need_words', 'Fill in the first line to save.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      {sizesOn && size && size !== 'cover' ? <Btn kind="ink" icon="send" title={size === 'story' ? $t(K + 'to_story', 'Use as a story') : $t(K + 'to_post', 'Use in a post')} disabled={busy || !ok} onPress={() => share('create')} /> : null}
      {profileOn && size === 'square' ? <Btn kind="ghost" icon="user" title={$t(K + 'to_avatar', 'Use as my profile picture')} disabled={busy || !ok} onPress={() => share('avatar')} /> : null}
      {profileOn && size === 'cover' ? <Btn kind="ghost" icon="image" title={$t(K + 'to_cover', 'Use as my cover')} disabled={busy || !ok} onPress={() => share('cover')} /> : null}
      {moodOn ? <Btn kind="ghost" icon="send" title={$t(K + 'to_mood', 'Share as a Mood')} disabled={busy || !ok} onPress={() => share('mood')} /> : null}
      {videoOn ? <Btn kind="ghost" icon="spark" title={busy ? '…' : $t(K + 'to_video', 'Make a short video')} disabled={busy || !ok || !online()} onPress={() => share('video')} /> : null}
      <Btn title={busy && want.current === 'png' ? '…' : $t(K + 'save_png', 'Save picture')} icon="image" disabled={busy || !ok || !may || !!ask || (!counted.current && !online())} onPress={() => save('png')} />
      <Btn kind="ink" title={busy && want.current === 'pdf' ? '…' : $t(K + 'save_pdf', 'Save PDF')} icon="download" disabled={busy || !ok || !may || !!ask || !online()} onPress={() => save('pdf')} /></View>
    {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
      <Text style={T.body}>{askLine(ask)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {canPay(ask) ? <Btn small title={`${$t(K + 'pay_and_save', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={busy} onPress={() => save(want.current, ask.paise)} /> : null}
        <Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} disabled={busy} onPress={() => setAsk(null)} /></View>
      {canPay(ask) ? null : <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'need_credits', 'Add credits first, or come back tomorrow for the free ones.')}</Text>}
    </View> : null}
    <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t(K + 'note', 'The PDF is the same picture on a page, so its words cannot be copied out of it.')}</Text>
  </Screen>{toast}</View>;
}

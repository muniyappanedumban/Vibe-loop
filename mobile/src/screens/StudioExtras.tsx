// Studio extras (owner 21 Dec, Studio ideas; each behind its own switch, all OFF): old photo fix, background blur, collage by colour,
// brand kit. Your own photos only; the new picture stays private until you post it. Server: studio_more.py.
import { madeFrom } from '../lib/mineMark';
import React, { useEffect, useState } from 'react';
import { Image, ScrollView, Text, TextInput, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { T } from '../theme/tokens';
import { Btn, Header, LoadState, Screen, useToast } from '../components/UI';
import { uploadMedia } from '../lib/uploads';
import { mediaUri } from '../lib/mediaUri';
import { PhotoTools, type Made } from '../components/PhotoTools';
import { MediaChecks } from '../components/MediaChecks';

export function StudioExtras({ navigation }: any) {
  const f = useConfig(c => c.cfg.features as any); const { toast, show } = useToast();
  const [busy, setBusy] = useState(false); const [made, setMade] = useState<Made | null>(null);
  const [kit, setKit] = useState<{ words?: string[]; colours: string[]; font: string; logo: string; tone?: string; avoid?: string[] } | null>(null); const [word, setWord] = useState(''); const [never, setNever] = useState(''); const [kitBad, setKitBad] = useState<string | null>(null); const [hex, setHex] = useState('');
  // Shown only when it was really read: an empty kit after a failed read would be saved over the real one.
  const loadKit = () => { if (f.brandKit !== true) return; setKitBad(null); call<any>('GET', '/me/brand-kit').then(setKit, e => setKitBad(e?.message ?? $t('app.screens.StudioExtras.kit_bad', 'Your brand kit could not be loaded.'))); }; useEffect(loadKit, []);
  const pick = async (many: boolean) => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.9, allowsMultipleSelection: many, selectionLimit: many ? 9 : 1 });
    if (r.canceled) return null; const out: string[] = [];
    for (const a of r.assets) out.push((await uploadMedia(a.uri, a.mimeType ?? 'image/jpeg', a.fileName ?? 'photo.jpg')).url); return out;
  };
  const run = async (path: string, many = false) => { try { const u = await pick(many); if (!u) return; setBusy(true);
    setMade(await call<any>('POST', path, many ? { urls: u } : { url: u[0] })); } catch (e: any) { show(e?.message ?? 'Not made', 'err'); } finally { setBusy(false); } };
  const saveKit = (k: NonNullable<typeof kit>) => call<any>('PUT', '/me/brand-kit', k).then(v => { setKit(v); show($t('app.screens.StudioExtras.saved', 'Saved')); }).catch(e => show(e?.message ?? 'Not saved', 'err'));
  const tools: [string, string, string, boolean][] = [['oldPhotoFix', '/studio/old-photo', $t('app.screens.StudioExtras.old', 'Fix an old photo'), false],
    ['photoBlur', '/studio/blur-back', $t('app.screens.StudioExtras.blur', 'Blur the background'), false], ['enlargePhoto', '/studio/enlarge', $t('app.screens.StudioExtras.enlarge', 'Make a photo twice as large'), false], ['colourCollage', '/studio/colour-collage', $t('app.screens.StudioExtras.collage', 'Collage by colour'), true]];
  const toStudio = async () => { try { const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}studio-${Date.now()}.jpg`;
    const r = await F.downloadAsync(mediaUri(shown!), to); if (r.status !== 200) throw new Error('Not saved');
    navigation.navigate('NewPost', { captured: [{ uri: madeFrom(r.uri, shown), name: 'photo.jpg', mime: 'image/jpeg', size: 0, kind: 'image' }] }); } catch (e: any) { show(e?.message ?? 'Not opened', 'err'); } };
  const shown = made ? (made.view?.[made.url] ?? made.url) : null;
  return <Screen><Header title={$t('app.screens.StudioExtras.title', 'Studio extras')} onBack={() => navigation.goBack()} />
    <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ padding: 14, gap: 10 }}>
      <AskRajiBtn about={$t('app.screens.StudioExtras.raji', 'Help me with Studio extras: old photo fix, background blur, collage, brand kit')} />
      {tools.filter(t => f[t[0]] === true).map(t => <Btn key={t[0]} kind="ink" title={t[2]} disabled={busy} onPress={() => run(t[1], t[3])} />)}
      {busy ? <Text style={T.small}>{$t('app.screens.StudioExtras.working', 'Working on it…')}</Text> : null}
      <PhotoTools onMade={setMade} show={show} />
      {shown ? <View style={{ gap: 8 }}><Image source={{ uri: mediaUri(shown)! }} style={{ width: '100%', aspectRatio: 1, borderRadius: 12 }} resizeMode="contain" />
        <Text style={T.small}>{$t('app.screens.StudioExtras.private', 'Only you can see this until you post it.')}{made?.says ? ` ${made.says}` : ''}</Text>
        <Btn kind="ghost" title={$t('app.screens.StudioExtras.post', 'Post it')} onPress={toStudio} /></View> : null}
      <MediaChecks show={show} />
      {f.brandKit === true && !kit ? <LoadState loading={!kitBad} err={kitBad} onRetry={loadKit} /> : null}
      {f.brandKit === true && kit ? <View style={{ gap: 8 }}><Text style={T.h3} numberOfLines={1} adjustsFontSizeToFit>{$t('app.screens.StudioExtras.kit', 'Brand kit')}</Text>
        <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }}>{kit.colours.map(c => <Btn key={c} small kind="ghost" title={c} onPress={() => saveKit({ ...kit, colours: kit.colours.filter(x => x !== c) })} />)}</View>
        <TextInput value={hex} onChangeText={setHex} autoCapitalize="none" maxLength={7} placeholder="#1A2B3C" onSubmitEditing={() => { if (kit.colours.length < 6) saveKit({ ...kit, colours: [...kit.colours, hex] }); setHex(''); }} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12 }]} />
        <TextInput value={kit.font} onChangeText={font => setKit({ ...kit, font })} onEndEditing={() => saveKit(kit)} maxLength={40} placeholder={$t('app.screens.StudioExtras.font', 'Font name')} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12 }]} />
        {f.brandCheck === true ? <><View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }}>{(kit.words ?? []).map(x => <Btn key={x} small kind="ghost" icon="trash" title={x} onPress={() => saveKit({ ...kit, words: kit.words!.filter(y => y !== x) })} />)}</View>
          <TextInput value={word} onChangeText={setWord} maxLength={30} accessibilityLabel={$t('app.screens.StudioExtras.kit_word', 'A word or name of your brand')} placeholder={$t('app.screens.StudioExtras.kit_word', 'A word or name of your brand')} onSubmitEditing={() => { if (word.trim() && (kit.words ?? []).length < 8) saveKit({ ...kit, words: [...(kit.words ?? []), word.trim()] }); setWord(''); }} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12 }]} /></> : null}
        {f.brandVoice === true ? <><Text style={T.small}>{$t('app.screens.StudioExtras.voice', 'How your brand speaks. The writing helper follows it and tells you when a word you avoid slipped in.')}</Text>
          <TextInput value={kit.tone ?? ''} onChangeText={tone => setKit({ ...kit, tone })} onEndEditing={() => saveKit(kit)} maxLength={60} accessibilityLabel={$t('app.screens.StudioExtras.tone', 'Tone, in your words')} placeholder={$t('app.screens.StudioExtras.tone_eg', 'Tone, in your words: warm and short')} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12 }]} />
          <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap' }}>{(kit.avoid ?? []).map(x => <Btn key={x} small kind="ghost" icon="trash" title={x} onPress={() => saveKit({ ...kit, avoid: kit.avoid!.filter(y => y !== x) })} />)}</View>
          <TextInput value={never} onChangeText={setNever} maxLength={30} accessibilityLabel={$t('app.screens.StudioExtras.never_word', 'A word your brand never uses')} placeholder={$t('app.screens.StudioExtras.never_word', 'A word your brand never uses')} onSubmitEditing={() => { const w = never.trim(); if (w && (kit.avoid ?? []).length < 12) saveKit({ ...kit, avoid: [...(kit.avoid ?? []), w] }); setNever(''); }} style={[T.body, { borderWidth: 1, borderColor: '#8886', borderRadius: 12, padding: 12 }]} /></> : null}
        <Btn small kind="ghost" title={kit.logo ? $t('app.screens.StudioExtras.logo_change', 'Change logo') : $t('app.screens.StudioExtras.logo', 'Add logo')} onPress={async () => { const u = await pick(false).catch(() => null); if (u) saveKit({ ...kit, logo: u[0] }); }} /></View> : null}
    </ScrollView>{toast}</Screen>;
}

// Memeforge (VibeMeme, STUDIO-023): your own photo + top and bottom text, posted as a normal Drop whose text lines are
// canvas stickers (PUT /posts/{id}/canvas). Original assets only — no celebrity, film or other-platform templates.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Image } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, useToast } from '../components/UI';
import { CanvasText, CanvasSticker } from '../components/CanvasText';
import { PersonPick } from '../components/PersonPick';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { call, online } from '../lib/api';
import { postOnce } from '../lib/postOnce';
import { useAltOn } from '../components/AltTexts';
import { ALT_MAX } from '../lib/imageAlt';

const MAX = 40;  // backend sticker value limit
const COLORS = ['#FFFFFF', '#FFE14D', '#7CF5C8'];

export function MemeMaker({ navigation }: any) {
  const [photo, setPhoto] = useState<{ uri: string; mime: string; name: string; w: number; h: number } | null>(null);
  const [top, setTop] = useState(''); const [bottom, setBottom] = useState(''); const [color, setColor] = useState(COLORS[0]);
  const altOn = useAltOn(); const [alt, setAlt] = useState('');
  const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const stickers: CanvasSticker[] = [
    ...(top.trim() ? [{ kind: 'text' as const, value: top.trim().toUpperCase(), x: 0.5, y: 0.09, scale: 1.3, color }] : []),
    ...(bottom.trim() ? [{ kind: 'text' as const, value: bottom.trim().toUpperCase(), x: 0.5, y: 0.9, scale: 1.3, color }] : []),
  ];
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (m) setPhoto({ uri: m.uri, mime: m.mime, name: m.name, w: m.width || 1, h: m.height || 1 }); } catch (e: any) { show(e.message, 'err'); } };
  const post = async () => {
    if (!photo) return; setBusy(true);
    try {
      const up = await uploadMedia(photo.uri, photo.mime, photo.name);
      await postOnce({ kind: 'photo', text: [top, bottom].filter(x => x.trim()).join(' / ').slice(0, 200), mediaUrl: up.url, ...(altOn && alt.trim() ? { media: [{ url: up.url, alt: alt.trim() }] } : {}), mood: 'Funny', interest: 'Comedy' }, `meme ${photo.uri} ${top} ${bottom}`, p => call('PUT', `/posts/${p.id}/canvas`, { stickers }));
      show('Meme posted'); setTimeout(() => navigation.goBack(), 600);
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const w = 340; const h = photo ? Math.min(460, Math.max(240, (w * photo.h) / photo.w)) : 300;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MemeMaker.meme_maker", "Meme Maker")} sub={$t("app.screens.MemeMaker.your_photo_your_words", "Your photo, your words")} />
      <Card style={{ padding: 0, overflow: 'hidden', alignItems: 'center' }} onPress={photo ? undefined : pick}>
        {photo ? <View style={{ width: '100%', height: h }}><Image source={{ uri: photo.uri }} style={{ width: '100%', height: '100%' }} resizeMode="cover" /><CanvasText stickers={stickers} /></View>
          : <View style={{ height: h, alignItems: 'center', justifyContent: 'center' }}><Text style={T.h3}>{$t("app.screens.MemeMaker.pick_one_of_your_photos", "Pick one of your photos")}</Text><Text style={T.small}>{$t("app.screens.MemeMaker.tap_here", "Tap here")}</Text></View>}
      </Card>
      {photo ? <Btn small kind="ghost" title={$t("app.screens.MemeMaker.change_photo", "Change photo")} icon="image" style={{ alignSelf: 'flex-end', marginTop: 6 }} onPress={pick} /> : null}
      <PersonPick place="pictures" then={pick} />
      <Field label={`Top text (${top.length}/${MAX})`} value={top} onChangeText={v => setTop(v.slice(0, MAX))} placeholder={$t("app.screens.MemeMaker.when_the_chai_is_just_right", "WHEN THE CHAI IS JUST RIGHT")} />
      <Field label={`Bottom text (${bottom.length}/${MAX})`} value={bottom} onChangeText={v => setBottom(v.slice(0, MAX))} placeholder={$t("app.screens.MemeMaker.and_the_biscuit_doesn_t_break", "AND THE BISCUIT DOESN'T BREAK")} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{COLORS.map(c => <Chip key={c} label={c === '#FFFFFF' ? 'White' : c === '#FFE14D' ? 'Yellow' : 'Mint'} active={color === c} onPress={() => setColor(c)} />)}</View>
      {photo && altOn ? <Field label={$t("app.components.AltTexts.add", "Describe your pictures")} value={alt} onChangeText={setAlt} maxLength={ALT_MAX} multiline placeholder={$t("app.components.AltTexts.why", "Optional. People who use a screen reader hear this.")} /> : null}
      <Btn title={busy ? 'Posting…' : 'Post meme'} icon="send" disabled={busy || !photo || !online() || (!top.trim() && !bottom.trim())} onPress={post} />
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.MemeMaker.use_your_own_photos_memes_of_real_people", "Use your own photos. Memes of real people need their consent; film stills and other apps' content aren't allowed.")}</Text>
    </Screen>{toast}</View>
  );
}

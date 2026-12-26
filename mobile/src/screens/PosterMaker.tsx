// Festcraft (VibeDesign/VibeFest, STUDIO-028): festival posters and invitations on YOUR photo. Each template is an
// original colour preset (Vibe Lens, #133) plus three text lines placed as canvas text stickers (same as Memeforge).
// No celebrity, film, deity-image or other-platform artwork is bundled — only colour washes and your words.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Platform, View, Text, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, useToast } from '../components/UI';
import { Media } from '../components/Lens';
import { CanvasText, CanvasSticker } from '../components/CanvasText';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { call, online } from '../lib/api';
import { postOnce } from '../lib/postOnce';
import { useAltOn } from '../components/AltTexts';
import { useFestival } from '../components/FestivalDay';
import { useTextStyles } from '../lib/textFonts';
import { posterFont } from '../lib/festLetters';
import { festPic } from '../theme/festivalWear';
import { ALT_MAX } from '../lib/imageAlt';

type Tpl = { key: string; name: string; lens: string; color: string; title: string; detail: string; interest: string };
const TPLS: Tpl[] = [
  { key: 'diwali', name: 'Diwali', lens: 'diwali', color: '#FFE08A', title: 'Happy Diwali', detail: 'Lights, sweets & us', interest: 'Life' },
  { key: 'holi', name: 'Holi', lens: 'holi', color: '#FFFFFF', title: 'Happy Holi', detail: 'Colours at our place', interest: 'Life' },
  { key: 'pongal', name: 'Pongal', lens: 'pongal', color: '#FFF4C2', title: 'Happy Pongal', detail: 'Sweet pongal, sweeter year', interest: 'Food' },
  { key: 'onam', name: 'Onam', lens: 'onam', color: '#FFF4C2', title: 'Happy Onam', detail: 'Sadya at noon', interest: 'Food' },
  { key: 'ugadi', name: 'Ugadi', lens: 'ugadi', color: '#FFFFFF', title: 'Happy Ugadi', detail: 'A fresh new year', interest: 'Life' },
  { key: 'eid', name: 'Eid', lens: 'eid', color: '#F6E7B8', title: 'Eid Mubarak', detail: 'Join us for biryani', interest: 'Food' },
  { key: 'wedding', name: 'Wedding', lens: 'rosegold', color: '#FFFFFF', title: 'We are getting married', detail: 'Save the date', interest: 'Life' },
  { key: 'birthday', name: 'Birthday', lens: 'sunburst', color: '#FFFFFF', title: "You're invited!", detail: 'Birthday party', interest: 'Life' },
];
const MAX = 40;
// Festival Stickies (SOC): an emoji sticker set per festival, tap to add (up to 6) — Unicode emoji only, no bundled art.
const FEST: Record<string, string[]> = { diwali: ['🪔', '✨', '🎆', '🍬', '🪅'], holi: ['🎨', '💦', '🌈', '🎉', '🫧'], pongal: ['🌾', '🍚', '🐄', '☀️', '🎋'],
  onam: ['🌼', '🛶', '🍌', '🌺', '🐘'], ugadi: ['🌿', '🥭', '🌸', '🎊', '🌞'], eid: ['🌙', '⭐', '🕌', '🍲', '🤲'], wedding: ['💍', '💐', '💖', '🎶', '🥂'], birthday: ['🎂', '🎈', '🎁', '🥳', '🕯️'] };
const SPOTS: [number, number][] = [[0.12, 0.3], [0.88, 0.3], [0.15, 0.62], [0.85, 0.62], [0.5, 0.36], [0.5, 0.7]];

export function PosterMaker({ navigation, route }: any) {
  const got: { title?: string; detail?: string; from?: string } | undefined = route?.params?.lines;   // Make from a link: the words the page showed, to change freely
  const [tpl, setTpl] = useState<Tpl>(TPLS[0]);
  const [photo, setPhoto] = useState<{ uri: string; mime: string; name: string } | null>(null);
  const [title, setTitle] = useState((got?.title || TPLS[0].title).slice(0, MAX)); const [detail, setDetail] = useState((got ? got.detail ?? '' : TPLS[0].detail).slice(0, MAX)); const [from, setFrom] = useState((got?.from ?? '').slice(0, MAX));
  const altOn = useAltOn(); const [alt, setAlt] = useState('');
  const [busy, setBusy] = useState(false); const { toast, show } = useToast(); const [emo, setEmo] = useState<string[]>([]);
  // the drawn scene of a festival instead of a photo (features.festivalLooks, OFF): no colour wash over it
  const fest = useFestival(), [scene, setScene] = useState(false), [type, setType] = useState<string | undefined>(route?.params?.type), { list } = useTextStyles('post');
  const drawn = async (pic: string, words?: { title: string; detail: string }) => { try { let uri = festPic(pic); if (Platform.OS !== 'web') { const F: any = await import('expo-file-system/legacy'); const r = await F.downloadAsync(uri, `${F.cacheDirectory}fest-${pic.split('/').pop()}`); if (r.status !== 200) throw new Error(); uri = r.uri; } setPhoto({ uri, mime: 'image/webp', name: 'festival.webp' }); setScene(true); if (words) { setTitle(words.title.slice(0, MAX)); setDetail(words.detail.slice(0, MAX)); } } catch { show($t('app.screens.PosterMaker.no_scene', 'The picture did not come. Try again.'), 'err'); } };
  useEffect(() => { if (route?.params?.scene) void drawn(route.params.scene); }, []);
  const font = scene ? posterFont(type, title, list?.fonts) : undefined;      // the festival's own letters, only where the post keeps them (features.magicFonts)
  const lens = scene ? '' : tpl.lens;
  // switching template only replaces text you haven't changed yourself
  const choose = (t: Tpl) => { if (title === tpl.title) setTitle(t.title); if (detail === tpl.detail) setDetail(t.detail); setTpl(t); setEmo([]); };
  const stickers: CanvasSticker[] = [
    ...(title.trim() ? [{ kind: 'text' as const, value: title.trim(), x: 0.5, y: 0.12, scale: 1.4, color: tpl.color, ...(font ? { font } : {}) }] : []),
    ...(detail.trim() ? [{ kind: 'text' as const, value: detail.trim(), x: 0.5, y: 0.82, scale: 0.9, color: tpl.color }] : []),
    ...(from.trim() ? [{ kind: 'text' as const, value: from.trim(), x: 0.5, y: 0.93, scale: 0.6, color: tpl.color }] : []),
    ...emo.map((e, i) => ({ kind: 'emoji' as const, value: e, x: SPOTS[i][0], y: SPOTS[i][1], scale: 1.6 })),
  ];
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (m) { setPhoto({ uri: m.uri, mime: m.mime, name: m.name }); setScene(false); } } catch (e: any) { show(e.message, 'err'); } };
  const post = async () => {
    if (!photo) return; setBusy(true);
    try {
      const up = await uploadMedia(photo.uri, photo.mime, photo.name);
      await postOnce({ kind: 'photo', text: [title, detail, from].filter(x => x.trim()).join(' · ').slice(0, 200), mediaUrl: up.url, ...(altOn && alt.trim() ? { media: [{ url: up.url, alt: alt.trim() }] } : {}), ...(lens ? { lens } : {}), mood: 'Happy', interest: tpl.interest }, `poster ${tpl.key} ${photo.uri} ${title} ${detail} ${from}`, p => call('PUT', `/posts/${p.id}/canvas`, { stickers }));
      show('Poster posted'); setTimeout(() => navigation.goBack(), 600);
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.PosterMaker.poster_maker", "Poster Maker")} sub={$t("app.screens.PosterMaker.festival_posters_invitations_on_your_pho", "Festival posters & invitations on your photo")} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: S.md }}>
        {TPLS.map(t => <Chip key={t.key} label={t.name} active={tpl.key === t.key} onPress={() => choose(t)} />)}
      </ScrollView>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: S.md }}>
        {(FEST[tpl.key] ?? []).map(e => <Chip key={e} label={e} active={emo.includes(e)} onPress={() => setEmo(x => (x.includes(e) ? x.filter(y => y !== e) : x.length < 6 ? [...x, e] : x))} />)}
      </ScrollView>
      <Card style={{ padding: 0, overflow: 'hidden' }} onPress={photo ? undefined : pick}>
        <Media uri={photo?.uri} hue={30} lens={lens} h={420}>
          <CanvasText stickers={stickers} />
          {!photo ? <View style={{ position: 'absolute', left: 0, right: 0, top: '45%', alignItems: 'center' }}><Text style={[T.h3, { color: '#fff' }]}>{$t("app.screens.PosterMaker.tap_to_pick_your_photo", "Tap to pick your photo")}</Text></View> : null}
        </Media>
      </Card>
      {fest?.pic && !scene ? <Btn small kind="ghost" icon="spark" title={$t('app.screens.PosterMaker.festival_scene', "Use today's festival picture")} style={{ alignSelf: 'flex-end', marginTop: 6 }} onPress={() => { setType(fest.type); void drawn(fest.pic!, { title: fest.own ?? fest.greet, detail: fest.own ? fest.greet : fest.name }); }} /> : null}
      {photo ? <Btn small kind="ghost" title={$t("app.screens.PosterMaker.change_photo", "Change photo")} icon="image" style={{ alignSelf: 'flex-end', marginTop: 6 }} onPress={pick} /> : null}
      <Field label={`Headline (${title.length}/${MAX})`} value={title} onChangeText={v => setTitle(v.slice(0, MAX))} />
      <Field label={`Details — date, time or place (${detail.length}/${MAX})`} value={detail} onChangeText={v => setDetail(v.slice(0, MAX))} placeholder={$t("app.screens.PosterMaker.sat_12_nov_7_pm_our_home", "Sat 12 Nov · 7 pm · Our home")} />
      <Field label={`From (optional, ${from.length}/${MAX})`} value={from} onChangeText={v => setFrom(v.slice(0, MAX))} placeholder={$t("app.screens.PosterMaker.with_love_the_iyers", "With love, the Iyers")} />
      {photo && altOn ? <Field label={$t("app.components.AltTexts.add", "Describe your pictures")} value={alt} onChangeText={setAlt} maxLength={ALT_MAX} multiline placeholder={$t("app.components.AltTexts.why", "Optional. People who use a screen reader hear this.")} /> : null}
      <Btn title={busy ? 'Posting…' : 'Post poster'} icon="send" disabled={busy || !photo || !online() || !title.trim()} onPress={post} />
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.PosterMaker.templates_are_vibeloop_s_own_colour_styl", "Templates are LoopVib's own colour styles. Use your own photos; don't use film stills, celebrity pictures or other apps' designs.")}</Text>
    </Screen>{toast}</View>
  );
}

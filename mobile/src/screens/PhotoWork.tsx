// Create, parts 12 and 15 of the owner's 37 (16 Dec): Light and colour (features.photoLight) and One picture across slides (features.swipeSplit); both OFF.
// Both are worked out on this phone: the photo goes nowhere until the person uses it in a post.
import { vfs, vsp } from '../theme/tokens';
import { usePageWindow } from '../lib/pageWidth';
import React, { useEffect, useRef, useState } from 'react';
import { Image, Platform, ScrollView, Text, View } from 'react-native';
import { Btn, Card, Chip, Header, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { LightSliders, bakeLight, type LightPic } from '../components/LightSliders';
import { t as $t, useLimit, useSwitch } from '../lib/config';
import { bakeFrag } from '../lib/glBake';
import { pickMedia } from '../lib/media';
import { PLAIN_LIGHT, SHAPES, SLIDES, SLIDE_FRAG, bestSlides, isPlain, slideAt, slideSize, tooSmall, type Shape } from '../lib/photoLight';
import { C, S, T } from '../theme/tokens';

const K = 'app.screens.PhotoWork.'; const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const;
const toPost = (navigation: any, files: LightPic[]) => navigation.navigate('Main', { screen: 'Create', params: { captured: files.map((f, i) => ({ uri: f.uri, mime: 'image/jpeg', kind: 'image', name: `loopvib-${i + 1}.jpg`, width: f.w, height: f.h })) } }, { pop: true });
async function keep(files: LightPic[]) { for (const [i, f] of files.entries()) { if (Platform.OS === 'web') { const a = document.createElement('a'); a.href = f.uri; a.download = `loopvib-${i + 1}.jpg`; a.click(); } else await require('../lib/gallery').toGallery(f.uri); } }

/** A photo of one's own with its real size, or nothing. */
function usePhoto(show: (m: string, k?: any) => void, first?: LightPic) {
  const [pic, setPic] = useState<LightPic | null>(first ?? null);
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (!m) return; const size = m.width && m.height ? { w: m.width, h: m.height } : await new Promise<{ w: number; h: number }>((ok, no) => Image.getSize(m.uri, (w, h) => ok({ w, h }), no)); setPic({ uri: m.uri, ...size }); } catch (e: any) { show(e?.message ?? $t(K + 'no_photo', 'This photo could not be opened.'), 'err'); } };
  return { pic, pick };
}
const Closed = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} of={of} /></Screen>;

export function PhotoLight({ navigation, route }: any) {
  const on = useSwitch('photoLight'); const { toast, show } = useToast(); const { width } = usePageWindow(); const p0 = route?.params?.photo; const { pic, pick } = usePhoto(show, p0?.uri && p0.w && p0.h ? p0 : undefined);
  const [light, setLight] = useState(PLAIN_LIGHT), [busy, setBusy] = useState(false); const title = $t(K + 'light', 'Light and colour'); useEffect(() => setLight(PLAIN_LIGHT), [pic?.uri]);
  if (!on) return <Closed title={title} of={['photoLight']} />;
  const finish = async (f: (x: LightPic) => unknown) => { if (!pic || busy) return; setBusy(true); try { await f(await bakeLight(pic, light)); } catch (e: any) { show(e?.message ?? $t(K + 'not_made', 'Not made. Please try again.'), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'light_sub', 'Your photo stays on this phone while you change it.')} />
    <Btn small kind={pic ? 'ghost' : undefined} icon="image" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={pic ? $t(K + 'change', 'Change photo') : $t(K + 'choose', 'Choose a photo')} onPress={pick} />
    {pic ? <><Card><LightSliders pic={pic} light={light} onChange={setLight} width={Math.min(width - 64, 480)} onError={m => show(m, 'err')} /></Card>
      <View style={[row, { marginTop: S.md }]}><Btn title={$t(K + 'use', 'Use in a post')} icon="plus" disabled={busy} onPress={() => finish(f => toPost(navigation, [f]))} /><Btn kind="ghost" icon="download" title={$t(K + 'save', 'Save picture')} disabled={busy || isPlain(light)} onPress={() => finish(async f => { await keep([f]); show($t(K + 'saved', 'Saved. Your own photo is unchanged.')); })} /></View></> : null}
  </Screen>{toast}</View>;
}

export function SwipeSplit({ navigation }: any) {
  const on = useSwitch('swipeSplit'); const most = useLimit('maxPhotosPerPost', 10); const { toast, show } = useToast(); const { width } = usePageWindow(); const { pic, pick } = usePhoto(show); const [shape, setShape] = useState<Shape>('4:5'), [n, setN] = useState(3), [made, setMade] = useState<LightPic[]>([]), [busy, setBusy] = useState(false); const job = useRef(0);
  const r = SHAPES[shape], can = SLIDES.filter(x => x <= most), title = $t(K + 'split', 'One picture across slides'); useEffect(() => { if (pic) setN(Math.min(bestSlides(pic.w, pic.h, r), Math.max(2, most))); }, [pic?.uri]);
  const small = !!pic && tooSmall(pic.w, pic.h, n, r);
  const cut = async (x: LightPic, size: { w: number; h: number }) => { const out: LightPic[] = []; for (let i = 0; i < n; i++) out.push(await bakeFrag(x.uri, x.w, x.h, SLIDE_FRAG, slideAt(x.w, x.h, n, r, i), undefined, undefined, size)); return out; };
  useEffect(() => { setMade([]); if (!pic || small) return; const me = ++job.current, full = slideSize(pic.w, pic.h, n, r), k = Math.min(1, 360 / full.h); cut(pic, { w: Math.round(full.w * k), h: Math.round(full.h * k) }).then(m => { if (me === job.current) setMade(m); }, e => { if (me === job.current) show(e?.message ?? $t(K + 'not_made', 'Not made. Please try again.'), 'err'); }); return () => { job.current++; }; }, [pic?.uri, n, shape]);
  if (!on) return <Closed title={title} of={['swipeSplit']} />;
  const finish = async (f: (x: LightPic[]) => unknown) => { if (!pic || busy) return; setBusy(true); try { await f(await cut(pic, slideSize(pic.w, pic.h, n, r))); } catch (e: any) { show(e?.message ?? $t(K + 'not_made', 'Not made. Please try again.'), 'err'); } finally { setBusy(false); } };
  const w = Math.min(width * 0.52, 220);
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(K + 'split_sub', 'A wide photo goes on from slide to slide when people swipe.')} />
    <Btn small kind={pic ? 'ghost' : undefined} icon="image" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={pic ? $t(K + 'change', 'Change photo') : $t(K + 'choose_wide', 'Choose a wide photo')} onPress={pick} />
    {pic ? <><Text style={T.small}>{$t(K + 'how_many', 'How many slides')}</Text><View style={[row, { marginVertical: 8 }]}>{can.map(x => <Chip key={x} label={String(x)} active={x === n} onPress={() => setN(x)} />)}</View>
      <Text style={T.small}>{$t(K + 'shape', 'Shape of each slide')}</Text><View style={[row, { marginVertical: 8 }]}>{(Object.keys(SHAPES) as Shape[]).map(x => <Chip key={x} label={x} active={x === shape} onPress={() => setShape(x)} />)}</View>
      {small ? <Text accessibilityRole="alert" style={[T.body, { marginVertical: S.md }]}>{$t(K + 'too_small', 'This photo is too small for so many slides. Choose fewer slides or a bigger photo.')}</Text>
        : <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 2, paddingVertical: S.md }} accessibilityLabel={$t(K + 'preview', 'Your slides, in order')}>{Array.from({ length: n }, (_, i) => <View key={i} style={{ width: w, height: w / r, backgroundColor: C.line }}>{made[i] ? <Image source={{ uri: made[i].uri }} style={{ width: w, height: w / r }} accessibilityLabel={`${i + 1} / ${n}`} /> : null}<View style={{ position: 'absolute', right: 8, top: 8, backgroundColor: 'rgba(0,0,0,0.6)', borderRadius: 10, paddingHorizontal: vsp(8), paddingVertical: vsp(2) }}><Text style={{ color: '#fff', fontSize: vfs(12) }}>{i + 1}/{n}</Text></View></View>)}</ScrollView>}
      <View style={row}><Btn title={$t(K + 'use', 'Use in a post')} icon="plus" disabled={busy || small} onPress={() => finish(f => toPost(navigation, f))} /><Btn kind="ghost" icon="download" title={$t(K + 'save_all', 'Save all slides')} disabled={busy || small} onPress={() => finish(async f => { await keep(f); show($t(K + 'saved', 'Saved. Your own photo is unchanged.')); })} /></View></> : null}
  </Screen>{toast}</View>;
}

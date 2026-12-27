// Magic Edit where the words go into the photo itself (features.magicEdit, OFF): a Hush photo before it is sent, and an ad picture. One photo, the Magic
// tools, and the same text editor as Create; finish() has the server put the words in and answers with the new file or files.
import React, { useEffect, useState } from 'react';
import { Image, Text, View, useWindowDimensions } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { uploadMedia } from '../lib/uploads';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { CanvasText } from './CanvasText';
import { LayerEditor } from './LayerEditor';
import { LightSliders, bakeLight, type LightPic } from './LightSliders';
import { PLAIN_LIGHT, isPlain } from '../lib/photoLight';
import { MagicScreen } from './MagicEdit';
import { layerBody, MAX_DROP, type Layer } from '../lib/layers';
import { fitIn, loadTools, priceOf, rupees, toolsFor, type Made, type Tools } from '../lib/magicEdit';
import type { Use } from '../lib/textFonts';

export type EditPhoto = { uri: string; name: string; mime: string; url?: string; width?: number; height?: number };
type More = { sizes?: string[]; fill?: 'blur' | 'crop' | 'colour'; title?: string };

/** The tools open here, or null (switched off, offline, or not known yet). */
export function useMagicTools(use: Use): Tools | null {
  const on = useSwitch('magicEdit'); const [tools, setTools] = useState<Tools | null>(null);
  useEffect(() => { if (!on || !online()) { setTools(null); return; } let live = true; loadTools(use).then(t => live && setTools(t)).catch(() => live && setTools(null)); return () => { live = false; }; }, [on, use]);
  return tools;
}

/** The photo being worked on, what was put on it, and the request that makes it one picture. */
export function usePhotoEdit(photo: EditPhoto | null, use: Use) {
  const [now, setNow] = useState<EditPhoto | null>(photo); const [layers, setLayers] = useState<Layer[]>([]);
  useEffect(() => { setNow(photo); setLayers([]); }, [photo?.uri]);
  const url = async () => { if (now!.url) return now!.url; const u = (await uploadMedia(now!.uri, now!.mime, now!.name)).url; setNow(n => n && { ...n, url: u }); return u; };
  /** What the words cost now: null = nothing, or the sentence to agree to. Throws when today's count is used up and more can't be bought. */
  const cost = async (n: number, sized: boolean): Promise<{ pay: number; text: string } | null> => {
    const p = await priceOf(sized ? 'sizes' : 'fonts', n, use); if (!p.over) return null;
    if (p.price == null) throw new Error($t('app.components.MagicEdit.used_up', "You've used today's edits. You get more tomorrow."));
    return p.price ? { pay: p.price, text: `${$t('app.components.MagicEdit.costs', "You've used today's edits. This one costs")} ${rupees(p.price)} ${$t('app.components.MagicEdit.from_credits', 'from your service credits. A failed edit is not charged.')}` } : null;
  };
  const bake = async (from: string, pay: number, more: More = {}) => (await call<{ items: Made[] }>('POST', '/media/magic-edit/bake', { url: from, use, pay, layers: layers.map(layerBody), ...more }, 120000)).items;
  return { now, setNow, layers, setLayers, url, cost, bake, changed: !!now && now.uri !== photo?.uri };
}

export function PhotoEdit({ edit, tools, use, onError, over }: { edit: ReturnType<typeof usePhotoEdit>; tools: Tools | null; use: Use; onError: (m: string) => void; /** drawn over the photo */ over?: React.ReactNode }) {
  const { now, setNow, layers, setLayers } = edit; const win = useWindowDimensions(); const [open, setOpen] = useState(false); const [ar, setAr] = useState(1);
  const lightOn = useSwitch('photoLight'); const [pic, setPic] = useState<LightPic | null>(null), [light, setLight] = useState(PLAIN_LIGHT), [busy, setBusy] = useState(false);      // Light and colour, on this phone
  const openLight = () => Image.getSize(now!.uri, (w, h) => { setLight(PLAIN_LIGHT); setPic({ uri: now!.uri, w, h }); }, () => onError($t('app.components.Light.bad', 'This photo could not be changed.')));
  const useLight = () => { setBusy(true); bakeLight(pic!, light).then(f => { if (!isPlain(light)) setNow({ uri: f.uri, name: 'light.jpg', mime: 'image/jpeg', width: f.w, height: f.h }); setPic(null); }).catch(e => onError(e?.message ?? $t('app.components.Light.bad', 'This photo could not be changed.'))).finally(() => setBusy(false)); };
  useEffect(() => { if (!now) return; let live = true; Image.getSize(now.uri, (w, h) => { if (live && w && h) setAr(w / h); }, () => {}); return () => { live = false; }; }, [now?.uri]);
  if (!now) return null;
  if (pic) return <View><LightSliders pic={pic} light={light} onChange={setLight} width={Math.min(win.width - 2 * S.lg, 480)} onError={onError} /><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}><Btn small title={$t('app.components.Light.done', 'Done')} disabled={busy} onPress={useLight} /><Btn small kind="ghost" title={$t('app.components.Light.cancel', 'Cancel')} disabled={busy} onPress={() => setPic(null)} /></View></View>;
  const { w, h } = fitIn(Math.min(win.width - 2 * S.lg, 520), win.height * 0.42, ar);
  return <View>
    <View style={{ width: w, height: h, alignSelf: 'center', borderRadius: 12, overflow: 'hidden', backgroundColor: C.night, marginTop: S.md }}>
      <Image source={{ uri: now.uri }} style={{ width: w, height: h }} resizeMode="cover" accessibilityLabel={$t('app.chat.MarkupSheet.photo', 'The photo you picked')} /><CanvasText stickers={layers} base={w * 0.072} play={false} />{over}</View>
    {toolsFor(tools, false).length ? <View style={{ flexDirection: 'row', marginTop: S.sm }}><Btn small kind="ghost" icon="wand" title={$t('app.components.MagicEdit.magic', 'Magic')} onPress={() => setOpen(true)} /></View> : null}
    {lightOn ? <Btn small kind="ghost" icon="bulb" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t('app.components.Light.title', 'Light and colour')} onPress={openLight} /> : null}
    {tools?.tools.fonts?.ready ? <LayerEditor use={use} still list={layers} onChange={setLayers} max={MAX_DROP} teenPublic={false} onError={onError} /> : null}
    {open && tools ? <MagicScreen file={{ ...now, kind: 'image' }} tools={tools} use={use} onClose={() => setOpen(false)} onUse={f => { setNow({ uri: f.uri, url: f.url, name: 'magic.jpg', mime: 'image/jpeg', width: f.width, height: f.height }); setOpen(false); }} /> : null}
  </View>;
}

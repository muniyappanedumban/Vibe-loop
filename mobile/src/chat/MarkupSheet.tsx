// L1706: draw on a photo before sending it in a chat (features.chatMarkup, OFF). The R187 drawing box (DrawPad) lies over the whole
// photo; "Send with drawing" uploads the photo, the server burns the strokes in (POST /media/markup, the export renderer) and the
// copy comes back as a local file, so the chat's usual send, offline queue and progress stay the same. "Send as is" skips it.
import { madeFrom } from '../lib/mineMark';
import React, { useMemo, useState } from 'react';
import { ActivityIndicator, Image, Platform, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { MoModal } from '../lib/motion';
import { PAGE_COL, PAGE_MAX } from '../lib/sheetRoom';
import { CanvasArt } from '../components/CanvasArt';
import { t as $t, useFeature } from '../lib/config';
import { BinSpot, TouchBar, TouchLayers } from '../components/TouchLayers';
import { ScrollHostCtx } from '../components/ScrollHost';
import { HINT, frame, toLayers } from '../lib/touchLayers';
import { MAX_DROP, type Layer } from '../lib/layers';
import type { EdLayer } from '../lib/layerDoc';
import { call, useSession } from '../lib/api';
import { DrawPad, type DrawStroke } from '../components/DrawPad';
import { Btn } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { PhotoEdit, useMagicTools, usePhotoEdit } from '../components/PhotoEdit';

export type PickedPhoto = { uri: string; name: string; mime: string; size?: number };

/** DrawPad strokes as the server takes them (widths are px of a 360-wide box, as DrawPad's own preview reads them). */
export const toMarkup = (s: DrawStroke[]) => s.map(x => ({ tool: x.tool ?? 'pen', color: x.color, width: Math.min(0.2, x.width / 360), opacity: x.opacity ?? 1, points: x.pts }));

/** CALLS_15DEC #12 (features.chatPhotoLayers, OFF): our own drawn stickers (CanvasArt); the server draws the same pictures (assets/stickers/art-*.png). */
export const ARTS = ['chai', 'diya', 'kolam', 'lotus', 'marigold', 'kite', 'parrot', 'elephant', 'sun', 'star', 'rain', 'holi'];
export async function fetchCopy(url: string): Promise<PickedPhoto> {
  const { apiUrl, token } = useSession.getState(); const headers = { authorization: `Bearer ${token}` };
  const name = `drawn-${Date.now()}.jpg`;
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + url, { headers }); if (!r.ok) throw new Error($t('app.chat.MarkupSheet.failed', 'The drawing could not be added. Try again.'));
    const b = await r.blob(); return { uri: madeFrom(URL.createObjectURL(b), url), name, mime: 'image/jpeg', size: b.size };
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + url, new Directory(Paths.cache), { headers });
  return { uri: madeFrom(f.uri, url), name, mime: 'image/jpeg', size: f.size ?? undefined };
}

/** Resolves with the photo to send (drawn on, or as it was), or null when the person cancels. */
export function MarkupSheet({ photo, onDone, draw = true, magic = false }: { photo: PickedPhoto | null; onDone: (p: PickedPhoto | null) => void; draw?: boolean; /** Magic Edit and words on the photo (features.magicEdit, OFF) */ magic?: boolean }) {
  const all = useMagicTools('chat'); const tools = magic ? all : null; const edit = usePhotoEdit(photo, 'chat'); const [ask, setAsk] = useState<{ pay: number; text: string } | null>(null);
  const handOn = useFeature('chatPhotoLayers') && draw && !magic; const [hand, setHand] = useState<Layer[]>([]); const [hAt, setHAt] = useState(-1); const [hEdit, setHEdit] = useState(false);
  const [bin, setBin] = useState<boolean | null>(null); const [hold, setHold] = useState(false); const [ratio, setRatio] = useState(1); const win = useWindowDimensions();
  const host = useMemo(() => ({ reveal: () => {}, hold: setHold }), []); const fit = useState<{ current: (l: EdLayer) => EdLayer }>(() => ({ current: l => l }))[0];
  React.useEffect(() => { if (!photo || !handOn) return; let live = true; Image.getSize(photo.uri, (w, h) => { if (live && w && h) setRatio(w / h); }, () => {}); return () => { live = false; }; }, [photo?.uri, handOn]);
  const box = frame(ratio, Math.min(win.width, PAGE_MAX) - 2 * S.lg); const hands = toLayers(hand);
  const addHand = (l: Partial<Layer>) => { if (hand.length >= MAX_DROP) return; const n = { id: `h${Date.now()}`, x: 0.5, y: 0.5, scale: l.kind === 'art' ? 2 : 1, ...l } as unknown as Layer; setHand(h => [...h, n]); setHAt(hand.length); setHEdit(l.kind === 'text'); };
  const ins = useSafeAreaInsets(); const [strokes, setStrokes] = useState<DrawStroke[]>([]); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  if (!photo) return null;
  const close = (p: PickedPhoto | null) => { setStrokes([]); setHand([]); setHAt(-1); setHEdit(false); setAsk(null); setErr(''); setBusy(false); onDone(p); };
  const words = edit.layers.length > 0;
  const send = async (pay = 0) => {
    if (!strokes.length && !words && !edit.changed && !hands.length) return close(photo);
    setBusy(true); setErr('');
    try {
      if (words && !pay) { const c = await edit.cost(1, false); if (c) { setAsk(c); setBusy(false); return; } }
      let url = await edit.url();
      if (strokes.length || hands.length) url = (await call<{ url: string }>('POST', '/media/markup', { url, strokes: toMarkup(strokes), ...(hands.length ? { layers: hands } : {}) }, 60000)).url;
      if (words) url = (await edit.bake(url, pay))[0].url;
      close(await fetchCopy(url));
    } catch (e: any) { setErr(e?.message || $t('app.chat.MarkupSheet.failed', 'The drawing could not be added. Try again.')); setBusy(false); }
  };
  return <MoModal typed visible animationType="slide" onRequestClose={() => close(null)}><View style={{ flex: 1, backgroundColor: C.bg }}>
    <ScrollHostCtx.Provider value={host}><ScrollView keyboardShouldPersistTaps="handled" scrollEnabled={!hold} style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={{ ...PAGE_COL, padding: S.lg, paddingTop: S.xl + ins.top }}>
      <Text style={T.h2}>{magic ? $t('app.chat.MarkupSheet.title_edit', 'Edit the photo') : $t('app.chat.MarkupSheet.title', 'Draw on the photo')}</Text>
      {tools ? <PhotoEdit edit={edit} tools={tools} use="chat" onError={setErr} /> : handOn ? <View style={{ marginTop: S.md, alignSelf: 'center' }}>
        <View style={{ width: box.w, height: box.h, borderRadius: 12, overflow: 'hidden', backgroundColor: C.night }}>
          <Image source={{ uri: photo.uri }} style={{ width: box.w, height: box.h }} resizeMode="cover" accessibilityLabel={$t('app.chat.MarkupSheet.photo', 'The photo you picked')} />
          <TouchLayers list={hand} onChange={setHand} w={box.w} h={box.h} at={hAt} setAt={i => { setHAt(i); setHEdit(false); }} onUndo={() => setHand(h => h.slice(0, -1))} onBin={setBin} fit={fit} locked={[]} onEdit={() => setHEdit(true)} onSize={l => setHand(h => h.map(x => ((x as any).id === (l as any).id ? (l as unknown as Layer) : x)))} />
        </View><BinSpot over={bin} w={box.w} h={box.h} />
        <TouchBar list={hand} onChange={setHand} at={hAt} setAt={setHAt} onAddText={() => addHand({ kind: 'text', value: $t('app.screens.Studio.your_text', 'Your text') + HINT, color: '#FFFFFF', outline: true })} editing={hEdit} setEditing={setHEdit} locked={[]} fit={fit} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }} accessibilityLabel={$t('app.chat.MarkupSheet.stickers', 'Stickers')}>
          {ARTS.map(a => <Pressable key={a} onPress={() => addHand({ kind: 'art', value: a })} accessibilityRole="button" accessibilityLabel={$t('app.chat.MarkupSheet.add_sticker', 'Add {e}').replace('{e}', a)} style={{ width: 52, height: 52, alignItems: 'center', justifyContent: 'center', borderRadius: 14, backgroundColor: C.surface }}><CanvasArt art={a} size={40} /></Pressable>)}
        </View>
      </View> : <Image source={{ uri: photo.uri }} style={{ width: '100%', height: 220, borderRadius: 12, marginTop: S.md }} resizeMode="contain" accessibilityLabel={$t('app.chat.MarkupSheet.photo', 'The photo you picked')} />}
      {draw ? <DrawPad strokes={strokes} onChange={setStrokes} /> : null}
      {tools ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.chat.MarkupSheet.magic_private', 'Magic tools and words are added by our own server. Encrypted chats don’t have them.')}</Text> : null}
    </ScrollView></ScrollHostCtx.Provider>
    {/* Always in sight: at the end of the page it was three screens down, behind the drawing box (APK 219). */}
    <View style={{ backgroundColor: C.bg, paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.md + ins.bottom }}>
      {ask ? <Text style={[T.body, { marginTop: S.sm }]}>{ask.text}</Text> : null}
      {err ? <Text style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {busy ? <ActivityIndicator /> : <Btn title={ask ? $t('app.components.MagicEdit.pay', 'Pay and continue') : words || edit.changed || hands.length ? $t('app.chat.MarkupSheet.send_edited', 'Send edited photo') : strokes.length ? $t('app.chat.MarkupSheet.send_drawn', 'Send with drawing') : $t('app.chat.MarkupSheet.send_plain', 'Send as is')} onPress={() => send(ask?.pay ?? 0)} />}
        <Btn kind="ghost" title={$t('app.chat.MarkupSheet.cancel', 'Cancel')} disabled={busy} onPress={() => close(null)} />
      </View>
    </View>
  </View></MoModal>;
}

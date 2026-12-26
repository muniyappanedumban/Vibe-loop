// Saving a finished picture from a maker (Photo Maker, My Style): counted once, the price shown before anything is paid, then a picture, a PDF or a new post.
import { t as $t } from './config';
import React, { useRef, useState } from 'react';
import { Platform, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn } from '../components/UI';
import { call } from './api';
import { savePng, saveFile } from './savePng';
import { MakerStatus, MakerTool, PriceAsk, askFrom, askLine, canPay, newIdem } from './maker';
import { rupeeText } from './applyFee';
import { madeFrom } from './mineMark';
import type { SheetRef } from '../components/DesignSheet';

const K = 'app.lib.makerSave.'; export type SaveAs = 'png' | 'pdf' | 'post' | 'video';
type In = { /** Creative Studio: the camera move of the photo video */ move?: () => string; tool: MakerTool; pdfKind: string; file: () => string; px: { width: number; height: number }; sheet: React.RefObject<SheetRef | null>; navigation: any; show: (m: string, kind?: any) => void; onStatus: (s: MakerStatus) => void;
  /** the maker's own way to save (ad pictures: several sizes, the moving one); true when it has done it. It runs after the count, so a retry costs nothing. */ own?: (as: SaveAs) => Promise<boolean>; /** the photos in it: with the own avatar in one, the post says so */ from?: () => (string | null | undefined)[] };
export function useMakerSave({ tool, pdfKind, file, px, sheet, navigation, show, onStatus, own, move, from }: In) {
  const [busy, setBusy] = useState<'' | SaveAs>(''); const [ask, setAsk] = useState<PriceAsk | null>(null); const [counted, setCounted] = useState(false); const idem = useRef(newIdem()); const want = useRef<SaveAs>('png');
  /** Another photo: the next save counts again. */
  const reset = () => { setCounted(false); idem.current = newIdem(); setAsk(null); };
  const save = async (as: SaveAs, payPaise?: number) => { if (busy) return; want.current = as; setBusy(as);
    try {
      if (!counted) { onStatus(await call<MakerStatus>('POST', '/maker/use', { tool, idem: idem.current, ...(payPaise ? { payPaise } : {}) })); setCounted(true); setAsk(null); }
      if (own && await own(as)) return;
      const png = (await sheet.current!.png(px.width, px.height)).replace(/\s/g, '').replace(/^data:image\/png;base64,/, '');
      if (as === 'png') { if (await savePng(png, file())) show($t(K + 'saved', 'Picture saved')); return; }
      if (as === 'video') { const v = await call<{ mp4: string; seconds: number }>('POST', '/maker/photo/video', { png, ...(move ? { move: move() } : {}) }, 100000); if (await saveFile(v.mp4, file(), 'mp4', 'video/mp4')) show($t(K + 'saved_video', 'Video saved: {n} seconds, no sound').replace('{n}', String(v.seconds))); return; }
      if (as === 'pdf') { const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind: pdfKind, png }, 30000); if (await saveFile(r.pdf, file(), 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved')); return; }
      let uri = `data:image/png;base64,${png}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `${file()}-${Date.now()}.png`); await f.write(png, { encoding: 'base64' }); uri = f.uri; } madeFrom(uri, ...(from?.() ?? []));
      navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, mime: 'image/png', kind: 'image', name: `${file()}.png`, ...px }] } }, { pop: true });      // pop: back to the same Main, not a second one on top
    } catch (e: any) { const price = askFrom(e?.status, e?.body); if (price) setAsk(price); else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); } else show(e?.message ?? 'Not saved. Please try again.', 'err'); }
    finally { setBusy(''); } };
  const price = ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite"><Text style={T.body}>{askLine(ask)}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{canPay(ask) ? <Btn small title={`${$t(K + 'pay', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={!!busy} onPress={() => save(want.current, ask.paise)} /> : null}<Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => setAsk(null)} /></View></View> : null;
  return { busy, ask, counted, save, reset, price };
}

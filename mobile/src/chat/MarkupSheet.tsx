// L1706: draw on a photo before sending it in a chat (features.chatMarkup, OFF). The R187 drawing box (DrawPad) lies over the whole
// photo; "Send with drawing" uploads the photo, the server burns the strokes in (POST /media/markup, the export renderer) and the
// copy comes back as a local file, so the chat's usual send, offline queue and progress stay the same. "Send as is" skips it.
import React, { useState } from 'react';
import { ActivityIndicator, Image, Platform, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { MoModal } from '../lib/motion';
import { t as $t } from '../lib/config';
import { call, useSession } from '../lib/api';
import { DrawPad, type DrawStroke } from '../components/DrawPad';
import { Btn } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { PhotoEdit, useMagicTools, usePhotoEdit } from '../components/PhotoEdit';

export type PickedPhoto = { uri: string; name: string; mime: string; size?: number };

/** DrawPad strokes as the server takes them (widths are px of a 360-wide box, as DrawPad's own preview reads them). */
export const toMarkup = (s: DrawStroke[]) => s.map(x => ({ tool: x.tool ?? 'pen', color: x.color, width: Math.min(0.2, x.width / 360), opacity: x.opacity ?? 1, points: x.pts }));

async function fetchCopy(url: string): Promise<PickedPhoto> {
  const { apiUrl, token } = useSession.getState(); const headers = { authorization: `Bearer ${token}` };
  const name = `drawn-${Date.now()}.jpg`;
  if (Platform.OS === 'web') {
    const r = await fetch(apiUrl + url, { headers }); if (!r.ok) throw new Error($t('app.chat.MarkupSheet.failed', 'The drawing could not be added. Try again.'));
    const b = await r.blob(); return { uri: URL.createObjectURL(b), name, mime: 'image/jpeg', size: b.size };
  }
  const { File, Directory, Paths } = require('expo-file-system');
  const f = await File.downloadFileAsync(apiUrl + url, new Directory(Paths.cache), { headers });
  return { uri: f.uri, name, mime: 'image/jpeg', size: f.size ?? undefined };
}

/** Resolves with the photo to send (drawn on, or as it was), or null when the person cancels. */
export function MarkupSheet({ photo, onDone, draw = true, magic = false }: { photo: PickedPhoto | null; onDone: (p: PickedPhoto | null) => void; draw?: boolean; /** Magic Edit and words on the photo (features.magicEdit, OFF) */ magic?: boolean }) {
  const all = useMagicTools('chat'); const tools = magic ? all : null; const edit = usePhotoEdit(photo, 'chat'); const [ask, setAsk] = useState<{ pay: number; text: string } | null>(null);
  const ins = useSafeAreaInsets(); const [strokes, setStrokes] = useState<DrawStroke[]>([]); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  if (!photo) return null;
  const close = (p: PickedPhoto | null) => { setStrokes([]); setAsk(null); setErr(''); setBusy(false); onDone(p); };
  const words = edit.layers.length > 0;
  const send = async (pay = 0) => {
    if (!strokes.length && !words && !edit.changed) return close(photo);
    setBusy(true); setErr('');
    try {
      if (words && !pay) { const c = await edit.cost(1, false); if (c) { setAsk(c); setBusy(false); return; } }
      let url = await edit.url();
      if (strokes.length) url = (await call<{ url: string }>('POST', '/media/markup', { url, strokes: toMarkup(strokes) }, 60000)).url;
      if (words) url = (await edit.bake(url, pay))[0].url;
      close(await fetchCopy(url));
    } catch (e: any) { setErr(e?.message || $t('app.chat.MarkupSheet.failed', 'The drawing could not be added. Try again.')); setBusy(false); }
  };
  return <MoModal visible animationType="slide" onRequestClose={() => close(null)}><View style={{ flex: 1, backgroundColor: C.bg }}>
    <ScrollView style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={{ padding: S.lg, paddingTop: S.xl + ins.top }}>
      <Text style={T.h2}>{magic ? $t('app.chat.MarkupSheet.title_edit', 'Edit the photo') : $t('app.chat.MarkupSheet.title', 'Draw on the photo')}</Text>
      {tools ? <PhotoEdit edit={edit} tools={tools} use="chat" onError={setErr} /> : <Image source={{ uri: photo.uri }} style={{ width: '100%', height: 220, borderRadius: 12, marginTop: S.md }} resizeMode="contain" accessibilityLabel={$t('app.chat.MarkupSheet.photo', 'The photo you picked')} />}
      {draw ? <DrawPad strokes={strokes} onChange={setStrokes} /> : null}
      {tools ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.chat.MarkupSheet.magic_private', 'Magic tools and words are added by our own server. Encrypted chats don’t have them.')}</Text> : null}
    </ScrollView>
    {/* Always in sight: at the end of the page it was three screens down, behind the drawing box (APK 219). */}
    <View style={{ backgroundColor: C.bg, paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.md + ins.bottom }}>
      {ask ? <Text style={[T.body, { marginTop: S.sm }]}>{ask.text}</Text> : null}
      {err ? <Text style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}>
        {busy ? <ActivityIndicator /> : <Btn title={ask ? $t('app.components.MagicEdit.pay', 'Pay and continue') : words || edit.changed ? $t('app.chat.MarkupSheet.send_edited', 'Send edited photo') : strokes.length ? $t('app.chat.MarkupSheet.send_drawn', 'Send with drawing') : $t('app.chat.MarkupSheet.send_plain', 'Send as is')} onPress={() => send(ask?.pay ?? 0)} />}
        <Btn kind="ghost" title={$t('app.chat.MarkupSheet.cancel', 'Cancel')} disabled={busy} onPress={() => close(null)} />
      </View>
    </View>
  </View></MoModal>;
}

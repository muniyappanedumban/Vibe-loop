// Owner 12 Dec (e): send text, a photo or a video between your own signed-in devices (Android, iPhone, and the web app on a
// Mac or Windows computer). It goes through our server only (POST /me/handoff); another device takes it once
// (POST /me/handoff/take) and it is deleted, or it's gone after 10 minutes. features.deviceHandoff (OFF).
import React, { useCallback, useEffect, useState } from 'react';
import { Image, Linking, Platform, Text, View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import * as ImagePicker from 'expo-image-picker';
import { t as $t } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { onEvent } from '../lib/realtime';
import { uploadMedia } from '../lib/uploads';
import { Btn, Card, Field, Header, Screen, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';

type Item = { id: string; at: number; from?: string; text?: string; mediaUrl?: string; kind?: string; name?: string };
const abs = (u: string) => (u.startsWith('/') ? useSession.getState().apiUrl + u : u);

export function SendToDevices() {
  const { show, toast } = useToast();
  const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [got, setGot] = useState<Item[]>([]);
  const take = useCallback(() => { if (online()) call<{ items: Item[] }>('POST', '/me/handoff/take').then(r => { if (r.items?.length) setGot(g => [...r.items, ...g].slice(0, 40)); }).catch(() => {}); }, []);
  useEffect(() => { take(); const off = onEvent('handoff', take); return () => { off(); }; }, [take]);
  const send = async (body: Record<string, string>) => {
    setBusy(true);
    try { await call('POST', '/me/handoff', body); show($t('app.screens.SendToDevices.sent', 'Sent to your other devices')); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const sendText = async () => { const t = text.trim(); if (!t) return; await send({ text: t }); setText(''); };
  const paste = async () => { const s = await Clipboard.getStringAsync().catch(() => ''); if (s) setText(s.slice(0, 5000)); };
  const sendFile = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images', 'videos'], quality: 1 }); if (r.canceled) return;
    const a = r.assets[0]; setBusy(true);
    try { const up = await uploadMedia(a.uri, a.mimeType ?? (a.type === 'video' ? 'video/mp4' : 'image/jpeg'), a.fileName ?? 'file'); await send({ mediaUrl: up.url, name: a.fileName ?? '' }); }
    catch (e: any) { show(e.message, 'err'); setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.SendToDevices.title', 'Send to my devices')} sub={$t('app.screens.SendToDevices.sub', 'Your phone, iPhone and computer, signed in to this account')} />
      <Field label={$t('app.screens.SendToDevices.text', 'Text or a link')} value={text} onChangeText={setText} multiline maxLength={5000} />
      <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
        <Btn small kind="ghost" title={$t('app.screens.SendToDevices.paste', 'Paste')} icon="copy" onPress={paste} />
        <Btn small title={$t('app.screens.SendToDevices.send', 'Send')} icon="send" disabled={busy || !text.trim()} onPress={sendText} />
        <Btn small kind="ghost" title={$t('app.screens.SendToDevices.photo', 'Send a photo or video')} icon="image" disabled={busy} onPress={sendFile} />
      </View>
      <Text style={[T.small, { marginVertical: S.md }]}>{$t('app.screens.SendToDevices.note', 'Delivered through LoopVib only. Deleted as soon as another device gets it, or after 10 minutes.')}</Text>
      {got.map(x => (
        <Card key={x.id} style={{ marginBottom: S.sm }}>
          {x.text ? <Text selectable style={T.body}>{x.text}</Text> : null}
          {x.mediaUrl && x.kind === 'image' ? <Image source={{ uri: abs(x.mediaUrl) }} style={{ width: '100%', height: 180, borderRadius: 12 }} resizeMode="contain" /> : null}
          {x.mediaUrl && x.kind !== 'image' ? <Text style={T.small}>{x.name || $t('app.screens.SendToDevices.video', 'A video')}</Text> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
            {x.text ? <Btn small kind="ghost" title={$t('app.screens.SendToDevices.copy', 'Copy')} icon="copy" onPress={() => Clipboard.setStringAsync(x.text!).then(() => show($t('app.screens.SendToDevices.copied', 'Copied')))} /> : null}
            {x.mediaUrl && Platform.OS === 'web' ? <Btn small kind="ghost" title={$t('app.screens.SendToDevices.download', 'Download')} icon="download" onPress={() => Linking.openURL(abs(x.mediaUrl!))} /> : null}
          </View>
        </Card>
      ))}
    </Screen>{toast}</View>
  );
}

// vlq #372 Blink rich replies (features.blinkRichReplies, OFF): photo/video, file, voice note, GIF/meme and quick templates
// sent to the author's Hush DM via POST /sparks/{id}/reply — the server runs the same checks as any chat message
// (owner, size, type, length, privacy/blocks). Reuses the chat pieces: pickMedia, DocumentPicker, the voice recorder, GifPicker.
import React, { useState } from 'react';
import { View, Text, Pressable, ScrollView, ActivityIndicator } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { ChatIcon } from './ChatIcon';
import { GifPicker } from './GifPicker';
import { useVoiceRecorder } from './VoiceNote';
import { call } from '../lib/api';
import { dmWith, mayGoPlain } from './sealGate'; import { useChat } from './useChat';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { t as $t, useFeature } from '../lib/config';
import { CanvasArt } from '../components/CanvasArt';

/** Same keys as backend routes_v6.TEMPLATES (the server owns the final text). */
/** CALLS_15DEC #15 (features.blinkQuickReplies, OFF): the same lists as routes_v6.QUICK_EMOJI and assets/stickers/art-*.png. */
const QUICK = ['😍', '😂', '😮', '😢', '👏', '🔥', '🎉', '❤'];
const ARTS = ['chai', 'diya', 'kolam', 'lotus', 'marigold', 'kite', 'parrot', 'elephant', 'sun', 'star'];
const TEMPLATES: [string, string][] = [['love_this', 'Love this! 😍'], ['where', 'Where is this? 📍'], ['same', 'Same here 🙌'], ['congrats', 'Congrats! 🎉'], ['lol', 'Haha 😂'], ['need_this', 'I need this 🔥']];

export function BlinkReplyBar({ id, to, text, glow, onSent, onBusy }: { glow?: boolean; id: string; to: string; text: string; onSent: (m: string) => void; onBusy?: (b: boolean) => void }) {
  const quickOn = useFeature('blinkQuickReplies'); const [arts, setArts] = useState(false);
  const gifsOn = useFeature('gifLibrary'); const [busy, setBusy] = useState(false); const [gif, setGif] = useState(false); const [tpl, setTpl] = useState(false);
  const send = async (make: any, label: string, told = false) => {   // a function is run after the question, so nothing is uploaded before the answer
    setBusy(true); onBusy?.(true);
    try { if (!told) await may(); const body = typeof make === 'function' ? await make() : make; const r = await call<any>('POST', `/sparks/${id}/reply`, { text: text.trim(), ...(glow ? { module: 'glow' } : {}), ...body }); onSent(glow && r?.conv?.module === 'glow' ? `${label} sent` : `${label} sent to Hush`); }
    catch (e: any) { onSent(e?.message ?? 'Could not send'); } finally { setBusy(false); onBusy?.(false); }
  };
  const may = () => mayGoPlain(dmWith(useChat.getState().convs, to), 'share');
  const up = async (uri: string, mime: string, name: string) => (await uploadMedia(uri, mime, name)).url;
  const media = async () => { const m = await pickMedia('gallery', 'all'); if (!m) return; send(async () => ({ kind: 'file', attachment: { url: await up(m.uri, m.mime, m.name) } }), m.kind === 'video' ? 'Video' : 'Photo'); };
  const file = async () => { const r = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true }); const a = r.assets?.[0]; if (r.canceled || !a) return;
    send(async () => ({ kind: 'file', attachment: { url: await up(a.uri, a.mimeType ?? 'application/octet-stream', a.name) } }), 'File'); };
  const voice = useVoiceRecorder(async f => send(async () => ({ kind: 'voice', durationSec: f.durationSec, attachment: { url: await up(f.uri, 'audio/m4a', `voice-${Date.now()}.m4a`) } }), 'Voice note', true), m => onSent(m));
  const btn = (icon: any, label: string, onPress: () => void, on = false) => <Pressable onPress={onPress} disabled={busy} accessibilityRole="button" accessibilityLabel={label}
    style={{ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: on ? '#fff' : 'rgba(255,255,255,.18)' }}><ChatIcon name={icon} size={19} color={on ? '#0B1F24' : '#fff'} /></Pressable>;
  return <View style={{ marginBottom: 8 }}>
    {quickOn ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, marginBottom: 8 }}>
      {QUICK.map(e => <Pressable key={e} disabled={busy} onPress={() => send({ emoji: e }, 'Reply')} accessibilityRole="button" accessibilityLabel={$t('app.chat.BlinkReplyBar.send_emoji', 'Send {e}').replace('{e}', e)}
        style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.18)' }}><Text style={{ fontSize: 24 }}>{e}</Text></Pressable>)}
      <Pressable onPress={() => setArts(!arts)} accessibilityRole="button" accessibilityLabel={$t('app.chat.BlinkReplyBar.stickers', 'Stickers')} style={{ height: 44, paddingHorizontal: 14, borderRadius: 22, justifyContent: 'center', backgroundColor: arts ? '#fff' : 'rgba(255,255,255,.18)' }}>
        <Text style={{ color: arts ? '#0B1F24' : '#fff', fontWeight: '700' }}>{$t('app.chat.BlinkReplyBar.stickers', 'Stickers')}</Text></Pressable>
    </ScrollView> : null}
    {quickOn && arts ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, marginBottom: 8 }}>
      {ARTS.map(a => <Pressable key={a} disabled={busy} onPress={() => { setArts(false); send({ sticker: a }, 'Sticker'); }} accessibilityRole="button" accessibilityLabel={$t('app.chat.BlinkReplyBar.send_sticker', 'Send the {a} sticker').replace('{a}', a)}
        style={{ width: 56, height: 56, borderRadius: 14, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.18)' }}><CanvasArt art={a} size={44} /></Pressable>)}
    </ScrollView> : null}
    {tpl ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, marginBottom: 8 }}>{TEMPLATES.map(([k, l]) =>
      <Pressable accessibilityRole="button" key={k} onPress={() => { setTpl(false); send({ kind: 'text', template: k }, 'Reply'); }} style={{ paddingHorizontal: 12, paddingVertical: 8, borderRadius: 16, backgroundColor: 'rgba(255,255,255,.2)' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{l}</Text></Pressable>)}</ScrollView> : null}
    <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
      {btn('camera', 'Photo or video', media)}{btn('clip', 'File', file)}
      {btn('mic', voice.on ? 'Stop and send voice note' : 'Record a voice note', () => (voice.on ? voice.stop(true) : (onBusy?.(true), may().then(() => voice.start()).catch(e => { onBusy?.(false); onSent(e.message); }))), voice.on)}
      {gifsOn ? btn('spark', 'GIF or meme', () => setGif(true)) : null}{btn('wave', 'Quick replies', () => setTpl(!tpl), tpl)}
      {busy ? <ActivityIndicator color="#fff" /> : null}
    </View>
    {gif ? <View style={{ position: 'absolute', bottom: 48, left: 0, right: 0, maxHeight: 360, backgroundColor: '#fff', borderRadius: 16, overflow: 'hidden' }}>
      <GifPicker onClose={() => setGif(false)} onPick={url => { setGif(false); send({ kind: 'file', attachment: { url } }, 'GIF'); }} /></View> : null}
  </View>;
}

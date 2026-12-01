// Small per-message helpers for Hush bubbles (curated 046/074, 087, 077). Each one is opt-in per tap and says plainly
// what leaves the phone.
import React, { useState } from 'react';
import { Text, Pressable, Alert, Linking, View, Platform } from 'react-native';
import { CC } from './theme';
import { call, useSession } from '../lib/api';
import { useConfig } from '../lib/config';

const tone = (me: boolean) => (me ? 'rgba(255,255,255,.85)' : CC.teal);

/** 046/074: text of a voice note, made on our own server (whisper) when someone in the chat taps it. */
export function VoiceTranscript({ msgId, me }: { msgId: string; me: boolean }) {
  const on = useConfig(s => s.cfg.features?.voiceTranscripts === true);
  const [t, setT] = useState<{ text: string; confidence: number | null } | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  if (t) return <View style={{ marginTop: 6 }}><Text style={{ color: me ? '#fff' : CC.ink }}>{t.text || '(no speech found)'}</Text>
    <Text style={{ fontSize: 10, color: tone(me) }}>Automatic transcript{t.confidence != null ? ` · ${t.confidence >= 0.8 ? 'clear' : t.confidence >= 0.6 ? 'mostly clear' : 'unclear — listen to be sure'}` : ''}</Text></View>;
  return <Pressable disabled={busy} hitSlop={8} accessibilityRole="button" onPress={() => { setBusy(true); setErr(null); call<any>('POST', `/messages/${msgId}/transcript`).then(setT).catch(e => setErr(e.message)).finally(() => setBusy(false)); }}>
    <Text style={{ fontSize: 11, fontWeight: '700', color: tone(me), marginTop: 4 }}>{busy ? 'Transcribing…' : 'Show transcript'}</Text>{err ? <Text style={{ fontSize: 10, color: tone(me) }}>{err}</Text> : null}</Pressable>;
}

/** 087: translate one incoming message in place; the original stays one tap away. End-to-end encrypted texts are only
 *  sent after the person agrees, because translating means our server sees that message. */
export function MsgTranslate({ text, e2ee }: { text: string; e2ee?: boolean }) {
  const on = useConfig(s => s.cfg.features?.translation === true); const lang = useConfig(s => s.cfg.resolvedFor?.lang ?? 'en');
  const [out, setOut] = useState<string | null>(null); const [show, setShow] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on || !text?.trim() || text.length > 5000) return null;
  const go = () => {
    if (out) return setShow(!show);
    const run = () => { setBusy(true); setErr(null); call<any>('POST', '/translate', { text, target: /^(en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$/.test(lang) ? lang : 'en' })
      .then(r => { setOut(r.text); setShow(true); }).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
    if (e2ee && Platform.OS === 'web') { if ((globalThis as any).confirm?.('This message is end-to-end encrypted. Translating sends its text to VibeLoop\'s own server. Continue?')) run(); return; }
    if (e2ee) Alert.alert('Translate this message?', 'This message is end-to-end encrypted. To translate it, its text is sent to VibeLoop\'s own server (not stored with your name). Only this message is sent.', [{ text: 'Cancel', style: 'cancel' }, { text: 'Translate', onPress: run }]);
    else run();
  };
  return <View>
    {show && out ? <View style={{ marginTop: 4 }}><Text style={{ color: CC.ink }}>{out}</Text><Text style={{ fontSize: 10, color: CC.inkSoft }}>Machine translation</Text></View> : null}
    <Pressable onPress={go} disabled={busy} hitSlop={8} accessibilityRole="button"><Text style={{ fontSize: 11, fontWeight: '700', color: CC.teal, marginTop: 4 }}>{busy ? 'Translating…' : show ? 'Show original' : 'Translate'}</Text></Pressable>
    {err ? <Text style={{ fontSize: 10, color: CC.inkSoft }}>{err}</Text> : null}</View>;
}

/** 077: before a chat file opens, show what it is and warn about risky types and big downloads. */
const RISKY = /\.(apk|aab|exe|msi|bat|cmd|scr|com|jar|js|vbs|ps1|sh|html?|svg|xapk|dmg|pkg|iso|lnk)$/i;
const ARCHIVE = /\.(zip|rar|7z|tar|gz)$/i;
export function openChatFile(att: { url: string; name?: string; size?: number; mime?: string }, fromMe: boolean) {
  const url = att.url.startsWith('/') ? useSession.getState().apiUrl + att.url : att.url;
  const name = att.name ?? 'file'; const mb = (att.size ?? 0) / 1048576;
  const lines = [`${name}`, `${att.mime || 'unknown type'} · ${mb >= 1 ? mb.toFixed(1) + ' MB' : Math.max(1, Math.round((att.size ?? 0) / 1024)) + ' KB'}`];
  if (!fromMe && RISKY.test(name)) lines.push('\n⚠️ This kind of file can install apps or run code. Only open it if you trust the sender and expected it. VibeLoop will never ask you to install an app from a chat.');
  else if (!fromMe && ARCHIVE.test(name)) lines.push('\nThis is a compressed folder. Files inside it were not checked by VibeLoop.');
  if (mb > 50) lines.push(`\nThis is a large download (${mb.toFixed(0)} MB). Use Wi-Fi if you can.`);
  if (Platform.OS === 'web') { if ((globalThis as any).confirm?.(lines.join('\n'))) Linking.openURL(url).catch(() => {}); return; }
  Alert.alert(RISKY.test(name) && !fromMe ? 'Check before opening' : 'Open file?', lines.join('\n'), [{ text: 'Cancel', style: 'cancel' }, { text: 'Open', onPress: () => { Linking.openURL(url).catch(() => {}); } }]);
}

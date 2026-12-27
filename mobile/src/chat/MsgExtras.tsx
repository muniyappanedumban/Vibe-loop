// Small per-message helpers for Hush bubbles (curated 046/074, 087, 077). Each one is opt-in per tap and says plainly
// what leaves the phone.
import { vfs } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { create } from 'zustand';
import { Mo } from '../lib/motionKit';
import { Text, Pressable, Linking, View } from 'react-native';
import { CC } from './theme';
import { confirm } from '../lib/dialog';
import { call, useSession } from '../lib/api';
import { useConfig, useSwitch, useShownLang, shownLang, t as $t } from '../lib/config';
import { onLeave } from '../lib/accountScope';
import * as Clipboard from 'expo-clipboard';
import { useEngineValues } from '../lib/socialEngines';
import { saidAt } from '../lib/voiceWave';
import { VoicePlayer } from './VoiceNote';

const tone = (me: boolean) => (me ? 'rgba(255,255,255,.85)' : CC.teal);

/** 046/074: text of a voice note, made on our own server (whisper) when someone in the chat taps it. */
export function VoiceTranscript({ msgId, me, uri, at }: { msgId: string; me: boolean; uri?: string; /** 0 to 1 while the note plays: the words light up with the voice (voiceLooks) */ at?: number }) {
  const lit = useSwitch('voiceLooks'), { voiceWords } = useEngineValues('voiceLooks'), looks = lit && voiceWords;
  const server = useConfig(s => s.cfg.features?.voiceTranscripts === true); const phone = useConfig(s => (s.cfg.features as any)?.phoneTranscripts === true) && !!uri;
  const on = server || phone;   // decision 13: on the phone first (audio stays here), the server transcript where the phone can't
  const [t, setT] = useState<{ text: string; confidence: number | null } | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  if (t) return <View style={{ marginTop: 6 }}>{looks && at !== undefined && at > 0 && t.text ? <Said text={t.text} at={at} me={me} /> : <Text style={{ color: me ? '#fff' : CC.ink }}>{t.text || '(no speech found)'}</Text>}
    <Text style={{ fontSize: vfs(10), color: tone(me) }}>{$t("app.chat.MsgExtras.auto_transcript", "Automatic transcript")}{t.confidence != null ? ` · ${t.confidence >= 0.8 ? $t("app.chat.MsgExtras.clear", "clear") : t.confidence >= 0.6 ? $t("app.chat.MsgExtras.mostly_clear", "mostly clear") : $t("app.chat.MsgExtras.unclear", "unclear — listen to be sure")}` : ''}</Text>
    {!me && t.text ? <RjiReplyIdea heard={t.text} /> : null}
    {t.text ? <VoiceActions text={t.text} me={me} /> : null}</View>;
  return <Pressable disabled={busy} hitSlop={8} accessibilityRole="button" onPress={() => { setBusy(true); setErr(null); const viaServer = () => server ? call<any>('POST', `/messages/${msgId}/transcript`) : Promise.reject(new Error('This phone can\'t transcribe this language on its own'));
    const { canOnPhone, transcribeOnPhone } = require('../lib/phoneTranscript');
    const lang = `${shownLang(useConfig.getState().cfg)}-IN`;   // the person's app language, Indian variant (hi-IN, ta-IN, en-IN…)
    (phone ? canOnPhone(lang).then((ok: boolean) => ok ? transcribeOnPhone(uri!, lang) : viaServer()) : viaServer()).then(setT).catch((e: any) => setErr(e.message)).finally(() => setBusy(false)); }}>
    <Text style={{ fontSize: vfs(11), fontWeight: '700', color: tone(me), marginTop: 4 }}>{busy ? 'Transcribing…' : 'Show transcript'}</Text>{err ? <Text style={{ fontSize: vfs(10), color: tone(me) }}>{err}</Text> : null}</Pressable>;
}

/** The words of a voice note, lighting up as they are said. The place of each is worked out from its length: the transcript has no times. */
function Said({ text, at, me }: { text: string; at: number; me: boolean }) {
  const words = text.split(/\s+/).filter(Boolean), n = saidAt(words, at), ink = me ? '#fff' : CC.ink;
  return <Text accessibilityLabel={text} style={{ color: ink }}>{words.map((w, i) => <Text key={i} style={{ opacity: i < n ? 1 : 0.5, fontWeight: i === n - 1 ? '800' : '500' }}>{w} </Text>)}</Text>;
}
/** A voice note in a chat, with its words under it. */
export function VoiceBubble({ id, uri, me, sec }: { id: string; uri: string; me: boolean; sec?: number }) {
  const looks = useSwitch('voiceLooks'); const [at, setAt] = useState(0);
  return <View><VoicePlayer uri={uri} me={me} durationSec={sec} msgId={id} onAt={looks ? setAt : undefined} /><VoiceTranscript msgId={id} me={me} uri={uri} at={looks ? at : undefined} /></View>;
}

/** R192: a reply idea from RAJI for a voice note someone sent me. Only after I asked for the transcript, only when I tap, and only the transcript
 *  text is used (POST /rji/assist, nothing stored). RAJI never sends it: I copy it and send it myself. Off unless features.rji + rjiAssist. */
function RjiReplyIdea({ heard }: { heard: string }) {
  const on = useConfig(s => (s.cfg.features as any)?.rji === true && (s.cfg.features as any)?.rjiAssist === true);
  const [idea, setIdea] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [note, setNote] = useState<string | null>(null);
  if (!on) return null;
  if (idea) return <View style={{ marginTop: 6 }}><Text style={{ fontSize: vfs(10), color: CC.teal }}>{$t("app.chat.MsgExtras.raji_reply_idea", "RAJI reply idea")}</Text><Text style={{ color: CC.ink }}>{idea}</Text>
    <Pressable hitSlop={{ top: 14, bottom: 14, left: 12, right: 12 }} accessibilityRole="button" onPress={() => Clipboard.setStringAsync(idea).then(() => setNote('Copied. Paste it in the message box and send it yourself.'))}><Text style={{ fontSize: vfs(11), fontWeight: '700', color: CC.teal, marginTop: 2 }}>{$t("app.chat.MsgExtras.copy", "Copy")}</Text></Pressable>
    {note ? <Text style={{ fontSize: vfs(10), color: CC.teal }}>{note}</Text> : null}</View>;
  return <Pressable disabled={busy} hitSlop={8} accessibilityRole="button" onPress={() => { setBusy(true); setNote(null);
    call<{ available: boolean; text: string | null; note: string | null }>('POST', '/rji/assist', { kind: 'reply', text: heard.slice(0, 4000) }).then(r => r.available && r.text ? setIdea(r.text) : setNote(r.note ?? $t('app.chat.MsgExtras.raji_could_not_write_a_reply_r', 'RAJI could not write a reply right now.'))).catch(e => setNote(e.message)).finally(() => setBusy(false)); }}>
    <Text style={{ fontSize: vfs(11), fontWeight: '700', color: CC.teal, marginTop: 4 }}>{busy ? 'Thinking…' : 'Ask RAJI for a reply idea'}</Text>{note ? <Text style={{ fontSize: vfs(10), color: CC.teal }}>{note}</Text> : null}</Pressable>;
}

/** Curated 084: "Make action list" under a voice note's transcript, by RAJI (features.rji + rjiAssist + rjiVoiceActions, all OFF by default).
 *  One tap sends the transcript text to LoopVib's own model; with no model the server picks lines by keywords and says so. Nothing is saved. */
function VoiceActions({ text, me }: { text: string; me: boolean }) {
  const on = useConfig(s => { const f = s.cfg.features as any; return f?.rji === true && f?.rjiAssist === true && f?.rjiVoiceActions === true; });
  const [r, setR] = useState<{ items: string[]; foundBy?: string; note?: string | null } | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  if (r) return <View style={{ marginTop: 6 }}>{r.items.length ? r.items.map((x, i) => <Text key={i} style={{ color: me ? '#fff' : CC.ink }}>{`• ${x}`}</Text>) : <Text style={{ fontSize: vfs(11), color: tone(me) }}>{$t('app.chat.MsgExtras.no_actions', 'No action items found.')}</Text>}
    <Text style={{ fontSize: vfs(10), color: tone(me) }}>{r.foundBy === 'model' ? $t('app.chat.MsgExtras.by_model', 'Automatic list by RAJI. Check it against the note.') : $t('app.chat.MsgExtras.by_words', 'Picked by keywords. Check it against the note.')}</Text></View>;
  return <Pressable disabled={busy} hitSlop={8} accessibilityRole="button" onPress={() => { setBusy(true); setErr(null); call<any>('POST', '/rji/assist', { kind: 'actions', text: text.slice(0, 4000), source: 'voiceNote' }).then(setR).catch(e => setErr(e.message)).finally(() => setBusy(false)); }}>
    <Text style={{ fontSize: vfs(11), fontWeight: '700', color: tone(me), marginTop: 4 }}>{busy ? $t('app.chat.MsgExtras.listing', 'Making the list…') : $t('app.chat.MsgExtras.make_actions', 'Make action list')}</Text>{err ? <Text style={{ fontSize: vfs(10), color: tone(me) }}>{err}</Text> : null}</Pressable>;
}

/** 087 (owner, 4 Dec): translate one incoming message in place, by LoopVib's own model; "Show original" is one tap away. Never for a chat
 *  locked with the PIN, an encrypted or a view-once message (the server refuses them too). A chat set to translate does it by itself. */
export const TR_LANGS = ['en', 'as', 'bn', 'brx', 'doi', 'gu', 'hi', 'kn', 'ks', 'kok', 'mai', 'ml', 'mni', 'mr', 'ne', 'or', 'pa', 'sa', 'sat', 'sd', 'ta', 'te', 'ur'];
type TrState = { convId: string | null; target: string | null; locked: boolean; since: number };
export const useChatTranslate = create<TrState & { set: (v: Omit<TrState, 'since'>) => void }>(set => ({ convId: null, target: null, locked: false, since: 0, set: v => set({ ...v, since: Date.now() }) }));
const seen = new Map<string, string>();      // this session only, in memory: a translation is never written to the phone either
onLeave(() => { seen.clear(); useChatTranslate.setState({ convId: null, target: null, locked: false, since: 0 }); });      // a shared phone: the next account sees none of these

/** "Translate" is shown under this message: its bubble is not one button then, or a screen reader could not reach it. */
export function useTranslates(m: { id?: string; kind?: string; text?: string; deleted?: boolean }, me: boolean) {
  const on = useConfig(s => s.cfg.features?.translation === true), locked = useChatTranslate(s => s.locked);
  return on && !locked && !me && !m.deleted && m.kind === 'text' && !!m.id && !!m.text?.trim() && m.text.length <= 5000;
}
export function MsgTranslate({ msgId, text, at }: { msgId: string; text: string; at?: number }) {
  const on = useConfig(s => s.cfg.features?.translation === true); const lang = useShownLang(); const { target: chosen, locked, since } = useChatTranslate(); const auto = chosen && (at ?? 0) >= since - 300_000 ? chosen : null;      // 5 minutes: the phone's clock may run ahead of the server's      // only what arrives after the choice: scrolling up never spends the day's translations
  const target = chosen || (TR_LANGS.includes(lang) ? lang : 'en'); const key = `${msgId}:${target}`;
  const [out, setOut] = useState<string | null>(seen.get(key) ?? null); const [show, setShow] = useState(!!auto && seen.has(key)); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const run = () => { setBusy(true); setErr(null); call<any>('POST', `/messages/${msgId}/translate`, { target })
    .then(r => { seen.set(key, r.text); setOut(r.text); setShow(true); }).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  useEffect(() => { if (on && auto && !locked && !out && !busy && text?.trim()) run(); }, [on, auto, locked]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on || locked || !msgId || !text?.trim() || text.length > 5000) return null;
  return <View>
    {show && out ? <Mo motionKey="hush.r72_hush_messages_translate_bubble_swap" trigger={show}><View style={{ marginTop: 4 }}><Text style={{ color: CC.ink }}>{out}</Text><Text style={{ fontSize: vfs(10), color: CC.inkSoft }}>{$t('app.chat.MsgExtras.machine_translation', 'Machine translation · may be wrong')}</Text></View></Mo> : null}
    <Pressable onPress={() => out ? setShow(!show) : run()} disabled={busy} hitSlop={{ top: 14, bottom: 14, left: 12, right: 12 }} accessibilityRole="button"><Text style={{ fontSize: vfs(11), fontWeight: '700', color: CC.teal, marginTop: 4 }}>{busy ? $t('app.chat.MsgExtras.translating', 'Translating…') : show ? $t('app.chat.MsgExtras.show_original', 'Show original') : $t('app.chat.MsgExtras.translate', 'Translate')}</Text></Pressable>
    {err ? <Text style={{ fontSize: vfs(10), color: CC.inkSoft }}>{err}</Text> : null}</View>;
}

/** 077: before a chat file opens, show what it is and warn about risky types and big downloads. */
const RISKY = /\.(apk|aab|exe|msi|bat|cmd|scr|com|jar|js|vbs|ps1|sh|html?|svg|xapk|dmg|pkg|iso|lnk)$/i;
const ARCHIVE = /\.(zip|rar|7z|tar|gz)$/i;
function freeMB(): number | null {
  try { const { Paths } = require('expo-file-system'); const b = Paths?.availableDiskSpace; return typeof b === 'number' && b > 0 ? b / 1048576 : null; } catch { return null; }
}
export function openChatFile(att: { url: string; name?: string; size?: number; mime?: string }, fromMe: boolean) {
  const url = att.url.startsWith('/') ? useSession.getState().apiUrl + att.url : att.url;
  const name = att.name ?? 'file'; const mb = (att.size ?? 0) / 1048576;
  const lines = [`${name}`, `${att.mime || 'unknown type'} · ${mb >= 1 ? mb.toFixed(1) + ' MB' : Math.max(1, Math.round((att.size ?? 0) / 1024)) + ' KB'}`];
  if (!fromMe && RISKY.test(name)) lines.push('\nThis kind of file can install apps or run code. Only open it if you trust the sender and expected it. LoopVib will never ask you to install an app from a chat.');
  else if (!fromMe && ARCHIVE.test(name)) lines.push('\nThis is a compressed folder. Files inside it were not checked by LoopVib.');
  if (mb > 50) lines.push(`\nThis is a large download (${mb.toFixed(0)} MB). Use Wi-Fi if you can.`);
  const free = freeMB();      // L567: say so before a download that may not fit (the phone keeps ~200 MB for itself)
  if (free != null && mb > 0 && mb + 200 > free) lines.push(`\nYour phone has about ${Math.max(0, Math.round(free))} MB free. This file may not fit; free some space first.`);
  const ask = (risky: boolean) => confirm({ title: risky ? $t('app.chat.MsgExtras.check_first', 'Check before opening') : $t('app.chat.MsgExtras.open_file', 'Open file?'), message: lines.join('\n'), ok: $t('app.chat.MsgExtras.open', 'Open') }).then(yes => { if (yes) Linking.openURL(url).catch(() => {}); });
  if (fromMe) return ask(false);
  // RAJI Shield (next phase, OFF unless rjiShield): the file's name and type only, never its contents; the phone's own rule above still stands when it says nothing
  Promise.race([call<{ level: string; why: string[]; advice: string }>('POST', '/rji/shield/file', { name, mime: att.mime ?? '', size: att.size ?? 0 }), new Promise<null>(r => setTimeout(() => r(null), 2500))])
    .then(v => { if (v && v.level !== 'none') lines.push(`\n${$t('app.chat.MsgExtras.raji_says', 'RAJI Shield')}: ${[...v.why, v.advice].filter(Boolean).join('. ')}`); return ask(RISKY.test(name) || !!v && v.level !== 'none'); })
    .catch(() => ask(RISKY.test(name)));
}

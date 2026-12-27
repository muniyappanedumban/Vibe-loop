// Read aloud + translate, both on our own server (Piper / LibreTranslate; nothing goes to an outside company).
// Buttons show only when the switch is on AND the server says the engine is installed (GET /speech/capabilities).
import { useOneSound } from '../lib/oneSound';
import { linkInk } from '../lib/linkInk';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { useAudioPlayer } from 'expo-audio';
import { T } from '../theme/tokens';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig, useShownLang } from '../lib/config';

type Caps = { speak: boolean; voices: string[]; second?: string[]; translate: boolean };
let caps: Caps | null = null; let pending: Promise<Caps> | null = null;
export function useCaps() {
  const [c, setC] = useState<Caps | null>(caps);
  useEffect(() => { if (caps) { setC(caps); return; } pending = pending ?? call<Caps>('GET', '/speech/capabilities').then(r => (caps = r)).catch(() => (caps = { speak: false, voices: [], translate: false }));
    pending.then(setC); }, []);
  return c;
}
const on = (k: string) => useConfig.getState().cfg.features?.[k] === true;

export function ReadAloud({ text, lang = 'en' }: { text: string; lang?: string }) {
  const c = useCaps(); const [url, setUrl] = useState<string | null>(null); const [kept, setKept] = useState<{ usual?: string; other?: string }>({}); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const player = useAudioPlayer(url ? useSession.getState().apiUrl + url : null); useOneSound(player);   // one sound app-wide, stops behind other screens
  useEffect(() => { if (url) try { player.play(); } catch {} }, [url]);
  const v = c?.voices.includes(lang) ? lang : c?.voices.includes('en') ? 'en' : null;
  if (!on('speechOutput') || !c?.speak || !v || !text.trim()) return null;
  const ends = (x: string) => Number(/[?&]exp=(\d+)/.exec(x)?.[1] ?? 0) * 1000;   // the link to the audio ends: after that a tap asks for a new one
  const go = (second = false) => { setErr(null); const had = kept[second ? 'other' : 'usual'];   // each voice keeps its own sound
    if (had && Date.now() < ends(had)) { if (had !== url) setUrl(had); else try { player.seekTo(0); player.play(); } catch {} return; } setBusy(true);
    call<{ url: string; second?: boolean }>('POST', '/speech/say', { text: text.slice(0, 1500), lang: v, ...(second ? { second } : {}) }).then(r => { const other = second && r.second === true; setKept(k => ({ ...k, [other ? 'other' : 'usual']: r.url })); setUrl(r.url); if (second && !other) setErr($t('app.components.ReadTranslate.other_not_now', 'The other voice is not ready just now. This is the usual voice.')); }).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  const other = on('secondVoice') && !!c.second?.includes(v);
  return <View><Pressable onPress={() => go()} disabled={busy} accessibilityRole="button" accessibilityLabel={$t("app.components.ReadTranslate.read_aloud", "Read aloud")} hitSlop={8} style={{ marginTop: 4 }}>
    <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{busy ? 'Preparing…' : 'Read aloud'}</Text>{err ? <Text style={T.tiny}>{err}</Text> : null}</Pressable>
    {other ? <Pressable onPress={() => go(true)} disabled={busy} accessibilityRole="button" hitSlop={8} style={{ marginTop: 4 }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t('app.components.ReadTranslate.other_voice', 'Hear it in another voice')}</Text></Pressable> : null}</View>;
}

export function Translate({ text }: { text: string }) {
  const c = useCaps(); const lang = useShownLang(); const [out, setOut] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on('translation') || !c?.translate || !text.trim()) return null;
  const target = /^(en|hi|ta|te|kn|ml|mr|bn|gu|pa|ur|or)$/.test(lang) ? lang : 'en';
  const go = () => { if (out) return setOut(null); setBusy(true); setErr(null);
    call<{ text: string; source: string }>('POST', '/translate', { text: text.slice(0, 5000), target }).then(r => setOut(r.source === target ? text : r.text)).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  return <View style={{ marginTop: 4 }}>
    <Pressable onPress={go} disabled={busy} accessibilityRole="button" hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{busy ? 'Translating…' : out ? 'Show original' : 'See translation'}</Text></Pressable>
    {out ? <Text style={[T.body, { marginTop: 4 }]}>{out}<Text style={T.tiny}>{'\n'}{$t("app.components.ReadTranslate.machine_translation", "Machine translation")}</Text></Text> : null}{err ? <Text style={T.tiny}>{err}</Text> : null}</View>;
}

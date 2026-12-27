// R44 #10: the Saathi helper chat (existing /assistant API). Labelled automated; never asks for passwords, OTPs or card numbers
// (the server masks them); a person sees the conversation only after an explicit OK (handover → Speak Up ticket); deletable.
// Also (EM-09): answer language EN/HI/TA, read-aloud of replies, voice typing (features.speechInput) and helpful/not-helpful feedback.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Btn, Chip, Field, Row, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, S, T } from '../theme/tokens';
import { call, online } from '../lib/api';
import { Ev } from '../lib/motionEvent';
import { useConfig, feature } from '../lib/config';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { uploadMedia } from '../lib/uploads';
import { ReadAloud } from '../components/ReadTranslate';
import { chatbotOn, followable, type Line, type SaathiReply } from '../lib/saathi';
import { Mo } from '../lib/motionKit';

const LANGS: [string, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்']];

export function Saathi({ navigation, route }: any) {
  const on = useConfig(x => chatbotOn(x.cfg.features)); const module = route?.params?.module === 'hush' ? 'hush' : 'glow';
  const [cid, setCid] = useState<string | null>(null); const [lines, setLines] = useState<Line[]>([]); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null); const [ticket, setTicket] = useState<string | null>(null);
  const [sure, setSure] = useState(false); const [lang, setLang] = useState('en'); const { toast, show } = useToast();
  const srcOn = useConfig(x => (x.cfg.features as any).saathiSources === true); const suggestOn = useConfig(x => (x.cfg.features as any).saathiSuggest === true); const [openSrc, setOpenSrc] = useState<number | null>(null);   // both OFF
  // Nothing is stored until the first question: the conversation starts on the first Send.
  const start = (): Promise<string> => cid ? Promise.resolve(cid) : call<any>('POST', '/assistant/conversations', { module, lang }).then(c => { setCid(c.id); return c.id as string; });
  useEffect(() => { setLines([{ from: 'saathi', text: 'Hi, I’m Saathi, an automated helper. Ask me about your account, privacy, payments or support.' }]); }, [module]);
  if (!on) return <Screen><Header title={$t("app.screens.Saathi.saathi", "Saathi")} /><OffNote text={$t("app.screens.Saathi.the_helper_is_turned_off_use_help_or_con", "The helper is turned off. Use Help or Contact support.")} of={['chatbot']} /></Screen>;
  const send = () => { const t = txt.trim(); if (!t || busy) return; setBusy(true); setTxt(''); setErr(null); const at = lines.length; setLines(l => [...l, { from: 'user', text: t }]);
    start().then(cid => call<SaathiReply>('POST', `/assistant/conversations/${cid}/messages`, { text: t })).then(r => setLines(l => [...l, { from: 'saathi', text: r.text, articles: r.articles, actions: r.actions, offerHandover: r.offerHandover }]))
      .catch(e => { setLines(l => l.map((x, i) => i === at ? { ...x, notSent: true } : x)); setErr(e?.message ?? 'Not sent. Please try again.'); }).finally(() => setBusy(false)); };
  const handover = () => cid && call<any>('POST', `/assistant/conversations/${cid}/handover`, { consent: true }).then(r => setTicket(r.ticket)).catch(e => setErr(e?.message ?? 'Not passed on. Please try again.'));
  const feedback = (helpful: boolean) => cid && call('POST', `/assistant/conversations/${cid}/feedback`, { helpful, note: '' }).then(() => show('Thanks')).catch(e => setErr(e?.message ?? 'Not sent. Please try again.'));
  // A new language starts a fresh conversation (the server answers in the conversation's language).
  const pickLang = (k: string) => { if (k === lang) return; setLang(k); setCid(null); setTicket(null); setSure(false); setLines(l => l.slice(0, 1)); };
  const forget = () => cid && call('DELETE', `/assistant/conversations/${cid}`).then(() => navigation.goBack()).catch(e => setErr(e?.message ?? 'Not deleted.'));
  return <View style={{ flex: 1 }}><Screen><View testID="saathi">
    <Header title={$t("app.screens.Saathi.saathi", "Saathi")} sub={$t("app.screens.Saathi.automated_helper_answers_from_vibeloop_h", "Automated helper · answers from LoopVib Help. Never share passwords, OTPs or card numbers.")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{LANGS.map(([k, l]) => <Chip key={k} label={l} active={lang === k} onPress={() => pickLang(k)} />)}</View>
    {err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
    {lines.map((l, i) => <Card key={i} style={{ marginBottom: 8, alignSelf: l.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%', backgroundColor: l.from === 'user' ? C.surface : undefined }}>
      <Ev motionKey="both.answer_reveal" kind="rise" when={l.from === 'saathi' && i > 0}><Text style={{ color: C.ink }}>{l.text}</Text></Ev>
      {l.from === 'saathi' ? <ReadAloud text={l.text} lang={lang} /> : null}
      {l.notSent ? <Text style={[T.tiny, { color: C.danger }]}>{$t("app.screens.Saathi.not_sent", "Not sent")}</Text> : null}
      {srcOn && (l.articles ?? []).length ? <Chip label={`${openSrc === i ? 'Hide' : 'Show'} sources (${l.articles!.length})`} onPress={() => setOpenSrc(openSrc === i ? null : i)} /> : null}
      {!srcOn || openSrc === i ? <Mo motionKey="both.r72_shared_saathi_source_expand" now={srcOn}>{(l.articles ?? []).map(a => <Row key={a.slug} icon="book" title={a.title} onPress={() => navigation.navigate('HelpArticle', { slug: a.slug })} />)}</Mo> : null}
      {suggestOn && l.from === 'saathi' && i === lines.length - 1 && i > 0 && (l.articles ?? []).length ? <Mo motionKey="both.r72_shared_saathi_chips_suggest"><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{l.articles!.slice(0, 3).map(a => <Chip key={a.slug} label={`More about ${a.title}`} onPress={() => setTxt(`Tell me more about ${a.title}`)} />)}</View></Mo> : null}
      {(l.actions ?? []).filter(followable).map(a => <Btn key={a.route} small kind="ghost" title={a.label} onPress={() => navigation.navigate(a.route, { module })} style={{ marginTop: 6 }} />)}
      {l.offerHandover && !ticket ? <Btn small kind="ghost" title={sure ? 'Yes, share this chat with our team' : 'Talk to a person'} onPress={() => (sure ? handover() : setSure(true))} style={{ marginTop: 6 }} /> : null}
    </Card>)}
    {ticket ? <Ev motionKey="both.hand_off_to_a_person" kind="rise"><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Saathi.passed_to_our_team_as", "Passed to our team as")} {ticket}. A person will reply in Speak Up.</Text></Ev> : null}
    <Field value={txt} onChangeText={setTxt} placeholder={$t("app.screens.Saathi.ask_about_your_account_privacy_payments", "Ask about your account, privacy, payments…")} maxLength={1000} />
    <VoiceAsk onText={v => setTxt(x => (x ? x + ' ' : '') + v)} />
    <Ev motionKey="both.thinking" kind="pop" when={busy} trigger={busy}><Btn title={busy ? 'Sending…' : 'Send'} disabled={busy || !txt.trim()} onPress={send} /></Ev>
    {cid ? <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md, flexWrap: 'wrap' }}><Chip label={$t("app.screens.Saathi.helpful", "Helpful")} onPress={() => feedback(true)} /><Chip label={$t("app.screens.Saathi.not_helpful", "Not helpful")} onPress={() => feedback(false)} /></View> : null}
    {sure && !ticket ? <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.Saathi.share_this_chat_with_our_team_a_person_w", "Share this chat with our team? A person will read it and reply in Speak Up.")}</Text> : null}
    {cid ? <Btn small kind="ghost" title={$t("app.screens.Saathi.delete_this_conversation", "Delete this conversation")} onPress={forget} style={{ marginTop: 10 }} /> : null}
  </View></Screen>{toast}</View>;
}

// Voice typing (EM-09-003): hold-free tap to record, tap again to stop; the server's own whisper turns it into text you
// can check and edit before asking. The clip is deleted on the server right after. Off when features.speechInput is off.
export function VoiceAsk({ onText, levelsKey }: { onText: (t: string) => void; /** a motion key: small bars beside the button while it records */ levelsKey?: string }) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const rec = useVoiceRecorder(async f => {
    setBusy(true);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', 'question.m4a'); const r = await call<{ text: string }>('POST', '/speech/transcribe', { url: up.url });
      r.text ? onText(r.text) : show("Didn't catch that — try again", 'err'); }
    catch (e: any) { show(e?.message ?? 'Voice typing failed', 'err'); } finally { setBusy(false); }
  }, m => show(m, 'err'));
  if (!feature('speechInput') || !online()) return null;
  return <View style={{ marginBottom: 6 }}>
    <Btn small kind="ghost" icon="mic" disabled={busy} title={busy ? 'Listening back…' : rec.on ? 'Stop and type it in' : 'Speak your question'} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />
    {levelsKey && rec.on ? <Mo motionKey={levelsKey} now><View accessibilityLabel={$t("app.screens.Saathi.recording", "Recording")} style={{ flexDirection: 'row', gap: 3, alignItems: 'flex-end', height: 16, marginTop: 6 }}>{[8, 14, 10, 16, 6].map((h, k) => <View key={k} style={{ width: 4, height: h, borderRadius: 2, backgroundColor: C.danger }} />)}</View></Mo> : null}{toast}</View>;
}

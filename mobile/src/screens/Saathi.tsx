// Saathi help assistant (EM-09, vibeloop3's #367). Answers only from approved help articles — no AI provider behind
// it — and every reply carries the server's label (e.g. "Automated help"). It can hand over to a person with consent
// (creates a support ticket). Never asks for passwords or codes; anything typed that looks like one is masked by the server.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { useVoiceRecorder } from '../chat/VoiceNote';
import { uploadMedia } from '../lib/uploads';
import { feature } from '../lib/config';
import { ReadAloud } from '../components/ReadTranslate';

type Msg = { from: 'me' | 'saathi'; text: string; label?: string; articles?: { slug: string; title: string }[]; actions?: { label: string; route: string }[]; offerHandover?: boolean };
const LANGS: [string, string][] = [['en', 'English'], ['hi', 'हिन्दी'], ['ta', 'தமிழ்']];

export function Saathi({ navigation, route }: any) {
  const { toast, show } = useToast(); const module = route?.params?.module === 'hush' ? 'hush' : 'glow';
  const [lang, setLang] = useState('en'); const [cid, setCid] = useState<string | null>(null); const [msgs, setMsgs] = useState<Msg[]>([]); const [txt, setTxt] = useState('');
  const [busy, setBusy] = useState(false); const [off, setOff] = useState(false); const scroll = useRef<any>(null);
  const start = (l = lang) => { if (!online()) return setOff(true); call<any>('POST', '/assistant/conversations', { module, lang: l }).then(c => { setCid(c.id); setMsgs((c.messages ?? []).map((m: any) => ({ from: m.from === 'user' ? 'me' : 'saathi', text: m.text, label: c.label }))); }).catch(e => { if (e.status === 403 || e.status === 404) setOff(true); else show(e.message, 'err'); }); };
  useEffect(() => { start(); }, []);
  const send = async () => {
    const t = txt.trim(); if (!t || !cid) return; setTxt(''); setMsgs(m => [...m, { from: 'me', text: t }]); setBusy(true);
    try { const r = await call<any>('POST', `/assistant/conversations/${cid}/messages`, { text: t }); setMsgs(m => [...m, { from: 'saathi', text: r.text, label: r.label, articles: r.articles, actions: r.actions, offerHandover: r.offerHandover }]); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); setTimeout(() => scroll.current?.scrollToEnd?.(), 50); }
  };
  const handover = () => call<any>('POST', `/assistant/conversations/${cid}/handover`, { consent: true }).then(r => { show(`Ticket ${r.ticket?.ticket ?? r.ticket ?? ''} opened — our team will reply`); if (r.ticket?.id) navigation.navigate('SupportTicket', { id: r.ticket.id }); }).catch(e => show(e.message, 'err'));
  const feedback = (helpful: boolean) => cid && call('POST', `/assistant/conversations/${cid}/feedback`, { helpful, note: '' }).then(() => show('Thanks')).catch(() => {});
  const clear = () => call('DELETE', '/assistant/conversations').then(() => { setMsgs([]); setCid(null); show('Saathi history deleted'); start(); }).catch(e => show(e.message, 'err'));
  if (off) return (
    <Screen><Header title="Saathi" sub="Help assistant" />
      <Card><Text style={T.small}>Saathi isn't available right now. Try the help centre or contact our team.</Text>
        <Btn small title="Help centre" style={{ marginTop: 8 }} onPress={() => navigation.navigate('ContentHub')} /><Btn small kind="ghost" title="Contact support" onPress={() => navigation.navigate('ContactSupport')} /></Card>
    </Screen>);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Saathi" sub="Automated help from our help articles · a person is one tap away" />
      <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8 }}>{LANGS.map(([k, l]) => <Chip key={k} label={l} active={lang === k} onPress={() => { setLang(k); setMsgs([]); setCid(null); start(k); }} />)}</View>
      <ScrollView ref={scroll} style={{ maxHeight: 460 }}>
        {msgs.map((m, i) => <Card key={i} style={{ marginBottom: 6, alignSelf: m.from === 'me' ? 'flex-end' : 'flex-start', maxWidth: '88%', backgroundColor: m.from === 'me' ? C.violetSoft : C.surface }}>
          {m.from === 'saathi' ? <Text style={[T.tiny, { marginBottom: 4 }]}>{(m.label ?? 'Automated help').toUpperCase()}</Text> : null}
          <Text style={T.body}>{m.text}</Text>
          {m.from === 'saathi' ? <ReadAloud text={m.text} lang={lang} /> : null}
          {(m.articles ?? []).map(a => <Btn key={a.slug} small kind="ghost" title={a.title} onPress={() => navigation.navigate('HelpArticle', { slug: a.slug })} />)}
          {(m.actions ?? []).map(a => <Btn key={a.route} small kind="ghost" title={a.label} onPress={() => { try { navigation.navigate(a.route); } catch {} }} />)}
          {m.offerHandover ? <Btn small title="Talk to our team" style={{ marginTop: 6 }} onPress={handover} /> : null}
        </Card>)}
      </ScrollView>
      <Field value={txt} onChangeText={setTxt} placeholder="Ask about your account, payments, privacy…" maxLength={500} onSubmitEditing={send} />
      <VoiceAsk onText={t => setTxt(x => (x ? x + ' ' : '') + t)} />
      <Btn title={busy ? 'Thinking…' : 'Ask'} disabled={busy || !txt.trim() || !cid} onPress={send} />
      <View style={{ flexDirection: 'row', gap: 8, marginTop: S.md, flexWrap: 'wrap' }}>
        <Chip label="👍 Helpful" onPress={() => feedback(true)} /><Chip label="👎 Not helpful" onPress={() => feedback(false)} />
        <Chip label="Talk to a person" onPress={handover} /><Chip label="Delete Saathi history" onPress={clear} />
      </View>
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>Saathi never asks for your password or OTP. Don't type them here.</Text>
    </Screen>{toast}</View>
  );
}

// Voice typing (EM-09-003): hold-free tap to record, tap again to stop; the server's own whisper turns it into text you
// can check and edit before asking. The clip is deleted on the server right after. Off when features.speechInput is off.
function VoiceAsk({ onText }: { onText: (t: string) => void }) {
  const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const rec = useVoiceRecorder(async f => {
    setBusy(true);
    try { const up = await uploadMedia(f.uri, 'audio/m4a', 'question.m4a'); const r = await call<{ text: string }>('POST', '/speech/transcribe', { url: up.url });
      r.text ? onText(r.text) : show("Didn't catch that — try again", 'err'); }
    catch (e: any) { show(e?.message ?? 'Voice typing failed', 'err'); } finally { setBusy(false); }
  }, m => show(m, 'err'));
  if (!feature('speechInput') || !online()) return null;
  return <View style={{ marginBottom: 6 }}>
    <Btn small kind="ghost" icon="mic" disabled={busy} title={busy ? 'Listening back…' : rec.on ? 'Stop and type it in' : 'Speak your question'} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />{toast}</View>;
}

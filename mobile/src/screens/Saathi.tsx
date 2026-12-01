// R44 #10: the Saathi helper chat (existing /assistant API). Labelled automated; never asks for passwords, OTPs or card numbers
// (the server masks them); a person sees the conversation only after an explicit OK (handover → Speak Up ticket); deletable.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { Screen, Header, Card, Btn, Field, Row } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { chatbotOn, followable, type Line, type SaathiReply } from '../lib/saathi';

export function Saathi({ navigation, route }: any) {
  const on = useConfig(x => chatbotOn(x.cfg.features)); const module = route?.params?.module === 'hush' ? 'hush' : 'glow';
  const [cid, setCid] = useState<string | null>(null); const [lines, setLines] = useState<Line[]>([]); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null); const [ticket, setTicket] = useState<string | null>(null);
  useEffect(() => { if (!on) return; call<any>('POST', '/assistant/conversations', { module }).then(c => { setCid(c.id); setLines((c.messages ?? []).map((m: any) => ({ from: m.from, text: m.text }))); }).catch(e => setErr(e?.message ?? 'Saathi is not available right now')); }, [on, module]);
  if (!on) return <Screen><Header title="Saathi" /><Text style={T.small}>The helper is turned off. Use Help or Contact support.</Text></Screen>;
  const send = () => { const t = txt.trim(); if (!t || !cid || busy) return; setBusy(true); setTxt(''); setLines(l => [...l, { from: 'user', text: t }]);
    call<SaathiReply>('POST', `/assistant/conversations/${cid}/messages`, { text: t }).then(r => setLines(l => [...l, { from: 'saathi', text: r.text, articles: r.articles, actions: r.actions, offerHandover: r.offerHandover }]))
      .catch(e => setErr(e?.message ?? 'Not sent. Please try again.')).finally(() => setBusy(false)); };
  const handover = () => cid && call<any>('POST', `/assistant/conversations/${cid}/handover`, { consent: true }).then(r => setTicket(r.ticket)).catch(e => setErr(e?.message ?? 'Not passed on. Please try again.'));
  const forget = () => cid && call('DELETE', `/assistant/conversations/${cid}`).then(() => navigation.goBack()).catch(e => setErr(e?.message ?? 'Not deleted.'));
  return <Screen><View testID="saathi">
    <Header title="Saathi" sub="Automated helper · answers from VibeLoop Help. Never share passwords, OTPs or card numbers." />
    {err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
    {lines.map((l, i) => <Card key={i} style={{ marginBottom: 8, alignSelf: l.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%', backgroundColor: l.from === 'user' ? C.surface : undefined }}>
      <Text style={{ color: C.ink }}>{l.text}</Text>
      {(l.articles ?? []).map(a => <Row key={a.slug} icon="book" title={a.title} onPress={() => navigation.navigate('HelpArticle', { slug: a.slug })} />)}
      {(l.actions ?? []).filter(followable).map(a => <Btn key={a.route} small kind="ghost" title={a.label} onPress={() => navigation.navigate(a.route, { module })} style={{ marginTop: 6 }} />)}
      {l.offerHandover && !ticket ? <Btn small kind="ghost" title="Share this chat with a person (your OK)" onPress={handover} style={{ marginTop: 6 }} /> : null}
    </Card>)}
    {ticket ? <Text style={[T.small, { marginBottom: 8 }]}>Passed to our team as {ticket}. A person will reply in Speak Up.</Text> : null}
    <Field value={txt} onChangeText={setTxt} placeholder="Ask about your account, privacy, payments…" maxLength={1000} />
    <Btn title={busy ? 'Sending…' : 'Send'} disabled={busy || !cid || !txt.trim()} onPress={send} />
    <Btn small kind="ghost" title="Delete this conversation" onPress={forget} style={{ marginTop: 10 }} />
  </View></Screen>;
}

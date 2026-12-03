// R44 #10: the Saathi helper chat (existing /assistant API). Labelled automated; never asks for passwords, OTPs or card numbers
// (the server masks them); a person sees the conversation only after an explicit OK (handover → Speak Up ticket); deletable.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import * as Speech from 'expo-speech';
import { Screen, Header, Card, Btn, Field, Row } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { Ev } from '../lib/motionEvent';
import { useConfig } from '../lib/config';
import { chatbotOn, followable, type Line, type SaathiReply } from '../lib/saathi';

export function Saathi({ navigation, route }: any) {
  const on = useConfig(x => chatbotOn(x.cfg.features)); const module = route?.params?.module === 'hush' ? 'hush' : 'glow';
  const [cid, setCid] = useState<string | null>(null); const [lines, setLines] = useState<Line[]>([]); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null); const [ticket, setTicket] = useState<string | null>(null);
  const [sure, setSure] = useState(false);
  // Nothing is stored until the first question: the conversation starts on the first Send.
  const start = (): Promise<string> => cid ? Promise.resolve(cid) : call<any>('POST', '/assistant/conversations', { module }).then(c => { setCid(c.id); return c.id as string; });
  useEffect(() => { setLines([{ from: 'saathi', text: 'Hi, I’m Saathi, an automated helper. Ask me about your account, privacy, payments or support.' }]); }, [module]);
  useEffect(() => () => { Speech.stop(); }, []);
  const [says, setSays] = useState<number | null>(null);      // the phone's own voice: nothing is sent anywhere
  const speak = (i: number, text: string) => { Speech.stop(); if (says === i) return setSays(null); const end = () => setSays(x => (x === i ? null : x)); setSays(i); Speech.speak(text, { onDone: end, onError: end }); };
  if (!on) return <Screen><Header title={$t("app.screens.Saathi.saathi", "Saathi")} /><Text style={T.small}>{$t("app.screens.Saathi.the_helper_is_turned_off_use_help_or_con", "The helper is turned off. Use Help or Contact support.")}</Text></Screen>;
  const send = () => { const t = txt.trim(); if (!t || busy) return; setBusy(true); setTxt(''); setErr(null); const at = lines.length; setLines(l => [...l, { from: 'user', text: t }]);
    start().then(cid => call<SaathiReply>('POST', `/assistant/conversations/${cid}/messages`, { text: t })).then(r => setLines(l => [...l, { from: 'saathi', text: r.text, articles: r.articles, actions: r.actions, offerHandover: r.offerHandover }]))
      .catch(e => { setLines(l => l.map((x, i) => i === at ? { ...x, notSent: true } : x)); setErr(e?.message ?? 'Not sent. Please try again.'); }).finally(() => setBusy(false)); };
  const handover = () => cid && call<any>('POST', `/assistant/conversations/${cid}/handover`, { consent: true }).then(r => setTicket(r.ticket)).catch(e => setErr(e?.message ?? 'Not passed on. Please try again.'));
  const forget = () => cid && call('DELETE', `/assistant/conversations/${cid}`).then(() => navigation.goBack()).catch(e => setErr(e?.message ?? 'Not deleted.'));
  return <Screen><View testID="saathi">
    <Header title={$t("app.screens.Saathi.saathi", "Saathi")} sub={$t("app.screens.Saathi.automated_helper_answers_from_vibeloop_h", "Automated helper · answers from VibeLoop Help. Never share passwords, OTPs or card numbers.")} />
    {err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]}>{err}</Text> : null}
    {lines.map((l, i) => <Card key={i} style={{ marginBottom: 8, alignSelf: l.from === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%', backgroundColor: l.from === 'user' ? C.surface : undefined }}>
      <Ev motionKey="both.answer_reveal" kind="rise" when={l.from === 'saathi' && i > 0}><Text style={{ color: C.ink }}>{l.text}</Text></Ev>
      {l.from === 'saathi' ? <Btn small kind="ghost" icon="mic" title={says === i ? $t("app.screens.Saathi.stop_reading", "Stop reading") : $t("app.chat.screens.Chats.read_aloud", "Read aloud")} onPress={() => speak(i, l.text)} style={{ marginTop: 6, alignSelf: 'flex-start' }} /> : null}
      {l.notSent ? <Text style={[T.tiny, { color: C.danger }]}>{$t("app.screens.Saathi.not_sent", "Not sent")}</Text> : null}
      {(l.articles ?? []).map(a => <Row key={a.slug} icon="book" title={a.title} onPress={() => navigation.navigate('HelpArticle', { slug: a.slug })} />)}
      {(l.actions ?? []).filter(followable).map(a => <Btn key={a.route} small kind="ghost" title={a.label} onPress={() => navigation.navigate(a.route, { module })} style={{ marginTop: 6 }} />)}
      {l.offerHandover && !ticket ? <Btn small kind="ghost" title={sure ? 'Yes, share this chat with our team' : 'Talk to a person'} onPress={() => (sure ? handover() : setSure(true))} style={{ marginTop: 6 }} /> : null}
    </Card>)}
    {ticket ? <Ev motionKey="both.hand_off_to_a_person" kind="rise"><Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.Saathi.passed_to_our_team_as", "Passed to our team as")} {ticket}. A person will reply in Speak Up.</Text></Ev> : null}
    <Field value={txt} onChangeText={setTxt} placeholder={$t("app.screens.Saathi.ask_about_your_account_privacy_payments", "Ask about your account, privacy, payments…")} maxLength={1000} />
    <Ev motionKey="both.thinking" kind="pop" when={busy} trigger={busy}><Btn title={busy ? 'Sending…' : 'Send'} disabled={busy || !txt.trim()} onPress={send} /></Ev>
    {sure && !ticket ? <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.screens.Saathi.share_this_chat_with_our_team_a_person_w", "Share this chat with our team? A person will read it and reply in Speak Up.")}</Text> : null}
    {cid ? <Btn small kind="ghost" title={$t("app.screens.Saathi.delete_this_conversation", "Delete this conversation")} onPress={forget} style={{ marginTop: 10 }} /> : null}
  </View></Screen>;
}

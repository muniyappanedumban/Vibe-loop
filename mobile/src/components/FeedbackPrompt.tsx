// CAT10K M054.A09: "How is LoopVib for you?" — shows only when the server says it's due (not in your first 2 weeks,
// at most every 90 days, per app). "Not now" counts as an answer so it doesn't nag.
import { vsp } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { Card, Btn, Screen, Header, Chip, Field, Row, useToast } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { flash } from '../lib/flash';
import { pageSideOpen } from '../lib/sides';

const K = 'app.components.FeedbackPrompt.';
/** A note without a name can't be answered: who has a problem now gets to a person from here. */
function AskPerson() {
  const nav = useNavigation<any>();
  return <Btn small title={$t(K + 'ask_person', 'Get help from our team')} icon="chat" style={{ marginTop: 10, alignSelf: 'flex-start' }} onPress={() => nav.navigate('ContactSupport')} />;
}

export function FeedbackPrompt({ app }: { app: 'glow' | 'hush' }) {
  const [due, setDue] = useState(false); const [score, setScore] = useState<number | null>(null); const [note, setNote] = useState(''); const [done, setDone] = useState(false);
  useEffect(() => { if (online()) call<{ due: boolean }>('GET', `/feedback/due?app=${app}`).then(r => setDue(r.due)).catch(() => {}); }, [app]);
  const sky = useSkyline(app); const on = sky ? sky.c.accent : C.violet, off = sky ? sky.c.surface2 : C.line, ink = sky ? sky.c.ink : C.ink;   /* the score dots follow the side the card is on */
  if (!due || !pageSideOpen(app)) return null;      // that side is switched off
  const send = (s: number | null) => call('POST', '/feedback', { app, score: s, note: s ? note : '' }).then(() => (s ? setDone(true) : setDue(false)), (e: any) => (s ? flash(e?.message || $t('app.ux6.not_sent', 'Not sent. Try again.'), 'err') : setDue(false)));      // "Thank you" only when it arrived; "Not now" always closes
  if (done) return <Card style={{ marginBottom: 12 }}><Text style={T.body}>{$t(K + 'thanks_card', 'Thank you. A person on our team reads these.')}</Text>{score && score <= 2 ? <AskPerson /> : null}</Card>;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={[T.h3, sky && { color: sky.c.ink }]}>{app === 'hush' ? $t(K + 'how_hush', 'How is Hush for you?') : $t(K + 'how_glow', 'How is Glow for you?')}</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n =>
        <Pressable key={n} onPress={() => setScore(n)} accessibilityRole="radio" accessibilityState={{ selected: score === n }} accessibilityLabel={`${n} / 5`}
          style={{ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: score === n ? on : off }}>
          <Text style={{ color: score === n ? (sky ? sky.c.onAccent : '#fff') : ink, fontWeight: '700' }}>{n}</Text></Pressable>)}</View>
      {score ? <TextInput value={note} onChangeText={setNote} maxLength={600} placeholder={$t(K + 'note', 'What should we fix or keep? (optional)')} accessibilityLabel={$t(K + 'note', 'What should we fix or keep? (optional)')} style={{ borderWidth: 1, borderColor: sky ? sky.c.line : C.line, borderRadius: 10, padding: vsp(8), marginBottom: 8, color: ink }} /> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        <Btn small title={$t(K + 'send', 'Send')} disabled={!score} onPress={() => send(score)} /><Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => send(null)} /></View>
    </Card>
  );
}

/** UX gap 12 (features.feedbackAnytime, OFF): the same 1 to 5 and a note, whenever the person wants to tell us (Settings, Help). Feeds POST /feedback/anytime,
 *  which lands with the survey's answers (no name). Three a week; the server says so plainly. */
export function SendFeedback({ route }: any) {
  const [app, setApp] = useState<'glow' | 'hush'>(route?.params?.app === 'hush' ? 'hush' : 'glow'); const [score, setScore] = useState<number | null>(null);
  const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [done, setDone] = useState(false); const { toast, show } = useToast();
  const send = async () => {
    if (busy || !score) return; if (!online()) return show($t(K + 'offline', 'You are offline. Try again when you are back online.'), 'err');
    setBusy(true);
    try { await call('POST', '/feedback/anytime', { app, score, note: note.trim() }); setDone(true); }
    catch (e: any) { show(e?.message ?? $t(K + 'not_sent', 'Not sent. Try again.'), 'err'); }
    finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Send feedback')} sub={$t(K + 'sub', 'Tell us what to fix or keep')} />
    {done ? <Card><Text style={T.h3}>{$t(K + 'thanks', 'Thank you')}</Text><Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'thanks_sub', 'Your note reached our team, without your name. For help with a problem, contact support instead.')}</Text>
      <AskPerson />
      <Btn small kind="ghost" title={$t(K + 'another', 'Send another')} style={{ marginTop: 10, alignSelf: 'flex-start' }} onPress={() => { setDone(false); setScore(null); setNote(''); }} /></Card> : <>
      <Card>
        <Text style={T.h3} accessibilityRole="header">{$t(K + 'which', 'Which part?')}</Text>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>{(['glow', 'hush'] as const).filter(a => pageSideOpen(a)).map(a => <Chip key={a} label={a === 'glow' ? 'Glow' : 'Hush'} active={app === a} onPress={() => setApp(a)} />)}</View>
        <Text style={[T.h3, { marginTop: 14 }]} accessibilityRole="header">{$t(K + 'how', 'How is it for you?')}</Text>
        <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n =>
          <Pressable key={n} onPress={() => setScore(n)} accessibilityRole="radio" accessibilityState={{ selected: score === n }} accessibilityLabel={`${n} / 5`}
            style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: score === n ? C.violet : C.line }}>
            <Text style={{ color: score === n ? '#fff' : C.ink, fontWeight: '700' }}>{n}</Text></Pressable>)}</View>
        <Field label={$t(K + 'note', 'What should we fix or keep? (optional)')} value={note} onChangeText={setNote} multiline maxLength={600} />
        <Text style={[T.tiny, { color: C.inkSoft, textAlign: 'right' }]}>{note.length}/600</Text>
      </Card>
      <Btn title={busy ? $t(K + 'sending', 'Sending…') : $t(K + 'send', 'Send')} icon="send" disabled={busy || !score} onPress={send} style={{ marginTop: 12 }} />
      <Text style={[T.small, { marginTop: 10, color: C.inkSoft }]}>{$t(K + 'no_name', 'Your note is kept without your name. Never write a password or a code here.')}</Text>
    </>}
  </Screen>{toast}</View>;
}

/** Settings and Help: Send feedback and Messages from LoopVib (UX gaps 10 and 12). Nothing at all while both switches are off. */
export function TellUsRows({ navigation, app = 'glow', dark }: { navigation: any; app?: 'glow' | 'hush'; dark?: boolean }) {
  const fb = useSwitch('feedbackAnytime'), past = useSwitch('pastAnnouncements');
  if (!fb && !past) return null;
  return <Card dark={dark} style={{ marginBottom: 12 }}>
    {fb ? <Row icon="spark" title={$t('app.components.FeedbackPrompt.row_feedback', 'Send feedback')} sub={$t('app.components.FeedbackPrompt.row_feedback_sub', 'Tell us what to fix or keep, any time')} onPress={() => navigation.navigate('SendFeedback', { app })} /> : null}
    {past ? <Row icon="bell" title={$t('app.components.FeedbackPrompt.row_past', 'Messages from LoopVib')} sub={$t('app.components.FeedbackPrompt.row_past_sub', 'Announcements you saw before')} onPress={() => navigation.navigate('PastAnnouncements')} /> : null}
  </Card>;
}

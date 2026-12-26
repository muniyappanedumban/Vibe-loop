// Voice mode (ideas26 #2, voiceMode + voiceSearch, OFF): hold, speak, and RAJI does it after a yes: call, message, search, post, or read what is new.
// The phone makes the words itself; no sound leaves it, and nothing is sent or called before the person said or tapped yes.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import * as Speech from 'expo-speech';
import { t as $t, useShownLang, useSwitch } from '../lib/config';
import { useStore } from '../store/useStore';
import { visibleNotices } from '../lib/counts';
import { useVaultForCounts } from '../chat/vault';
import { chat } from '../chat/useChat';
import { SpeakToSearch } from '../components/SpeakToSearch';
import { useFriends } from '../screens/planShare';
import { Btn, Card } from '../components/UI';
import { C, R, S, T } from '../theme/tokens';
import { fits, orderOf, pickOf, saidNo, saidYes, type Order } from './rules';
import { Head, Note, Page, useDo, wrap } from './kit';

const K = 'app.ideas.VoiceMode.'; type F = { id: string; name: string; handle: string };
type Step = { ask: 'which'; order: Order; list: F[] } | { ask: 'yes'; order: Order; who?: F } | null;

export function VoiceMode({ navigation }: any) {
  const lang = useShownLang(); const { list } = useFriends(true); const { run, busy, toast } = useDo(); const calls = useSwitch('calls'); const [heard, setHeard] = useState(''); const [says, setSays] = useState(''); const [step, setStep] = useState<Step>(null); const live = useRef(true); const notices = useStore(x => x.notices), vault = useVaultForCounts();
  useEffect(() => { live.current = true; return () => { live.current = false; Speech.stop(); }; }, []);
  const tell = (t: string) => { if (!live.current) return; setSays(t); Speech.stop(); Speech.speak(t, { language: `${lang}-IN` }); };
  const sure = (order: Order, who?: F) => { setStep({ ask: 'yes', order, who }); const n = who?.name ?? '';
    tell(order.do === 'call' ? $t(K + 'sure_call', 'Call {name}? Say yes.').replace('{name}', n) : order.do === 'message' ? $t(K + 'sure_msg', 'Send to {name}: {text}. Say yes.').replace('{name}', n).replace('{text}', order.text ?? '') : $t(K + 'sure_post', 'Open a new post with these words? Say yes.')); };
  const go = (o: Order, who?: F) => { setStep(null); Speech.stop();
    if (o.do === 'call' && who) navigation.navigate('Call', { peer: who, media: 'audio' }); else if (o.do === 'post') navigation.navigate('NewPost', { text: o.text });
    else if (o.do === 'message' && who) run(async () => { const c = await chat.newConv([who.id]); await chat.send(c.id, { text: o.text ?? '' }); }, undefined, () => tell($t(K + 'sent', 'Sent to {name}.').replace('{name}', who.name))); };
  const find = (o: Order) => { const l = fits(o.who ?? '', (list ?? []) as F[]); if (!l.length) { setStep(null); tell($t(K + 'nobody', 'I did not find {name} in your friends.').replace('{name}', o.who ?? '')); }
    else if (l.length === 1) sure(o, l[0]); else { setStep({ ask: 'which', order: o, list: l }); tell(`${$t(K + 'which', 'Which one?')} ${l.map((f, i) => `${i + 1}, ${f.name}`).join('. ')}`); } };
  const read = () => { const l = visibleNotices(notices as any[], vault).filter((x: any) => !x.read).slice(0, 5); tell(l.length ? l.map((x: any) => [x.title, x.body].filter(Boolean).join('. ')).join('. ') : $t(K + 'nothing', 'Nothing new.')); };      // a locked chat's notice is not among them
  const hear = (w: string) => { setHeard(w);
    if (step?.ask === 'which') { const i = pickOf(w, step.list.map(f => f.name)); if (i >= 0) return sure(step.order, step.list[i]); if (saidNo(w)) { setStep(null); return tell($t(K + 'ok', 'All right.')); } return tell($t(K + 'say_number', 'Say 1 or 2.')); }
    if (step?.ask === 'yes') { if (saidYes(w)) return go(step.order, step.who); if (saidNo(w)) { setStep(null); return tell($t(K + 'ok', 'All right.')); } }
    const o = orderOf(w);
    if (o.do === 'call' && !calls) return tell($t(K + 'no_calls', 'Calls are switched off now.')); if (o.do === 'call' || o.do === 'message') return find(o); if (o.do === 'search') { setStep(null); return navigation.navigate('Search', { q: o.text }); }
    if (o.do === 'post') return sure(o); if (o.do === 'read') { setStep(null); return read(); } setStep(null); if (o.do === 'stop') { Speech.stop(); return; }
    tell($t(K + 'unclear', 'I did not get that. Say for example: call Amma.')); };
  return <Page title={$t(K + 'title', 'Voice mode')} sub={$t(K + 'sub', 'Use LoopVib without typing')} toast={toast}>
    <Card style={{ gap: S.sm, alignItems: 'center' }}>{heard ? <><Note>{$t(K + 'you_said', 'You said')}</Note><Text style={[T.h3, { textAlign: 'center' }]}>{heard}</Text></> : null}{says ? <Text accessibilityLiveRegion="polite" style={[T.body, { textAlign: 'center' }]}>{says}</Text> : null}
      {step?.ask === 'which' ? step.list.map((f, i) => <Pressable key={f.id} accessibilityRole="button" accessibilityLabel={`${i + 1}, ${f.name}`} onPress={() => sure(step.order, f)} style={{ alignSelf: 'stretch', padding: S.md, borderRadius: R.md, borderWidth: 1, borderColor: C.line }}><Text style={T.h3}>{i + 1}  {f.name}</Text></Pressable>) : null}
      {step?.ask === 'yes' ? <View style={wrap}><Btn title={$t(K + 'yes', 'Yes')} disabled={busy} onPress={() => go(step.order, step.who)} /><Btn kind="ghost" title={$t(K + 'no', 'No')} onPress={() => { setStep(null); Speech.stop(); }} /></View> : null}
      <SpeakToSearch say={{ label: $t(K + 'hold', 'Hold and speak'), max: 300 }} onWords={hear} /><Text style={T.body}>{$t(K + 'hold', 'Hold and speak')}</Text><Note>{$t(K + 'phone_words', 'If there is no microphone here, this phone cannot turn speech into words by itself.')}</Note></Card>
    <Card style={{ gap: S.xs }}><Head>{$t(K + 'try', 'You can say')}</Head>{[$t(K + 'ex_call', 'Call Amma'), $t(K + 'ex_msg', 'Message Arun that I am late'), $t(K + 'ex_search', 'Search idli recipe'), $t(K + 'ex_post', 'Post good morning Salem'), $t(K + 'ex_read', 'Read')].map(x => <Text key={x} style={T.body}>{x}</Text>)}</Card>
    <Note>{$t(K + 'asks', 'RAJI always asks before it calls, sends or posts. No sound leaves this phone.')}</Note></Page>;
}

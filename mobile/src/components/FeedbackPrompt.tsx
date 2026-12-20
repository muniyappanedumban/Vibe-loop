// CAT10K M054.A09: "How is LoopVib for you?" — shows only when the server says it's due (not in your first 2 weeks,
// at most every 90 days, per app). "Not now" counts as an answer so it doesn't nag.
import { vsp } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput } from 'react-native';
import { C, T } from '../theme/tokens';
import { Card, Btn } from './UI';
import { call, online } from '../lib/api';
import { pageSideOpen } from '../lib/sides';

export function FeedbackPrompt({ app }: { app: 'glow' | 'hush' }) {
  const [due, setDue] = useState(false); const [score, setScore] = useState<number | null>(null); const [note, setNote] = useState(''); const [done, setDone] = useState(false);
  useEffect(() => { if (online()) call<{ due: boolean }>('GET', `/feedback/due?app=${app}`).then(r => setDue(r.due)).catch(() => {}); }, [app]);
  const sky = useSkyline(app); const on = sky ? sky.c.accent : C.violet, off = sky ? sky.c.surface2 : C.line, ink = sky ? sky.c.ink : C.ink;   /* the score dots follow the side the card is on */
  if (!due || !pageSideOpen(app)) return null;      // that side is switched off
  const send = (s: number | null) => call('POST', '/feedback', { app, score: s, note: s ? note : '' }).catch(() => {}).finally(() => (s ? setDone(true) : setDue(false)));
  if (done) return <Card style={{ marginBottom: 12 }}><Text style={T.body}>Thank you — a person on our team reads these.</Text></Card>;
  return (
    <Card style={{ marginBottom: 12 }}>
      <Text style={[T.h3, sky && { color: sky.c.ink }]}>How is {app === 'hush' ? 'Hush' : 'Glow'} for you?</Text>
      <View style={{ flexDirection: 'row', gap: 8, marginVertical: 8 }}>{[1, 2, 3, 4, 5].map(n =>
        <Pressable key={n} onPress={() => setScore(n)} accessibilityRole="radio" accessibilityState={{ selected: score === n }} accessibilityLabel={`${n} out of 5`}
          style={{ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: score === n ? on : off }}>
          <Text style={{ color: score === n ? (sky ? sky.c.onAccent : '#fff') : ink, fontWeight: '700' }}>{n}</Text></Pressable>)}</View>
      {score ? <TextInput value={note} onChangeText={setNote} maxLength={600} placeholder="Anything we should fix or keep? (optional)" style={{ borderWidth: 1, borderColor: sky ? sky.c.line : C.line, borderRadius: 10, padding: vsp(8), marginBottom: 8, color: ink }} /> : null}
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Btn small title="Send" disabled={!score} onPress={() => send(score)} /><Btn small kind="ghost" title="Not now" onPress={() => send(null)} /></View>
    </Card>
  );
}

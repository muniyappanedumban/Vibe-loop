// A quiz the person wrote, played on this phone: tap an answer, see the right one, then the score. Nothing is sent or kept.
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card } from './UI';
import { Fx, useMotion } from '../lib/motion';
import { t as $t } from '../lib/config';
import type { Question } from '../lib/storyKinds';

const K = 'app.components.StoryQuizPlay.';
export function StoryQuizPlay({ questions, onClose }: { questions: Question[]; onClose: () => void }) {
  const [at, setAt] = useState(0); const [pick, setPick] = useState<number | null>(null); const [good, setGood] = useState(0); const mo = useMotion('glow.poll_winner');
  const q = questions[at]; const n = questions.length;
  if (!q) return <Card style={{ marginTop: S.md }}><Fx on={mo} kind="pop" trigger={at}><Text style={T.h2} accessibilityLiveRegion="polite">{$t(K + 'score', '{a} of {b} right').replace('{a}', String(good)).replace('{b}', String(n))}</Text></Fx>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn small title={$t(K + 'again', 'Play again')} onPress={() => { setAt(0); setPick(null); setGood(0); }} /><Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} /></View></Card>;
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.small}>{$t(K + 'where', 'Question {a} of {b}').replace('{a}', String(at + 1)).replace('{b}', String(n))}</Text><Text style={[T.h3, { marginVertical: S.sm }]}>{q.q}</Text>
    {q.answers.map((a, i) => { const right = pick !== null && i === q.right, bad = pick === i && i !== q.right;
      return <Pressable key={i} disabled={pick !== null} accessibilityRole="button" accessibilityState={{ disabled: pick !== null, selected: pick === i }} accessibilityLabel={right ? `${a}. ${$t(K + 'right', 'Right')}` : bad ? `${a}. ${$t(K + 'wrong', 'Not this one')}` : a}
        onPress={() => { setPick(i); if (i === q.right) setGood(g => g + 1); }} style={{ minHeight: 48, justifyContent: 'center', borderWidth: right || bad ? 2 : 1, borderColor: right ? C.violet : bad ? C.danger : C.line, borderRadius: 14, paddingHorizontal: vsp(14), paddingVertical: vsp(8), marginTop: 8 }}>
        <Text style={[T.body, right && { fontWeight: '800' }]}>{a}</Text>{right || bad ? <Text style={[T.small, { color: bad ? C.danger : C.violet }]}>{right ? $t(K + 'right', 'Right') : $t(K + 'wrong', 'Not this one')}</Text> : null}</Pressable>; })}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{pick !== null ? <Btn small title={at + 1 < n ? $t(K + 'next', 'Next question') : $t(K + 'finish', 'See the score')} onPress={() => { setAt(at + 1); setPick(null); }} /> : null}<Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} /></View>
  </Card>;
}

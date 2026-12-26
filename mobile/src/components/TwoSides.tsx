// A question with two answers in the LoopVib look (features.loopLook; package of 27 Dec, tool "vote"): two halves, blue and yellow, that move apart with the votes. Any other poll, and look off: the rows as they were (children).
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { halves, twoSided, widths, type Side } from '../lib/twoSides';
import { vfs } from '../theme/tokens';

export function TwoSides({ poll, onVote, busy = false, children }: { poll: { options: Side[]; myVote?: number | null; quiz?: unknown }; onVote: (i: number) => void; busy?: boolean; children: React.ReactNode }) {
  const on = useSwitch('loopLook'); if (!on || !twoSided(poll)) return <>{children}</>;
  const [a, b] = poll.options, my = poll.myVote ?? null, pct = halves(a.votes || 0, b.votes || 0), w = my === null ? [50, 50] : widths(pct);
  return <View style={{ flexDirection: 'row', gap: 4, minHeight: 150, borderRadius: 24, overflow: 'hidden', opacity: busy ? 0.6 : 1 }}>{[a, b].map((o, i) => { const ink = i ? '#1C1200' : '#FFFFFF'; return <Pressable key={i} disabled={busy} onPress={() => onVote(i)} accessibilityRole="button" accessibilityState={{ selected: my === i, disabled: busy, busy }}
    accessibilityLabel={`${$t('app.poll.vote_for', 'Vote for {a}').replace('{a}', o.text)}. ${o.votes || 0}`} style={{ flex: w[i], alignItems: 'center', justifyContent: 'center', padding: 8, backgroundColor: i ? '#FFB21E' : '#2A66FA', borderWidth: my === i ? 4 : 0, borderColor: ink }}>
    <Text style={{ color: ink, fontSize: vfs(17), fontWeight: '800', textAlign: 'center' }}>{o.text}</Text>{my !== null ? <Text style={{ color: ink, fontSize: vfs(15), fontWeight: '600', marginTop: 4 }}>{`${pct[i]}% · ${o.votes || 0}`}</Text> : null}</Pressable>; })}</View>;
}

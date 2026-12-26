// L1648 (features.moodTimeline, OFF): week by week, the moods you tag your own Drops with. Only your own Drops, counts only.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { topMoods, weekRows, type MoodTimeline } from '../lib/moodTimeline';
import { C, S, T } from '../theme/tokens';
import { Card } from './UI';

const SHADES = [C.violet, C.pink, C.tangerine, C.ink2];

export function MoodTimelineCard() {
  const on = useSwitch('moodTimeline');
  const [d, setD] = useState<MoodTimeline | null>(null); const [err, setErr] = useState(false);
  useEffect(() => { setD(null); setErr(false); if (on) call<MoodTimeline>('GET', '/me/moods/timeline?weeks=12').then(setD).catch(() => setErr(true)); }, [on]);
  if (!on) return null;
  const shown = d ? topMoods(d) : []; const rows = d ? weekRows(d, shown) : [];
  return (
    <Card style={{ marginBottom: S.md, gap: S.xs }}>
      <Text style={T.h3}>{$t('app.components.MoodTimelineCard.title', 'My moods over time')}</Text>
      {err ? <Text style={T.small}>{$t('app.components.MoodTimelineCard.failed', 'Your moods didn’t load. Try again later.')}</Text>
        : !d ? <Text style={T.small}>{$t('app.components.MoodTimelineCard.loading', 'Loading')}</Text>
        : !rows.length ? <Text style={T.small}>{$t('app.components.MoodTimelineCard.none', 'Tag a Drop with a mood to start your timeline.')}</Text>
        : <View style={{ gap: S.xs }}>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
              {shown.map((m, i) => <Text key={m} style={T.small}><Text style={{ color: SHADES[i] }}>■ </Text>{m}</Text>)}
            </View>
            {rows.map(r => (
              <View key={r.week} accessible accessibilityLabel={`${sayWith($t('app.components.MoodTimelineCard.week_of', 'Week of {x}'), date(new Date(r.week), { day: 'numeric', month: 'short' }))}: ${r.top}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
                <Text style={[T.small, { width: 64 }]}>{date(new Date(r.week), { day: 'numeric', month: 'short' })}</Text>
                <View style={{ flex: 1, flexDirection: 'row', height: 10, borderRadius: 5, overflow: 'hidden', backgroundColor: C.line }}>
                  {r.parts.map((p, i) => p.share > 0 ? <View key={p.mood} style={{ flex: p.share, backgroundColor: SHADES[i] }} /> : null)}
                  <View style={{ flex: Math.max(0, 1 - r.parts.reduce((a, p) => a + p.share, 0)) }} />
                </View>
              </View>
            ))}
          </View>}
    </Card>
  );
}

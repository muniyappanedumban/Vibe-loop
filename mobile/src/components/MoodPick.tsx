import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Chip } from './UI';
import { SKIES, pickLens, type Sky } from '../lib/moodPick';
/** M16: one tap picks a look from the mood, the hour and (if tapped) the weather. The person can change it like any other look. */
export function MoodPick({ mood, lens, allowed, onPick }: { mood: string; lens: string; allowed: string[]; onPick: (key: string) => void }) {
  const on = useConfig(s => (s.cfg.features as any).moodPick === true); const [sky, setSky] = useState<Sky>(null); const [none, setNone] = useState(false); const shown = useRef<string[]>([]);
  useEffect(() => { shown.current = []; }, [mood, sky]);
  if (!on) return null;
  const pick = (s: Sky) => { const past = s === sky ? shown.current : []; const k = pickLens(mood, new Date().getHours(), s, allowed, [...past, lens]); setNone(!k); if (!k) return;
    shown.current = past.includes(k) ? [k] : [...past, k]; onPick(k); };
  return <View style={{ marginBottom: S.sm }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      <Chip label={$t("app.components.MoodPick.pick", "Pick a look for me")} onPress={() => pick(sky)} />
      {SKIES.map(x => <Chip key={x.key} label={x.label} active={sky === x.key} onPress={() => { const s = sky === x.key ? null : x.key; setSky(s); pick(s); }} />)}
    </View>
    <Text style={[T.small, { marginTop: S.xs }]}>{none ? $t("app.components.MoodPick.none", "None of the looks for this mood are switched on.") : $t("app.components.MoodPick.why", "From your mood and the time of day. Tap the weather to add it.")}</Text>
  </View>;
}

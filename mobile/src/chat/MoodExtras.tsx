// L184 (register): share a Mood into a chat (features.sharedMoods, OFF) and insights on my Moods (features.moodInsights, OFF).
// The server decides who may see a shared Mood, for each reader; insights are counts only, never names.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useFeature } from '../lib/config';
import { S } from '../theme/tokens';
import { CBtn, CCard, ct } from './ui';

export function MoodShareButton({ id, title, navigation }: { id: string; title?: string; navigation: any }) {
  const on = useFeature('sharedMoods');
  if (!on || !online()) return null;
  return <CBtn small kind="ghost" title={$t('app.chat.MoodExtras.share', 'Share to a chat')} onPress={() => navigation.navigate('ShareToChat', { type: 'mood', id, title })} />;
}

type Insights = { moods: { id: string; at: number; kind: string; views: number | null; reactions: number }[]; views: number | null; reactions: number; moji: Record<string, number>; viewsHidden: boolean };

export function MoodInsightsCard() {
  const on = useFeature('moodInsights');
  const [d, setD] = useState<Insights | null>(null); const [err, setErr] = useState(false);
  useEffect(() => { setD(null); setErr(false); if (on && online()) call<Insights>('GET', '/me/moods/insights').then(setD).catch(() => setErr(true)); }, [on]);
  if (!on || !online()) return null;
  return (
    <CCard style={{ marginBottom: S.md, gap: S.xs }}>
      <Text style={ct.h3}>{$t('app.chat.MoodExtras.insights', 'Mood insights')}</Text>
      {err ? <Text style={ct.small}>{$t('app.chat.MoodExtras.failed', 'Insights didn’t load. Pull to try again.')}</Text>
        : !d ? <Text style={ct.small}>{$t('app.chat.MoodExtras.loading', 'Loading')}</Text>
        : !d.moods.length ? <Text style={ct.small}>{$t('app.chat.MoodExtras.none', 'Post a Mood to see who reacts to it.')}</Text>
        : <View style={{ gap: S.xs }}>
            <Text style={ct.small}>{d.viewsHidden ? $t('app.chat.MoodExtras.views_hidden', 'Views are hidden while you don’t share what you see.') : `${$t('app.chat.MoodExtras.views', 'Views')}: ${d.views ?? 0}`}</Text>
            <Text style={ct.small}>{`${$t('app.chat.MoodExtras.reactions', 'Reactions')}: ${d.reactions}`}</Text>
            <Text style={ct.small}>{`${$t('app.chat.MoodExtras.moods', 'Moods counted')}: ${d.moods.length}`}</Text>
          </View>}
    </CCard>
  );
}

// How the first 3 seconds of one's own post did (openingResults, OFF; server post_insights._opening): shares in steps of 5, from 50 people on, against
// one's own last posts of the same kind, and ONE thing to try next. The numbers are the app's own view reports; nothing here is a promise.
import React from 'react';
import { Text, View } from 'react-native';
import { S, T, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { Card } from './UI';

const K = 'app.components.OpeningCard.';
export type OpeningResult = { people: number | string; need?: number; stayed?: number; finished?: number; usual?: { stayed: number; finished?: number }; next?: 'first_picture' | 'after_start' | 'words' | 'ask' | 'good' };

export const stayedLabel = () => $t(K + 'stayed', 'Stayed past 3 seconds');
const NEXT: Record<NonNullable<OpeningResult['next']>, () => string> = {
  first_picture: () => $t(K + 'n_picture', 'Most people leave in the first 3 seconds. Next time change the first picture, then the first line.'),
  after_start: () => $t(K + 'n_after', 'They stay at first and leave before the end. The line after the start should give what the start promised, and the video can be shorter.'),
  words: () => $t(K + 'n_words', 'People who see it stay. Few people see it: say in the caption, in their words, what it is about.'),
  ask: () => $t(K + 'n_ask', 'Many watch, few do anything. Say who it is for, and ask for one thing at the end.'),
  good: () => $t(K + 'n_good', 'This start works. Make another one like it.'),
};

export function OpeningCard({ o }: { o: OpeningResult }) {
  const row = (l: string, v: number, usual?: number) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 8, paddingVertical: vsp(6) }}>
    <Text style={[T.body, { flex: 1 }]}>{l}</Text><Text style={T.body}>{v}%{usual === undefined ? '' : ` (${$t(K + 'usual', 'usually {n}%').replace('{n}', String(usual))})`}</Text></View>;
  return <Card style={{ marginBottom: S.sm }}><View testID="opening-card"><Text style={T.h3}>{$t(K + 'title', 'The first 3 seconds')}</Text>
    {o.stayed === undefined ? <Text style={T.small}>{$t(K + 'wait', 'You see this once {n} people have watched.').replace('{n}', String(o.need ?? 50))}</Text> : <>
      {row(stayedLabel(), o.stayed, o.usual?.stayed)}{o.finished === undefined ? null : row($t(K + 'finished', 'Watched to the end'), o.finished, o.usual?.finished)}
      {o.next ? <Text style={[T.small, { marginTop: vsp(4) }]}>{NEXT[o.next]()}</Text> : null}</>}
  </View></Card>;
}

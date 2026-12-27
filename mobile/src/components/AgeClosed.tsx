// An age for each section (features.sectionAge, OFF): said at the top of the Create page, before anything is made, and with the way on when only the date of birth is missing.
import React from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card } from './UI';
import { BirthDateCard } from './BirthDateCard';
import { loadConfig, t as $t, useConfig } from '../lib/config';
import { online } from '../lib/api';

/** The age this person would need to post (glow) or to share a story (blink), or null. The server decides and refuses by itself too. */
export const useAgeClosed = (story: boolean): number | null => { const n = useConfig(c => (c.cfg as any).ageClosed?.[story ? 'blink' : 'glow']); return online() && typeof n === 'number' ? n : null; };
export const ageWords = (age: number) => $t('app.components.AgeClosed.closed', 'This is for people who are {n} or older.').replace('{n}', String(age));
export function AgeClosed({ age, show }: { age: number; show: (m: string, k?: 'ok' | 'err') => void }) {
  return <>
    <Card style={{ marginBottom: S.sm }}><Text style={T.body} accessibilityRole="alert">{ageWords(age)}</Text>
      <Text style={T.small}>{$t('app.components.AgeClosed.why', 'It opens when your account shows that you are old enough.')}</Text></Card>
    <BirthDateCard show={show} saved={() => { void loadConfig(); }} />
  </>;
}

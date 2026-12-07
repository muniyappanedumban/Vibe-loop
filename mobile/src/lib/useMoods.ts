import { useMemo } from 'react';
import { useConfig } from './config';
import { moodList } from './moodList';
export const useMoods = () => { const sent = useConfig(s => (s.cfg as any).moods); return useMemo(() => moodList(sent), [sent]); };

import React, { useEffect, useRef, useState } from 'react';
import { Text } from 'react-native';
import { maskBirth } from '../lib/birthDate';
import { t as $t } from '../lib/config';
import { date } from '../lib/locale';
import { showIsoDate, toIsoDate } from '../lib/whenField';
import { T } from '../theme/tokens';
import { Field } from './UI';

/** One day, typed the Indian way (DD-MM-YYYY, the dashes come by themselves). The page gets YYYY-MM-DD as before; while it isn't a real date, what was typed. */
export function DayField({ label, value, onDay, placeholder }: { label: string; value: string; onDay: (iso: string) => void; placeholder?: string }) {
  const [typed, setTyped] = useState(showIsoDate(value)), sent = useRef(value); const iso = toIsoDate(typed);
  useEffect(() => { if (value !== sent.current) { sent.current = value; setTyped(showIsoDate(value)); } }, [value]);
  const put = (s: string) => { const v = maskBirth(s); setTyped(v); sent.current = toIsoDate(v) ?? v; onDay(sent.current); };
  return <><Field label={label} value={typed} onChangeText={put} keyboardType="number-pad" maxLength={10} placeholder={placeholder ?? 'DD-MM-YYYY'} />
    {iso ? <Text style={T.small}>{date(Date.parse(`${iso}T12:00:00+05:30`), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</Text>
      : typed.length === 10 ? <Text style={T.small} accessibilityLiveRegion="polite">{$t('app.day.none', 'That date doesn’t exist')}</Text> : null}</>;
}

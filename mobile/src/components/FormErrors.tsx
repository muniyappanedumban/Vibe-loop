// CAT10K M093.A04 form error summary (vibeloop4): when the server rejects a form, list every problem at the top in plain
// words (and announce it to screen readers), instead of one generic "Request failed". Reads the 422 `detail` list
// (field + message) or the plain-text detail; nothing invented.
import React from 'react';
import { View, Text } from 'react-native';
import { useCatalogOn, itemId } from '../lib/catalog10k';

const FIELD = (loc: any[]) => String(loc?.filter(x => x !== 'body').join(' › ') || 'Form').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/^./, c => c.toUpperCase());
export function formErrors(e: any): string[] {
  const d = e?.body?.detail ?? e?.detail;
  if (Array.isArray(d)) return d.map((x: any) => `${FIELD(x.loc)}: ${String(x.msg ?? '').replace(/^Value error, /, '')}`);
  if (typeof d === 'string') return [d];
  return e?.message ? [e.message] : [];
}

export function FormErrors({ error }: { error: any }) {
  const on = useCatalogOn(itemId(93, 4, 1), 'glow');
  const list = error ? formErrors(error) : [];
  if (!list.length) return null;
  return (
    <View accessibilityRole="alert" accessibilityLiveRegion="assertive" style={{ backgroundColor: '#FDECEC', borderRadius: 12, padding: 12, marginVertical: 8, borderWidth: 1, borderColor: '#F3B4B4' }}>
      <Text style={{ color: '#8A1C1C', fontWeight: '800', marginBottom: 4 }}>{on && list.length > 1 ? `Please fix ${list.length} things:` : 'Please fix this:'}</Text>
      {(on ? list : list.slice(0, 1)).map((m, i) => <Text key={i} style={{ color: '#8A1C1C' }}>• {m}</Text>)}
    </View>
  );
}

// The source and its date under an answer of RAJI (features.rajiSources, OFF; server raji_trust.py). When two do not agree both stand here.
import React from 'react';
import { Linking, View } from 'react-native';
import { t as $t } from '../lib/config';
import { openRoute } from '../lib/guard';
import { date } from '../lib/locale';
import { sourceDoor, type Source } from '../lib/rajiTrust';
import { Btn } from './UI';
import { Text } from '../screens/rjiKit';
import { useSkyline } from '../theme/skylineHooks';
import { C, S, T } from '../theme/tokens';

export function RajiSources({ items, agree, unsourced }: { items?: Source[]; agree?: boolean; unsourced?: boolean }) {
  const sky = useSkyline('glow'); const ink = sky?.c.ink ?? C.ink, soft = sky?.c.inkSoft ?? C.inkSoft, line = sky?.c.line ?? C.line;
  if (unsourced) return <Text style={[T.small, { color: soft, marginTop: S.xs }]}>{$t('app.components.RajiSources.none', 'RAJI wrote this by itself, without a source. Please check it.')}</Text>;
  if (!items?.length) return null;
  const open = (s: Source) => { const d = sourceDoor(s); if (!d) return; if ('url' in d) Linking.openURL(d.url).catch(() => {}); else openRoute(d.route, d.params as any); };
  return <View style={{ marginTop: S.sm }}>
    <Text accessibilityRole="header" style={[T.small, { color: soft, fontWeight: '700' }]}>{agree === false ? $t('app.components.RajiSources.differ', 'Two sources that do not agree') : $t('app.components.RajiSources.title', 'Where this comes from')}</Text>
    {items.map((s, i) => <View key={i} style={{ marginTop: S.xs, paddingTop: S.xs, borderTopWidth: 1, borderTopColor: line }}>
      <Text style={[T.small, { color: ink, fontWeight: '700' }]}>{s.title}</Text>
      <Text style={[T.small, { color: soft }]}>{[s.site, s.at ? (s.kind === 'site' && !s.dated ? $t('app.components.RajiSources.read', 'read on {d}') : '{d}').replace('{d}', date(s.at)) : $t('app.components.RajiSources.nodate', 'no date')].filter(Boolean).join(' · ')}</Text>
      {agree === false || items.length > 1 ? <Text style={[T.small, { color: ink }]}>{$t('app.components.RajiSources.says', 'Says: {w}').replace('{w}', s.says)}</Text> : null}
      {sourceDoor(s) ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.xs }} title={$t('app.components.RajiSources.open', 'Open')} onPress={() => open(s)} /> : null}</View>)}
    {agree === false ? <Text style={[T.small, { color: soft, marginTop: S.xs }]}>{items.some(s => s.kind === 'shop') ? $t('app.components.RajiSources.ask_shop', 'RAJI is not sure. Please ask the shop.') : $t('app.components.RajiSources.ask', 'RAJI is not sure. Please read both, or ask our team under Help.')}</Text> : null}
  </View>;
}

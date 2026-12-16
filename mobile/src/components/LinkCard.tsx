import { Ev } from '../lib/motionEvent';
// Share a link: what the page says about itself, shown before posting (features.linkPreviews, OFF). Our server reads the page; words only,
// because loading the page's picture here would tell that site about this phone.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';

type P = { domain: string; title: string | null; description: string | null; siteName: string | null };
export function LinkCard({ url }: { url: string }) {
  const on = useSwitch('linkPreviews'); const [p, setP] = useState<P | 'busy' | string | null>(null); const u = url.trim();
  useEffect(() => {
    setP(null); if (!on || !/^https:\/\/[^\s/]+\.[^\s/]{2,}/i.test(u)) return;
    let live = true; const t = setTimeout(() => { setP('busy'); call<P>('GET', `/link-preview?url=${encodeURIComponent(u)}`).then(x => { if (live) setP(x); }).catch(e => { if (live) setP(String(e.message ?? '')); }); }, 800);
    return () => { live = false; clearTimeout(t); };
  }, [on, u]);
  if (!p) return null;
  if (typeof p === 'string') return <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{p === 'busy' ? $t('app.components.LinkCard.busy', 'Looking at the page…') : $t('app.components.LinkCard.none', 'No preview for this link. You can still post it.')}</Text>;
  return <Ev motionKey="hush.link_preview" kind="rise"><Card style={{ marginTop: S.sm, marginBottom: S.sm }}>
    <Text style={T.tiny}>{p.siteName || p.domain}</Text>
    <Text style={T.h3} numberOfLines={2}>{p.title || p.domain}</Text>
    {p.description ? <Text style={[T.small, { marginTop: S.xs }]} numberOfLines={3}>{p.description}</Text> : null}
  </Card></Ev>;
}

import { Ev } from '../lib/motionEvent';
// Share a link: what the page says about itself, shown before posting (features.linkPreviews, OFF). Our server reads the page; words only,
// because loading the page's picture here would tell that site about this phone.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Card } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';

type Item = { id: string; title: string; price: number; currency: string };
/** The name and price of a product when the link is one of our own Shop (features.linkShopPrice, OFF); null for every other link, which is then never asked about. */
export function useShopPrice(url?: string | null): Item | null {
  const on = useSwitch('linkShopPrice'); const u = (url ?? '').trim(), ours = on && /^https:\/\/\S+[?&]s=ShopProduct(&|$)/.test(u); const [it, setIt] = useState<Item | null>(null);
  useEffect(() => { setIt(null); if (!ours) return; let live = true; const t = setTimeout(() => { call<{ product: Item | null }>('GET', `/me/links/shop-price?url=${encodeURIComponent(u)}`).then(r => { if (live) setIt(r.product); }).catch(() => {}); }, 500); return () => { live = false; clearTimeout(t); }; }, [ours, u]);
  return it;
}
export const shopPrice = (x: Item) => `${x.currency === 'INR' ? '₹' : `${x.currency} `}${(x.price / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

type P = { domain: string; title: string | null; description: string | null; siteName: string | null };
export function LinkCard({ url }: { url: string }) {
  const on = useSwitch('linkPreviews'); const [p, setP] = useState<P | 'busy' | string | null>(null); const u = url.trim(); const item = useShopPrice(url);
  useEffect(() => {
    setP(null); if (!on || !/^https:\/\/[^\s/]+\.[^\s/]{2,}/i.test(u)) return;
    let live = true; const t = setTimeout(() => { setP('busy'); call<P>('GET', `/link-preview?url=${encodeURIComponent(u)}`).then(x => { if (live) setP(x); }).catch(e => { if (live) setP(String(e.message ?? '')); }); }, 800);
    return () => { live = false; clearTimeout(t); };
  }, [on, u]);
  if (item) return <Card style={{ marginTop: S.sm, marginBottom: S.sm }}>
    <Text style={T.tiny}>{$t('app.components.LinkCard.shop', 'From the LoopVib Shop')}</Text>
    <Text style={T.h3} numberOfLines={2}>{item.title}</Text><Text style={T.body}>{shopPrice(item)}</Text>
  </Card>;
  if (!p) return null;
  if (typeof p === 'string') return <Text style={[T.small, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{p === 'busy' ? $t('app.components.LinkCard.busy', 'Looking at the page…') : $t('app.components.LinkCard.none', 'No preview for this link. You can still post it.')}</Text>;
  return <Ev motionKey="hush.link_preview" kind="rise"><Card style={{ marginTop: S.sm, marginBottom: S.sm }}>
    <Text style={T.tiny}>{p.siteName || p.domain}</Text>
    <Text style={T.h3} numberOfLines={2}>{p.title || p.domain}</Text>
    {p.description ? <Text style={[T.small, { marginTop: S.xs }]} numberOfLines={3}>{p.description}</Text> : null}
  </Card></Ev>;
}

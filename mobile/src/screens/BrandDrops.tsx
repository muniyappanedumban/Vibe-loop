// Brand Drops (SOC-122; API vibeloop3 task/brand-drops): brand launches on the Glow home rail and on a brand page.
// Always labelled "Brand drop" (commercial content is never disguised) and never shown in Hush.
import { vsp } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useState } from 'react';
import { View, Text, Image, ScrollView, Pressable, Linking } from 'react-native';
import { R, T } from '../theme/tokens';
import { Screen, Header, Card, Tag, Btn, LoadState } from '../components/UI';
import { call, online } from '../lib/api';
import { mediaUri } from '../lib/mediaUri';
import { linkKey } from '../lib/linkKey';
import { t as $t, useConfig } from '../lib/config';
import { flash } from '../lib/flash';
import { Mo } from '../lib/motionKit';

type Drop = { id: string; title: string; body?: string; mediaUrl?: string | null; link?: string | null; launchAt: number; label: string; brand: { id: string; name: string; logoUrl?: string | null; verified?: boolean } };
const open = (l?: string | null) => { if (l && /^https:\/\//.test(l)) Linking.openURL(l).catch(() => {}); };

function DropCard({ d, wide, onBrand }: { d: Drop; wide?: boolean; onBrand?: () => void }) {
  return (<Card style={{ width: wide ? undefined : 220, marginBottom: wide ? 10 : 0, padding: vsp(10) }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 6 }}><Tag label={(d.label || 'Brand drop').toUpperCase()} />
      <Text style={[T.small, { fontWeight: '700', flexShrink: 1 }]} numberOfLines={1} onPress={onBrand}>{d.brand.name}{d.brand.verified ? ' ✓' : ''}</Text></View>
    {d.mediaUrl ? <Image source={{ uri: mediaUri(d.mediaUrl) ?? d.mediaUrl }} style={{ width: '100%', height: wide ? 200 : 120, borderRadius: R.sm }} accessibilityLabel={d.title} /> : null}
    <Text style={[T.h3, { marginTop: 6 }]} numberOfLines={2}>{d.title}</Text>
    {d.body ? <Text style={T.small} numberOfLines={wide ? 6 : 2}>{d.body}</Text> : null}
    {d.link ? <Text style={[T.small, { marginTop: 4, fontWeight: '700' }]} accessibilityRole="link" {...linkKey(() => open(d.link))} onPress={() => open(d.link)}>{$t("app.screens.BrandDrops.open", "Open")}</Text> : null}
  </Card>);
}

/** Glow home rail: latest live brand drops. Renders nothing when there are none or the feature is off. */
export function BrandDropsRail({ navigation }: { navigation: any }) {
  const [items, setItems] = useState<Drop[]>([]);
  useEffect(() => { if (online()) call<any>('GET', '/glow/brand-drops?limit=20').then(r => setItems(Array.isArray(r) ? r : r?.items ?? [])).catch(() => setItems([])); }, []);
  if (!items.length) return null;
  return (<View style={{ marginBottom: 14 }}>
    <Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.BrandDrops.brand_drops", "Brand drops")}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10 }}>
      {items.map(d => <Ev key={d.id} motionKey="glow.drop_reveal" kind="rise"><DropCard d={d} onBrand={() => navigation.navigate('BrandPage', { id: d.brand.id })} /></Ev>)}
    </ScrollView>
  </View>);
}

/** Brand page: the brand card + its live drops. */
export function BrandPage({ route }: any) {
  const id: string = route?.params?.id; const [b, setB] = useState<any>(null); const [items, setItems] = useState<Drop[] | null>(null); const [err, setErr] = useState<{ msg: string; gone?: boolean } | null>(null); const [dropErr, setDropErr] = useState<string | null>(null); const [again, setAgain] = useState(0); const retry = () => setAgain(n => n + 1);
  const alertsOn = useConfig(c => (c.cfg.features as any).dropAlerts === true); const [bell, setBell] = useState<boolean | null>(null);   // features.dropAlerts (OFF)
  useEffect(() => { setBell(null); if (alertsOn && online()) call<any>('GET', `/brands/${id}/drop-alerts`).then(r => setBell(!!r.on)).catch(() => setBell(null)); }, [id, alertsOn]);
  const ring = () => { const want = !bell; call<any>(want ? 'POST' : 'DELETE', `/brands/${id}/drop-alerts`).then(r => setBell(!!r.on)).catch((e: any) => flash(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err')); };
  useEffect(() => {
    let live = true; setErr(null); setDropErr(null); setItems(null);
    call<any>('GET', `/brands/${id}`).then(r => { if (live) setB(r); }).catch(e => { if (live) setErr(e?.status === 404 ? { msg: 'This brand isn’t available.', gone: true } : { msg: e.message }); });
    call<any>('GET', `/brands/${id}/drops`).then(r => { if (live) setItems(Array.isArray(r) ? r : r?.items ?? []); }).catch(e => { if (live) setDropErr(e.message); });
    return () => { live = false; };
  }, [id, again]);
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={b?.name ?? 'Brand'} sub={b?.verified ? 'Verified brand' : undefined} />
    {err ? <LoadState err={err.msg} onRetry={err.gone ? undefined : retry} /> : <>
      {bell !== null ? <Mo motionKey="glow.r72_brand_drops_promotions_drop_notify_bell_shake" trigger={bell}><Btn small kind={bell ? 'ghost' : 'prism'} icon="bell" title={bell ? 'Post alerts on' : 'Tell me about new drops'} onPress={ring} style={{ alignSelf: 'flex-start', marginBottom: 10 }} /></Mo> : null}
      {b?.logoUrl ? <Image source={{ uri: mediaUri(b.logoUrl) ?? b.logoUrl }} style={{ width: 72, height: 72, borderRadius: 36, marginBottom: 10 }} accessibilityLabel={`${b.name} logo`} /> : null}
      {!items ? <LoadState loading={!dropErr} err={dropErr} onRetry={retry} /> : items.length ? items.map(d => <Ev key={d.id} motionKey="glow.drop_reveal" kind="rise"><DropCard d={d} wide /></Ev>) : <Text style={T.small}>{$t("app.screens.BrandDrops.no_drops_right_now", "No drops right now.")}</Text>}
    </>}
  </Screen></View>);
}

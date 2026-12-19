// One of our own promotions under the sign-in form (place "signin", OFF; owner 15 Dec). Nobody is signed in yet: no account, phone id or
// view is sent or counted, and it can always be closed. The server allows our own promotions only here, never a partner's or a business's.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { call, useSession } from '../lib/api';
import { openLink } from '../lib/guard';
import { fullUrl, placeOn } from '../lib/promoLook';

type Item = { id: string; label: string; title: string; text?: string; cta?: { label: string; url: string } | null; media?: { url: string; kind: string } | null };
export function SignInPromo() {
  const on = useConfig(s => { const p = (s.cfg as any).promotions; return s.cfg.features.promos !== false && !!p && p.enabled !== false && placeOn(p, 'signin') && (s.cfg.features as any).campaignMirror === true; });
  const [it, setIt] = useState<Item | null>(null); const api = useSession(s => s.apiUrl);
  useEffect(() => { if (!on) { setIt(null); return; } let live = true; call<{ item: Item | null }>('GET', '/public/promos/web?place=signin').then(r => { if (live) setIt(r?.item ?? null); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on || !it?.title) return null;
  return <View style={{ backgroundColor: '#22389F', borderRadius: 18, padding: vsp(14), marginTop: 24 }}>
    {it.media?.kind === 'image' ? <Image source={{ uri: fullUrl(it.media.url, api) }} style={{ height: 120, borderRadius: 12, marginBottom: 8 }} resizeMode="cover" /> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center' }}><Text style={{ flex: 1, color: '#FFFFFF', fontSize: vfs(11), fontWeight: '700' }}>{it.label}</Text>
      <Pressable onPress={() => setIt(null)} accessibilityRole="button" accessibilityLabel={$t('app.components.PromoSlot.hide_promo', 'Hide promo')} style={{ minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#FFFFFF', fontWeight: '700' }}>{$t('app.components.PromoSlot.hide', 'Hide')}</Text></Pressable></View>
    <Text style={{ color: '#FFFFFF', fontSize: vfs(16), fontWeight: '700' }}>{it.title}</Text>{it.text ? <Text style={{ color: '#FFFFFF', marginTop: 4, lineHeight: 19 }}>{it.text}</Text> : null}
    {it.cta ? <Pressable onPress={() => openLink(it.cta!.url)} accessibilityRole="link" style={{ alignSelf: 'flex-start', minHeight: 44, justifyContent: 'center', marginTop: 10, paddingHorizontal: vsp(16), borderRadius: 12, backgroundColor: '#FFFFFF' }}><Text style={{ color: '#0E1838', fontWeight: '700' }}>{it.cta.label}</Text></Pressable> : null}
  </View>;
}

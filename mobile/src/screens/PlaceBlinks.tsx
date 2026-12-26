// L1327 City Blinks (features.placeBlinks, OFF): the live Blinks for everyone tagged with one place NAME (GET /sparks/place).
// The server decides who appears (tray rules, never under-18s); this screen only lists them. Tap one to open it.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Btn } from '../components/UI';
import { Media } from '../components/Lens';
import { Icon } from '../components/Icon';
import { isVideoUrl, pictureOf } from '../lib/uploads';
import { hueGround } from '../lib/contrast';

export function PlaceBlinks({ navigation, route }: any) {
  const on = useConfig(x => (x.cfg.features as any).placeBlinks === true); const name: string = String(route?.params?.name ?? '').slice(0, 120);
  const [d, setD] = useState<{ place: string; items: any[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); setD(null); if (!online()) { setErr($t("app.screens.PlaceBlinks.offline", "You're offline.")); return; }
    call<any>('GET', `/sparks/place?name=${encodeURIComponent(name)}`).then(setD).catch(e => setErr(e.message)); };
  useEffect(() => { if (on && name) load(); }, [on, name]);
  return <Screen>
    <Header title={name || $t("app.screens.PlaceBlinks.title", "Blinks from a place")} sub={$t("app.screens.PlaceBlinks.sub", "Blinks for everyone, tagged with this place")} />
    {!on ? <Text style={T.small}>{$t("app.screens.PlaceBlinks.off", "This isn't available right now.")}</Text>
      : !name ? <Text style={T.small}>{$t("app.screens.PlaceBlinks.no_place", "Open this from a place on a post or a Story.")}</Text>      // no place in the link: it kept loading
      : err ? <View><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.PlaceBlinks.again", "Try again")} onPress={load} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></View>
      : !d ? <Text style={T.small}>{$t("app.screens.PlaceBlinks.loading", "Loading…")}</Text>
      : !d.items.length ? <Text style={T.small}>{$t("app.screens.PlaceBlinks.none", "No Blinks from here right now.")}</Text>
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {d.items.map(b => <Pressable key={b.id} accessibilityRole="button" accessibilityLabel={b.text || $t("app.screens.PlaceBlinks.blink", "Blink")} onPress={() => navigation.navigate('Sparks', { id: b.id })} style={{ width: '31%' }}>
          {b.mediaUrl ? <Media uri={pictureOf(b)} hue={b.hue} h={160} radius={10}>{isVideoUrl(b.mediaUrl) ? <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Icon name="play" size={22} color="#fff" /></View> : null}</Media> : <View style={{ height: 160, borderRadius: 10, backgroundColor: hueGround(b.hue), padding: S.sm, justifyContent: 'flex-end' }}><Text style={{ color: '#fff', fontWeight: '700' }} numberOfLines={4}>{b.text}</Text></View>}
        </Pressable>)}
      </View>}
  </Screen>;
}

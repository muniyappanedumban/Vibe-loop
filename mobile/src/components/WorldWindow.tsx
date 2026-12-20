// L484 World Window (features.worldWindow, OFF): what people in ANOTHER state are watching, for a state the person picks.
// Never their position; public Drops only, each checked by the server for this viewer (GET /trends/window). Nothing is stored.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Chip, Btn } from './UI';
import { Media } from './Lens';
import { mediaUri } from '../lib/mediaUri';
import { lensOf } from '../lib/config';
type St = { code: string; name: string };
export function WorldWindow({ navigation, home }: { navigation: any; home?: string | null }) {
  const on = useConfig(x => (x.cfg.features as any).worldWindow === true);
  const [states, setStates] = useState<St[] | null>(null); const [pick, setPick] = useState<string | null>(null);
  const [d, setD] = useState<{ tags: { key: string }[]; posts: any[] } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (on && online()) call<St[]>('GET', '/geo/states').then(setStates).catch(() => setStates([])); }, [on]);
  const load = (code: string) => { setPick(code); setBusy(true); setErr(null); setD(null);
    call<any>('GET', `/trends/window?state=${encodeURIComponent(code)}&hours=48`).then(setD).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  if (!on || !states?.length) return null;
  const others = states.filter(s => s.code !== (home ?? '').toUpperCase());
  return <View style={{ marginBottom: S.md }}>
    <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.WorldWindow.title", "WORLD WINDOW · WHAT OTHER STATES ARE WATCHING")}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>
      {others.map(s => <Chip key={s.code} label={s.name} active={pick === s.code} onPress={() => load(s.code)} />)}
    </ScrollView>
    {!pick ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.components.WorldWindow.pick", "Pick a state to see what people there are watching.")}</Text>
      : busy ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.components.WorldWindow.loading", "Loading…")}</Text>
      : err ? <View style={{ marginTop: S.sm }}><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.components.WorldWindow.again", "Try again")} onPress={() => load(pick)} style={{ marginTop: S.xs, alignSelf: 'flex-start' }} /></View>
      : d && !d.tags.length && !d.posts.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.components.WorldWindow.nothing", "Nothing popular there in the last two days.")}</Text>
      : d ? <>
        {d.tags.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{d.tags.slice(0, 8).map(t => <Chip key={t.key} label={'#' + t.key.replace(/^#/, '')} onPress={() => navigation.navigate('Search', { q: '#' + t.key.replace(/^#/, '') })} />)}</View> : null}
        {d.posts.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginTop: S.sm }}>
          {d.posts.map((p: any) => <Pressable key={p.id} accessibilityRole="button" accessibilityLabel={p.text || $t("app.components.WorldWindow.drop", "Drop")} onPress={() => navigation.navigate('Comments', { id: p.id })} style={{ width: 110 }}>
            <Media uri={mediaUri(p.mediaUrl)} hue={p.hue} lens={lensOf(p)} h={140} radius={8} />
            {p.text ? <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[T.tiny, { marginTop: 4, color: C.ink }]}>{p.text}</Text> : null}</Pressable>)}
        </ScrollView> : null}
      </> : null}
  </View>;
}

// The cards of a carousel ad, and the time and place of an event ad.
import { rowAt } from '../lib/rtl';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Image, Linking, Pressable, ScrollView, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t, useFeature } from '../lib/config';
import { call } from '../lib/api';
import { Btn } from './UI';
import { dateTime } from '../lib/locale';
import { cardAt, type AdCard } from '../lib/adCards';
import { Icon } from './Icon';
import { VideoClip } from './VideoClip';

const W = 248, GAP = 10;
/** Only the video in front plays, and only while the ad itself is on the screen. `file` gives a file's full address. */
export function AdCards({ cards, on, file, click, onEnd }: { cards: AdCard[]; on: boolean; file: (u: string) => string | null; click: () => void; onEnd: () => void }) {
  const [at, setAt] = useState(0); const first = cards.findIndex(c => c.video);
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} snapToInterval={W + GAP} decelerationRate="fast" scrollEventThrottle={64} style={{ flexGrow: 0 }}
    contentContainerStyle={{ gap: GAP, paddingHorizontal: vsp(12) }} onScroll={e => setAt(cardAt(rowAt(e.nativeEvent), W + GAP, cards.length))}>
    {cards.map((c, i) => {
      const uri = file(c.url) ?? undefined; const name = c.title || `${$t("app.components.AdCards.card", "Card")} ${i + 1} / ${cards.length}`;
      const open = () => { if (c.link) { click(); Linking.openURL(c.link).catch(() => {}); } };
      return <View key={i} style={{ width: W, borderRadius: 14, overflow: 'hidden', borderWidth: 1, borderColor: C.line, backgroundColor: C.surface }}>
        {c.video ? <VideoClip uri={uri!} h={W} localSound active={on && i === at} onEnd={i === first ? onEnd : undefined} />
          : <Pressable onPress={open} disabled={!c.link} accessibilityRole={c.link ? 'link' : 'image'} accessibilityLabel={name}><Image source={{ uri }} style={{ width: W, height: W }} resizeMode="cover" /></Pressable>}
        {c.title || (c.video && c.link) ? <Pressable onPress={open} disabled={!c.link} accessibilityRole={c.link ? 'link' : 'text'} style={{ minHeight: 48, padding: vsp(10), flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text style={[T.small, { flex: 1, color: C.ink, fontWeight: '700' }]} numberOfLines={2}>{c.title || $t("app.components.AdCards.open", "Open page")}</Text>{c.link ? <Icon name="link" size={16} color={C.violet} /> : null}</Pressable> : null}
      </View>;
    })}
  </ScrollView>;
}

/** An event ad says what happens, when and where. */
export function AdEventLine({ e, color }: { e?: { name: string; place: string; startAt: number } | null; color?: string }) {
  return e?.name ? <View style={{ flexDirection: 'row', gap: 10, marginTop: 8 }}><Icon name="calendar" size={18} color={color ?? C.violet} />
    <View style={{ flex: 1 }}><Text style={[T.small, { fontWeight: '700', color: color ?? C.ink }]}>{e.name}</Text>
      <Text style={[T.small, color ? { color } : null]}>{dateTime(e.startAt, { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} · {e.place}</Text></View></View> : null;
}

/** "I'll be there" on an event ad (features.adsEventJoin, OFF). The business is told how many come, never who. */
export function AdEventJoin({ id }: { id: string }) {
  const on = useFeature('adsEventJoin'); const [yes, setYes] = useState<boolean | null>(null); const [err, setErr] = useState(''); const at = `/ads/creatives/${id}/event-join`;
  useEffect(() => { let live = true; if (on) call<{ joined: boolean }>('GET', at).then(r => { if (live) setYes(r.joined); }).catch(() => {}); return () => { live = false; }; }, [on, at]);
  if (!on || yes === null) return null;
  const tap = () => { const v = !yes; setYes(v); setErr(''); call('POST', at, { join: v }).catch(e => { setYes(!v); setErr(e?.message ?? $t('app.components.AdCards.join_failed', 'That did not work. Try again.')); }); };
  return <View style={{ marginTop: 10, gap: 4 }}><Btn small kind={yes ? 'ink' : 'ghost'} icon={yes ? 'check' : 'calendar'} title={yes ? $t('app.components.AdCards.coming', 'You’re coming. Tap to change') : $t('app.components.AdCards.join', 'I’ll be there')} onPress={tap} />
    <Text style={T.small}>{err || $t('app.components.AdCards.join_note', 'The business sees how many people are coming, not who.')}</Text></View>;
}

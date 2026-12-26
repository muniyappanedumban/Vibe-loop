// Customer reviews of a place on the map (owner 13 Dec 2026; server switch travelReviews, OFF). Only what LoopVib people wrote:
// nothing is copied from anywhere, so a place starts empty. One review per person per place; sending again changes it.
import { RateRing } from './RateRing';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Field } from './UI';
import { Icon } from './Icon';
import { call } from '../lib/api';
import { PlaceReviewList, starLine } from '../lib/cityMap';

const K = 'app.components.PlaceReviews.';
export function PlaceReviews({ placeId, side }: { placeId: string; side: string }) {
  const [d, setD] = useState<PlaceReviewList | null>(null); const [n, setN] = useState(0); const [txt, setTxt] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const load = () => call<PlaceReviewList>('GET', `/travel/places/${encodeURIComponent(placeId)}/reviews?side=${side}`).then(x => { setD(x); setN(x.mine?.rating ?? 0); setTxt(x.mine?.text ?? ''); }).catch(() => setD(null));
  useEffect(() => { setD(null); setErr(''); load(); }, [placeId]);
  const send = async () => { if (busy || !n) return; setBusy(true); setErr('');
    try { await call('POST', `/travel/places/${encodeURIComponent(placeId)}/reviews`, { rating: n, text: txt.trim(), side }); await load(); }
    catch (e: any) { setErr(e?.message || $t(K + 'fail', "Couldn't save your review. Try again.")); } finally { setBusy(false); } };
  if (!d) return null;
  return <View style={{ marginTop: S.md, paddingTop: S.sm, borderTopWidth: 1, borderTopColor: C.line }}>
    <Text style={T.small}>{starLine(d.avg, d.count)}</Text>
    {d.items.filter(r => r.id !== d.mine?.id).slice(0, 3).map(r => <Text key={r.id} style={[T.small, { marginTop: S.xs, color: C.inkSoft }]} numberOfLines={3}>{r.rating}/5{r.author ? ` · ${r.author.name}` : ''}{r.text ? ` · ${r.text}` : ''}</Text>)}
    <RateRing value={n} onPick={setN}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.xs, marginTop: S.sm }}>
      {[1, 2, 3, 4, 5].map(i => <Pressable key={i} onPress={() => setN(i)} hitSlop={{ top: 9, bottom: 9, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={`${i} of 5 stars`} accessibilityState={{ selected: n === i }}>
        <Icon name="star" size={26} color={i <= n ? C.violet : C.line} /></Pressable>)}
    </View></RateRing>
    {n ? <><Field value={txt} onChangeText={setTxt} maxLength={500} placeholder={$t(K + 'say', 'Say a little about it (optional)')} />
      <Btn small style={{ alignSelf: 'flex-start', marginTop: S.xs }} disabled={busy} title={d.mine ? $t(K + 'change', 'Change my review') : $t(K + 'send', 'Send my review')} onPress={send} /></> : null}
    {err ? <Text style={[T.small, { color: C.pink, marginTop: S.xs }]}>{err}</Text> : null}
  </View>;
}

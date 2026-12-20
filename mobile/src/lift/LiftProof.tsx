// The parcel of an order and its photos: sent, picked up, at the door (server: lift_parcels.py). Only the sender and the chosen driver see it.
// For the driver: `onPhoto` gets the new photo, which goes along with the code to /lift/orders/{id}/step. Without it the server refuses the step.
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Image, Text, View } from 'react-native';
import { Btn, Card } from '../components/UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { clockTime } from '../lib/locale';
import { pickMany } from '../lib/media';
import { mediaUri } from '../lib/mediaUri';
import { bold, failed, gap, useLoad, wrap } from '../screens/shop/bits';
import { uploadMedia } from '../lib/uploads';
import { C, S, T } from '../theme/tokens';
import type { Proof } from './parcelRules';

const K = 'app.lift.parcel.';
/** One new photo from the camera, or null when the person goes back. */
export async function parcelPhoto(from: 'camera' | 'gallery' = 'camera'): Promise<{ uri: string; url: string } | null> { const m = (await pickMany(from, { allow: 'images', max: 1 }))[0]; return m ? { uri: m.uri, url: (await uploadMedia(m.uri, m.mime, m.name)).url } : null; }
const Photo = ({ url, word }: { url: string | null; word: string }) => <View style={{ width: 96, gap: 4 }}>{url ? <Image source={{ uri: mediaUri(url) ?? url }} accessibilityLabel={word} style={{ width: 96, height: 96, borderRadius: 14 }} />
  : <View style={{ width: 96, height: 96, borderRadius: 14, backgroundColor: C.line, alignItems: 'center', justifyContent: 'center', padding: vsp(6) }}><Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'no_pic', 'No photo now')}</Text></View>}<Text style={T.small}>{word}</Text></View>;

export function LiftProof({ order, onPhoto }: { order: { id: string; service: string; state: string }; onPhoto?: (url: string) => void }) {
  const is = order.service === 'parcel'; const { d } = useLoad(() => is ? call<Proof>('GET', `/lift/orders/${encodeURIComponent(order.id)}/parcel`) : Promise.resolve(null), [order.id, order.state, is]);
  const [mine, setMine] = useState<{ uri: string; step: string } | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  if (!is || !d) return null; const has = mine?.step === d.needs ? mine : null;
  const take = async () => { if (busy) return; setBusy(true); setErr(null); try { const p = await parcelPhoto(); if (p) { setMine({ uri: p.uri, step: d.needs! }); onPhoto!(p.url); } } catch (e) { setErr(failed(e)); } setBusy(false); };
  const word = { riding: $t(K + 'picked', 'Picked up'), done: $t(K + 'door', 'At the door') };
  return <Card style={gap}><Text style={bold()}>{d.what}</Text><Text style={T.small}>{[d.size, d.kg ? `${d.kg} kg` : '', d.to ? $t(K + 'for', 'for {a}').replace('{a}', d.to) : ''].filter(Boolean).join(', ')}</Text>
    {d.photo || d.steps.length ? <View style={[wrap, gap]}>{d.photo ? <Photo url={d.photo} word={$t(K + 'sent', 'When it was sent')} /> : null}{d.steps.map(s => <Photo key={s.to} url={s.photo} word={`${word[s.to]}, ${clockTime(s.at)}`} />)}</View> : null}
    {d.needs && onPhoto ? <View style={gap}><Text style={T.body}>{d.needs === 'riding' ? $t(K + 'need_pick', 'Take a photo of the parcel before you leave.') : $t(K + 'need_door', 'Take a photo of the parcel at the door.')}</Text>
      {has ? <Image source={{ uri: has.uri }} accessibilityLabel={word[d.needs]} style={{ width: 96, height: 96, borderRadius: 14, marginTop: S.sm }} /> : null}
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind={has ? 'ghost' : undefined} icon="camera" title={busy ? '…' : has ? $t(K + 'again', 'Take it again') : $t(K + 'take', 'Take a photo')} disabled={busy} onPress={take} /></View></View> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}</Card>;
}

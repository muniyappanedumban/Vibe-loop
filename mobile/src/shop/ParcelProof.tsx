// The driver's proof of a parcel (parcelProof, OFF; server: shop_parcel_more.py): a photo when it is picked up, a photo and a name at the door. The sender reads it on their page.
import React, { useState } from 'react';
import { Text } from 'react-native';
import { Btn, Card, Field } from '../components/UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import type { ParcelProofOf } from './driver';
import { failed, photosUp } from './storeKit';

const K = 'app.shop.parcelProof.';
export function ParcelProof({ id, stage, proof, show, again }: { id: string; stage: 'pick' | 'drop'; proof: ParcelProofOf; show: (m: string, k?: any) => void; again: () => Promise<unknown> }) {
  const [busy, setBusy] = useState(false), [who, setWho] = useState(proof.takenBy ?? ''); const has = proof.done.includes(stage), door = stage === 'drop';
  const send = async (withPhoto: boolean) => { if (busy) return; setBusy(true); try {
    const photo = withPhoto ? (await photosUp('camera', 1))[0] : undefined; if (withPhoto && !photo) return;
    await call('POST', `/shop-jobs/${encodeURIComponent(id)}/parcel-proof`, { stage, ...(photo ? { photo } : {}), takenBy: door ? who.trim() : '' }); await again().catch(() => {}); show($t(K + 'kept', 'Kept. The sender can see it.')); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{door ? $t(K + 'door', 'Who took it?') : $t(K + 'pick', 'Photo of the parcel')}</Text>
    {door ? <Field label={$t(K + 'name', 'Name (optional)')} value={who} onChangeText={setWho} maxLength={60} /> : null}
    <Text style={[T.small, { marginBottom: S.sm }]}>{has ? $t(K + 'has', 'The photo is kept.') : door && proof.photo ? $t(K + 'must', 'A photo of the hand-over is needed.') : $t(K + 'helps', 'It helps you if somebody asks later.')}</Text>
    <Btn small kind="ghost" icon="camera" style={{ alignSelf: 'flex-start' }} title={has ? $t(K + 'more', 'Take another one') : $t(K + 'take', 'Take a photo')} disabled={busy} onPress={() => send(true)} />
    {door && who.trim() && who.trim() !== proof.takenBy ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'keep_name', 'Keep the name')} disabled={busy} onPress={() => send(false)} /> : null}</Card>;
}

/** What the buyer sees of an order on its way, "I have it" at the door, and the door code as a picture (vibeloop15; orderSteps, jobGotIt, doorQr, all OFF). Only what really happened has a time. */
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { Icon } from '../components/Icon';
import { Btn, Card, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { clockTime } from '../lib/locale';
import { C, S, T } from '../theme/tokens';

type Step = { key: string; name: string; done: boolean; at: number | null; now: boolean };
const K = 'app.shop.Steps.', DOOR = 'LVDOOR:';
const NAME = (s: Step): string => ({ accepted: $t(K + 'accepted', 'Accepted'), making: $t(K + 'making', 'Being made'), ready: $t(K + 'ready', 'Ready'), driver: $t(K + 'driver', 'Delivery person found'), picked: $t(K + 'picked', 'Picked up'), way: $t(K + 'way', 'On the way'), there: $t(K + 'there', 'At the door'), delivered: $t(K + 'delivered', 'Delivered') } as Record<string, string>)[s.key] ?? s.name;

export function StepsCard({ of, state, code, act, busy, got }: { of: string; state: string; code: string | null; act: (f: () => Promise<any>) => Promise<any>; busy: boolean; got?: boolean }) {
  const steps = useSwitch('orderSteps'), gotOn = useSwitch('jobGotIt'), qr = useSwitch('doorQr'); const [d, setD] = useState<{ steps: Step[]; ended: string | null } | null>(null); const [err, setErr] = useState<string | null>(null), [tick, setTick] = useState(0);
  useEffect(() => { if (!steps) return; let live = true; setErr(null); call<NonNullable<typeof d>>('GET', `/shop-jobs/steps/${encodeURIComponent(of)}`).then(v => { if (live) setD(v); }).catch(e => { if (live) setErr(e?.message ?? $t(K + 'failed', 'Could not load the steps')); }); return () => { live = false; }; }, [steps, of, state, tick]);
  return <>{steps && !d ? <LoadState loading={!err} err={err} onRetry={() => setTick(t => t + 1)} /> : null}{steps && d ? <Card style={{ marginBottom: S.sm }}>{d.steps.map(s => <View key={s.key} accessible accessibilityLabel={`${NAME(s)}, ${s.done ? $t(K + 'done', 'done') : $t(K + 'next', 'to come')}${s.at ? `, ${clockTime(s.at)}` : ''}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: 5 }}><Icon name={s.done ? 'check' : 'clock'} size={18} color={s.done ? C.ink : C.inkSoft} /><Text style={[s.now ? T.h3 : T.body, { flex: 1 }, s.done ? null : { color: C.inkSoft }]}>{NAME(s)}</Text><Text style={T.small}>{s.at ? clockTime(s.at) : ''}</Text></View>)}{d.ended ? <Text style={T.body}>{$t(K + 'ended', 'It goes no further. Open the order to see why.')}</Text> : null}</Card> : null}
    {qr && code ? <Card style={{ marginBottom: S.sm, alignItems: 'center' }}><View accessible accessibilityLabel={$t(K + 'qr', 'Your door code as a picture. Show it only when you hold the order.')} style={{ backgroundColor: '#FFFFFF', padding: 12, borderRadius: 12 }}><QRCode value={DOOR + code} size={150} /></View><Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'qr_note', 'The delivery person can read it with the camera.')}</Text></Card> : null}
    {gotOn && state === 'at_door' ? <Card style={{ marginBottom: S.sm }}>{got ? <Text style={T.body}>{$t(K + 'got_done', 'You said you have it.')}</Text> : <><Text style={T.small}>{$t(K + 'got_note', 'Only when you hold the order. Then no code is needed. With cash to give, say the code.')}</Text><Btn style={{ marginTop: S.sm }} title={$t(K + 'got', 'I have it')} disabled={busy} onPress={() => act(() => call('POST', `/shop-jobs/of/${encodeURIComponent(of)}/got`))} /></>}</Card> : null}</>;
}

let Cam: any = null; try { Cam = require('expo-camera'); } catch { Cam = null; }
/** For the delivery person: the camera reads the buyer's picture and fills in the four digits. Typing always works too. */
export function DoorScan({ onCode }: { onCode: (code: string) => void }) { const on = useSwitch('doorQr'); return on && Cam?.CameraView ? <Scan onCode={onCode} /> : null; }
function Scan({ onCode }: { onCode: (code: string) => void }) {
  const [open, setOpen] = useState(false), [no, setNo] = useState(false); const [perm, ask] = Cam.useCameraPermissions(); const seen = useRef(false);
  const go = async () => { seen.current = false; const p = perm?.granted ? perm : await ask(); if (p?.granted) { setNo(false); setOpen(true); } else setNo(true); };
  if (!open) return <><Btn small kind="ghost" icon="camera" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'scan', 'Read it with the camera')} onPress={go} />{no ? <Text style={T.small}>{$t(K + 'scan_no', 'The camera isn’t allowed. Type the four digits.')}</Text> : null}</>;
  return <View style={{ marginTop: S.sm }}><View style={{ height: 220, borderRadius: 14, overflow: 'hidden' }}><Cam.CameraView style={{ flex: 1 }} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }} onBarcodeScanned={({ data }: any) => { const m = /^LVDOOR:(\d{4})$/.exec(String(data)); if (!m || seen.current) return; seen.current = true; setOpen(false); onCode(m[1]); }} /></View><Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'scan_close', 'Close the camera')} onPress={() => setOpen(false)} /></View>;
}

// Drive alerts (owner 13 Dec 2026; server switch travelDriveAlerts, OFF). The person starts and stops it here. While it runs the phone
// reads its place (foreground only: it stops when this page is left), tells of marked road points ahead and of the person's own speed limit.
// Nothing is saved; the server is asked only for the road points around a place rounded to about 100 m, as any map search does.
import { t as $t } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import React, { useEffect, useRef, useState } from 'react';
import { Text, Vibration, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, Screen } from '../components/UI';
import { call } from '../lib/api';
import { Fix, PARKED_MS, RETRY_MS, RoadPoint, SPEEDS, alertLine, kmhOf, needPoints, nextAlert, parked, tooFast } from '../lib/driveAlert';
import { stayAwake } from '../lib/stayAwake';

const K = 'app.screens.DriveAlerts.';
export function DriveAlerts({ route }: any) {
  const side = route?.params?.side === 'hush' ? 'hush' : 'glow';
  const [on, setOn] = useState(false); const [kmh, setKmh] = useState<number | null>(null); const [limit, setLimit] = useState<number | null>(null); const [voice, setVoice] = useState(true);
  const [line, setLine] = useState(''); const [err, setErr] = useState('');
  const sub = useRef<{ remove: () => void } | null>(null); const pts = useRef<RoadPoint[]>([]); const got = useRef<{ lat: number; lng: number } | null>(null); const told = useRef<Record<string, number>>({});
  const lim = useRef(limit); lim.current = limit; const say = useRef(voice); say.current = voice; const fast = useRef(0);
  const open = useIsFocused(); const here = useRef(open); const starting = useRef(false); const tried = useRef(0); const still = useRef(0); const [noPts, setNoPts] = useState(false);
  const speak = (s: string) => { setLine(s); Vibration.vibrate(400); if (say.current) { try { require('expo-speech').speak(s, { language: 'en-IN' }); } catch { /* no voice on this phone: the line and the buzz stay */ } } };
  const onFix = (f: Fix) => { setKmh(f.kmh); const now = Date.now();
    if (parked(f.kmh)) { if (!still.current) still.current = now; else if (now - still.current > PARKED_MS) { stop(); setLine($t(K + 'parked', 'Stopped, because you are parked. Start it again when you drive.')); return; } } else still.current = 0;
    if (needPoints(f, got.current) && now - tried.current > RETRY_MS) { tried.current = now; const at = { lat: f.lat, lng: f.lng };
      call<{ places: RoadPoint[] }>('GET', `/travel/map/places?lat=${f.lat.toFixed(3)}&lng=${f.lng.toFixed(3)}&layer=near:road&side=${side}`).then(r => { pts.current = r.places; got.current = at; setNoPts(false); }).catch(() => setNoPts(true)); }      // tried again after half a minute
    const a = nextAlert(f, pts.current, told.current, now); if (a) { told.current[a.p.id] = now; speak(alertLine(a.p, a.m, (k, text) => $t(K + k, text))); return; }
    if (tooFast(f.kmh, lim.current) && now - fast.current > 30_000) { fast.current = now; speak($t(K + 'slow', 'You are over the speed you chose')); } };
  const stop = () => { sub.current?.remove(); sub.current = null; still.current = 0; tried.current = 0; got.current = null; stayAwake(false); setOn(false); setKmh(null); setNoPts(false); setLine(''); };
  const start = async () => { if (starting.current || sub.current) return; starting.current = true; setErr('');
    try { const L = require('expo-location'); const p = await askPlace(L);
      if (!p.granted) { setErr($t(K + 'no_perm', 'Location is off for LoopVib. Turn it on in the phone settings to use drive alerts.')); return; }
      const w = await L.watchPositionAsync({ accuracy: L.Accuracy.High, timeInterval: 2000, distanceInterval: 15 }, (r: any) => onFix({ lat: r.coords.latitude, lng: r.coords.longitude, kmh: kmhOf(r.coords.speed), dir: r.coords.heading }));
      if (!here.current) { w.remove(); return; }      // the page was left while the phone was still asking
      sub.current = w; stayAwake(true); setOn(true); setLine('');
    } catch { setErr($t(K + 'no_fix', "Couldn't read your place. Try again outdoors.")); } finally { starting.current = false; } };
  useEffect(() => { here.current = open; if (!open) stop(); return () => { here.current = false; sub.current?.remove(); sub.current = null; stayAwake(false); }; }, [open]);      // leaving the page, also to a page on top of it, stops it
  return <Screen><Header title={$t(K + 'title', 'Drive alerts')} sub={$t(K + 'sub', 'Works while this page is open. The screen stays on.')} />
    <Card><Text style={[T.h1, { textAlign: 'center' }]} accessibilityLabel={kmh == null ? 'Speed not known' : `${kmh} kilometres an hour`}>{kmh == null ? '--' : kmh}<Text style={T.small}> {$t("app.screens.DriveAlerts.km_h", "km/h")}</Text></Text>
      {line ? <Text style={[T.h3, { textAlign: 'center', marginTop: S.sm, color: C.pink }]} accessibilityRole="alert">{line}</Text> : null}
      {on && noPts ? <Text style={[T.small, { textAlign: 'center', marginTop: S.sm }]}>{$t(K + 'no_points', "Road points can't load right now. The speed alert still works.")}</Text> : null}
      <Btn style={{ marginTop: S.md }} icon={on ? 'close' : 'pin'} kind={on ? 'ghost' : 'prism'} title={on ? $t(K + 'stop', 'Stop drive alerts') : $t(K + 'start', 'Start drive alerts')} onPress={on ? stop : start} />
      {err ? <Text style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>
    <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'limit', 'Tell me when I go over')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {SPEEDS.map(v => <Chip key={v} label={`${v} km/h`} active={limit === v} onPress={() => setLimit(limit === v ? null : v)} />)}
        <Chip label={$t(K + 'voice', 'Say it aloud')} icon="mic" active={voice} onPress={() => setVoice(!voice)} /></View></Card>
    <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t(K + 'note', 'Alerts use open map data and your phone. A road with nothing marked may still have a camera or a breaker, and the map holds no speed limits: you choose the speed. Your place is not saved. Keep your eyes on the road.')}</Text>
  </Screen>;
}

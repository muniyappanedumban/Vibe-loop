// Trip story facts (21 Dec, vibeloop8; tripFacts OFF): tables our team fills in (heights, tolls, tunnels, typical weather, time abroad,
// tides, states, checkposts), the person's own step count, sharp bends, their own clips, and a stop bell that rings near a chosen stop
// while this screen is open (on the phone only; nothing is sent). An empty table says "not available yet"; nothing is made up.
import React, { useEffect, useRef, useState } from 'react';
import { Text, Vibration, View } from 'react-native';
import { t as $t } from '../lib/config';
import { T } from '../theme/tokens';
import { Btn, Chip } from './UI';
import { askPlace } from '../lib/placePerm';

export const FACT_WORDS: Record<string, () => string> = {
  summit: () => $t('app.components.TripFacts.summit', 'Highest point'), tolls: () => $t('app.components.TripFacts.tolls', 'Tolls on the way'),
  tunnels: () => $t('app.components.TripFacts.tunnels', 'Tunnels and bridges'), weather: () => $t('app.components.TripFacts.weather', 'Usual weather'),
  abroad: () => $t('app.components.TripFacts.abroad', 'Time abroad'), tides: () => $t('app.components.TripFacts.tides', 'Tides'),
  states: () => $t('app.components.TripFacts.states', 'States crossed'), checkpost: () => $t('app.components.TripFacts.checkpost', 'Checkposts'),
  steps: () => $t('app.components.TripFacts.steps', 'My steps'), bends: () => $t('app.components.TripFacts.bends', 'Slow at bends'),
  clips: () => $t('app.components.TripFacts.clips', 'My clips'), stopBell: () => $t('app.components.TripFacts.stop_bell', 'Stop bell'),
};
type Stop = { id: string; lat: number; lng: number; place?: string | null };
const box = { backgroundColor: '#11161d', borderRadius: 16, padding: 12, gap: 4, marginTop: 8 } as const; const w = { color: '#fff' } as const;
const rupees = (p: number) => `₹${Math.round(p / 100)}`;

function line(k: string, r: any): string {
  switch (k) {
    case 'summit': return `${r.place}: ${r.height_m} m`;
    case 'tolls': return `${r.road} (${r.frm} – ${r.to}): ${r.toll ? Object.entries(r.fee_paise ?? {}).map(([v, p]) => `${v} ${rupees(p as number)}`).join(', ') || 'toll' : 'no toll'}`;
    case 'tunnels': return `${r.name}: ${r.kind}, ${r.length_m} m`;
    case 'weather': return `${r.city}: about ${r.temp_c}°C, ${r.rain_mm} mm rain in this month`;
    case 'abroad': { const h = r.utc_offset_min - 330; return `${r.country}: ${h === 0 ? 'same time as India' : `${h > 0 ? '+' : '−'}${Math.floor(Math.abs(h) / 60)}h${Math.abs(h) % 60 ? ` ${Math.abs(h) % 60}m` : ''} from India`}`; }
    case 'tides': return `${r.place} ${r.date}: high ${r.high.join(', ') || '–'}, low ${r.low.join(', ') || '–'}`;
    case 'states': return r.state;
    case 'checkpost': return `${r.place}: ${r.papers}`;
    default: return '';
  }
}

/** Asks the phone for today's steps (with permission); the count goes to the server only when the person adds it to the story. */
export function StepsAsk({ onSteps }: { onSteps: (n: number) => void }) {
  const [msg, setMsg] = useState<string | null>(null);
  const ask = async () => {
    try { const { Pedometer } = require('expo-sensors'); if (!(await Pedometer.isAvailableAsync())) return setMsg($t('app.components.TripFacts.no_steps', 'This phone has no step counter.'));
      const p = await Pedometer.requestPermissionsAsync(); if (!p.granted) return setMsg($t('app.components.TripFacts.steps_no', 'Steps were not allowed.'));
      const end = new Date(); const start = new Date(end.getTime() - 86400000); const r = await Pedometer.getStepCountAsync(start, end); onSteps(r.steps); setMsg(null);
    } catch { setMsg($t('app.components.TripFacts.no_steps', 'This phone has no step counter.')); }
  };
  return <View><Btn small kind="ghost" title={$t('app.components.TripFacts.add_steps', 'Add my steps from this phone')} onPress={ask} />{msg ? <Text style={T.small}>{msg}</Text> : null}</View>;
}

/** Rings once when the phone comes within 300 m of the chosen stop, only while this screen is open. */
function StopBell({ stops }: { stops: Stop[] }) {
  const [pick, setPick] = useState<string | null>(null); const [rang, setRang] = useState(false); const sub = useRef<any>(null);
  useEffect(() => {
    const s = stops.find(x => x.id === pick); if (!s) return; let gone = false; setRang(false);
    (async () => { const L = require('expo-location'); if (!(await askPlace(L)).granted) return;
      sub.current = await L.watchPositionAsync({ accuracy: L.Accuracy.Balanced, distanceInterval: 50 }, (p: any) => {
        const d = Math.hypot((p.coords.latitude - s.lat) * 111, (p.coords.longitude - s.lng) * 111 * Math.cos(s.lat * Math.PI / 180));
        if (!gone && d <= 0.3) { gone = true; setRang(true); Vibration.vibrate(600); }
      }); })();
    return () => { gone = true; sub.current?.remove?.(); };
  }, [pick]);   // eslint-disable-line react-hooks/exhaustive-deps
  return <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6 }}>{stops.filter(s => s.place).map(s => <Chip key={s.id} label={s.place!} active={pick === s.id} onPress={() => setPick(pick === s.id ? null : s.id)} />)}
    {rang ? <Text style={[T.body, w]}>{$t('app.components.TripFacts.near', 'You are near your stop.')}</Text> : null}</View>;
}

export function TripFactCards({ facts, stops }: { facts?: Record<string, any>; stops: Stop[] }) {
  if (!facts) return null;
  return <>{Object.entries(facts).map(([k, f]) => <View key={k} style={box}>
    <Text style={[T.h3, w]}>{FACT_WORDS[k]?.() ?? k}</Text>
    {f.empty ? <Text style={[T.small, w]}>{$t('app.components.TripFacts.not_yet', 'Not available yet.')}</Text>
      : k === 'steps' ? <Text style={[T.body, w]}>{f.count} {$t('app.components.TripFacts.steps_word', 'steps')}</Text>
      : k === 'bends' ? <Text style={[T.small, w]}>{f.at.length ? `${f.at.length} ${$t('app.components.TripFacts.bends_word', 'sharp bends; the map slows there')}` : $t('app.components.TripFacts.no_bends', 'No sharp bends.')}</Text>
      : k === 'clips' ? <Text style={[T.small, w]}>{f.rows.length} {$t('app.components.TripFacts.clips_word', 'of your clips on the way')}</Text>
      : k === 'stopBell' ? <StopBell stops={stops} />
      : f.rows.length ? f.rows.map((r: any, i: number) => <Text key={i} style={[T.small, w]}>{line(k, r)}</Text>) : <Text style={[T.small, w]}>{$t('app.components.TripFacts.none_here', 'Nothing on this trip.')}</Text>}
    {f.note ? <Text style={[T.small, w]}>{f.note}</Text> : null}
  </View>)}</>;
}

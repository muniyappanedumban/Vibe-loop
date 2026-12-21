// Metro, buses and airports on the map (travelMetro, travelBus, travelFlights, travelLines, travelLive; all OFF). For looking only: no ticket, no booking, no price (owner 16 Dec 2026).
// Lines come from open data the staff loaded. Times show only where the staff typed a city's live feed; everywhere else the card says there are none.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Row } from './UI';
import { call } from '../lib/api';
import { At } from '../lib/cityMap';
import { LineStop, NearLine, OneLine, StopTimes, hasLines, lineTitle, linesUrl, lineUrl, timesLine, timesUrl } from '../lib/transit';

const K = 'app.components.TransitLines.';
export function TransitLines({ side, layer, at, on, onLine, onStop }: { side: string; layer: string; at: At; on: boolean; onLine: (stops: LineStop[]) => void; onStop: (s: LineStop) => void }) {
  const [near, setNear] = useState<{ lines: NearLine[]; more: number; credit: string } | null>(null); const [one, setOne] = useState<OneLine | null>(null); const [all, setAll] = useState(false); const [err, setErr] = useState(''); const [busy, setBusy] = useState(false);
  const [t, setT] = useState<{ stop: string; says: string } | null>(null); const live = useRef(0); const key = `${at.lat.toFixed(2)},${at.lng.toFixed(2)}`; const show = on && hasLines(layer);
  const shut = () => { setOne(null); setT(null); onLine([]); };
  useEffect(() => () => { live.current = -1; onLine([]); }, []);
  useEffect(() => { shut(); setNear(null); }, [layer]);
  useEffect(() => { if (!show || one) return; let ok = true; const id = setTimeout(() => call<{ lines: NearLine[]; more: number; credit: string }>('GET', linesUrl(side, layer, at)).then(r => { if (ok) { setNear(r); setAll(false); } }).catch(() => { if (ok) setNear(null); }), 400);
    return () => { ok = false; clearTimeout(id); }; }, [show, layer, key, !one]);
  const open = (l: NearLine) => { if (busy) return; const me = ++live.current; setBusy(true); setErr(''); setT(null);
    call<OneLine>('GET', lineUrl(side, l)).then(r => { if (me !== live.current) return; setOne(r); onLine(r.stops); }).catch(e => { if (me === live.current) setErr(e?.message ?? $t(K + 'fail', "Could not open this line")); }).finally(() => { if (live.current >= 0) setBusy(false); }); };
  const stop = (p: LineStop) => { onStop(p); if (!one || !p.live) return; const me = ++live.current; setT({ stop: p.name, says: $t(K + 'asking', "Looking…") });
    const none = $t(K + 'no_live', "No live times here");
    call<StopTimes>('GET', timesUrl(side, one, p.live)).then(r => { if (me === live.current) setT({ stop: p.name, says: r.live ? (r.times.length ? `${$t(K + 'next', "Next:")} ${timesLine(r.times, $t(K + 'now', "now"))}` : $t(K + 'none_soon', "None in the next two hours")) : none }); })
      .catch(() => { if (me === live.current) setT({ stop: p.name, says: none }); }); };
  return <View style={{ marginTop: S.sm }}>
    <Text style={[T.small, { color: C.inkSoft }]}>{layer === 'travelFlights' ? $t(K + 'air', "Airports from the open map. For looking only: no live flight times and no tickets here.")
      : $t(K + 'note', "Stations, stops and lines from open map data; some may be missing. For looking only: no tickets here.")}</Text>
    {err ? <Text style={[T.small, { color: C.pink, marginTop: 6 }]} accessibilityLiveRegion="polite">{err}</Text> : null}
    {one ? <Card style={{ marginTop: S.sm }}>
      <Text style={T.h3}>{lineTitle(one)}</Text>
      <Text style={T.small}>{[one.company, `${one.stops.length} ${$t(K + 'stops', "stops")}`].filter(Boolean).join(' · ')}</Text>
      <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{one.live ? $t(K + 'tap', "Tap a stop to see the next ones") : $t(K + 'no_live', "No live times here")}</Text>
      {(all ? one.stops : one.stops.slice(0, 12)).map((p, i) => <Row key={`${i}-${p.name}`} icon="pin" title={p.name} sub={t?.stop === p.name ? t.says : undefined} onPress={() => stop(p)} />)}
      {one.stops.length > 12 ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={all ? $t(K + 'less', "Show fewer stops") : $t(K + 'all', "Show all stops")} onPress={() => setAll(!all)} /> : null}
      <Text style={[T.small, { color: C.inkSoft, marginTop: 6 }]}>{`${$t(K + 'straight', "The map joins the stops with straight lines.")} ${one.credit}${one.date ? ` · ${one.date}` : ''}`}</Text>
      <Btn small kind="ghost" icon="close" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={$t(K + 'close', "Close this line")} onPress={shut} /></Card>
    : show && near?.lines.length ? <Card style={{ marginTop: S.sm, paddingVertical: vsp(4) }}>
      {(all ? near.lines : near.lines.slice(0, 6)).map(l => <Row key={`${l.set}-${l.id}`} icon="layers" title={lineTitle(l)} sub={`${l.near.name}, ${l.near.km < 0.1 ? 0.1 : l.near.km} km · ${l.stops} ${$t(K + 'stops', "stops")}`} onPress={() => open(l)} />)}
      {near.lines.length > 6 ? <Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={all ? $t(K + 'fewer', "Show fewer lines") : $t(K + 'more', "Show more lines")} onPress={() => setAll(!all)} /> : null}
      <Text style={[T.small, { color: C.inkSoft, margin: 8 }]}>{near.credit}</Text></Card>
    : show && near ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'none', "No lines in our data near here.")}</Text> : null}
  </View>;
}

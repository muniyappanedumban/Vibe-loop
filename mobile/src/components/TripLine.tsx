// Travel timeline cards (owner 27 Dec 2026): the four more kinds of the trip story (lib/tripLine), drawn in the maker and on the posted Drop
// (canvas.tripStory.kind). Our own drawing on the map the admin chose for every map (VibeMap; GET /map/ground): no map chosen, a plain sea and the route.
// Only the person's own stops; the big km is the server's own sum. Reduce Motion: the running map stands at its end.
import React, { useEffect, useMemo, useState } from 'react';
import { Image, Text, View, useWindowDimensions } from 'react-native';
import Svg, { Circle, Line } from 'react-native-svg';
import { call } from '../lib/api';
import { TILE, Z_MIN, tileUrl, tilesFor } from '../lib/cityMap';
import { t as $t, useShownLang } from '../lib/config';
import { dateIn, num } from '../lib/locale';
import { mediaUri } from '../lib/mediaUri';
import { useReduceMotion } from '../lib/motion';
import { type LineKind, type LineStop, byTime, frame, gridOf, labelsFor, legColour, legsOf, monthAt, monthsOf, runAt, runMs, totalsOf, ymOf } from '../lib/tripLine';
import { vfs } from '../theme/tokens';

export type LineStory = { stops: LineStop[]; km: number; days: number; title?: string | null };
type Ground = { url: string; credit: string };
const K = 'app.components.TripLine.', SEA = '#0E2A4A', INK = '#0B1524', nf = (n: number) => num(Math.round(n));
const lit = { textShadowColor: 'rgba(4,10,20,.9)', textShadowRadius: 5, textShadowOffset: { width: 0, height: 1 } } as const;
let asked: Promise<Ground | null> | null = null;
/** The admin's map background, asked once for the whole app; none set, or the server can't be reached: null, and the card draws its plain sea. */
function useGround(want: boolean) { const [g, setG] = useState<Ground | null>(null);
  useEffect(() => { if (!want) return; let on = true; (asked ??= call<{ tiles: Ground | null }>('GET', '/map/ground').then(r => r?.tiles ?? null).catch(() => { asked = null; return null; })).then(t => { if (on) setG(t); }); return () => { on = false; }; }, [want]);
  return g; }
const useLang = useShownLang;
/** "Jul 2026" in the person's language. */
const monthWord = (ym: string, lang?: string) => dateIn(lang, monthAt(ym), { month: 'short', year: 'numeric' });
const useW = () => Math.min(useWindowDimensions().width - 28, 480);
const titleOf = (ts: LineStory) => ts.title || $t(K + 'title', 'My travel timeline');
const dateWord = (at: number, lang?: string) => dateIn(lang, at, { day: 'numeric', month: 'short', year: 'numeric' });

/** Every leg on the map, coloured by its month; the km count up as the marker runs, and the month changes with it. */
function RunCard({ ts, h = 520 }: { ts: LineStory; h?: number }) {
  const w = useW(), lang = useLang(), stops = ts.stops, still = useReduceMotion(), ground = useGround(true);
  const f = useMemo(() => frame(stops, w, h, { top: 132, side: 44, bottom: 84 }), [stops, w, h]), legs = useMemo(() => legsOf(stops), [stops]), names = useMemo(() => labelsFor(f.pts, stops, w), [f, stops, w]);
  const [u, setU] = useState(1);
  useEffect(() => { if (still || stops.length < 2) { setU(1); return; } const ms = runMs(stops.length), t0 = Date.now(); setU(0); const tick = setInterval(() => setU(Math.min(1, ((Date.now() - t0) % (ms + 2600)) / ms)), 66); return () => clearInterval(tick); }, [stops, still]);
  const r = runAt(stops, legs, u), done = u >= 1, l = r ? legs[r.leg] : undefined, part = r && l ? (l.km > 0 ? Math.min(1, (r.km - (l.upTo - l.km)) / l.km) : 1) : 1;
  const a = r ? f.pts[r.leg] : undefined, b = r ? f.pts[r.leg + 1] ?? a : undefined, head = a && b ? { x: a.x + (b.x - a.x) * part, y: a.y + (b.y - a.y) * part } : a;
  const tiles = ground && f.z >= Z_MIN ? tilesFor(f.mid, f.z, w / f.k, h / f.k, 30) : [], grid = useMemo(() => gridOf(f, w, h), [f, w, h]), reached = (i: number) => done || (r ? i <= r.leg : false), from = r ? stops[r.leg]?.place : null, to = r ? stops[r.leg + 1]?.place : null;
  return (
    <View style={{ width: w, height: h, borderRadius: 22, overflow: 'hidden', backgroundColor: SEA, alignSelf: 'center' }} accessible accessibilityLabel={`${titleOf(ts)}: ${nf(ts.km)} km, ${stops.length} ${$t(K + 'stops', 'stops')}`}>
      {tiles.map(t => <Image key={`${t.x}_${t.y}`} source={{ uri: tileUrl(ground!.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left * f.k, top: t.top * f.k, width: TILE * f.k + 0.5, height: TILE * f.k + 0.5 }} />)}
      {tiles.length ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(8,18,36,.34)' }} /> : null}
      <Svg width={w} height={h} style={{ position: 'absolute' }}>
        {tiles.length ? null : <>{grid.xs.map(x => <Line key={'x' + x} x1={x} y1={0} x2={x} y2={h} stroke="rgba(255,255,255,.07)" strokeWidth={1} />)}{grid.ys.map(y => <Line key={'y' + y} x1={0} y1={y} x2={w} y2={y} stroke="rgba(255,255,255,.07)" strokeWidth={1} />)}</>}
        {legs.map((g, i) => { const p = f.pts[i], q = f.pts[i + 1]; if (!p || !q) return null; const was = done || (r ? i < r.leg : false), now = !done && r?.leg === i, e = now && head ? head : q;
          return <React.Fragment key={i}>
            {was || now ? null : <Line x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke="rgba(255,255,255,.22)" strokeWidth={2} strokeDasharray="2 6" strokeLinecap="round" />}
            {was || now ? <><Line x1={p.x} y1={p.y} x2={e.x} y2={e.y} stroke="rgba(4,10,20,.55)" strokeWidth={7} strokeLinecap="round" /><Line x1={p.x} y1={p.y} x2={e.x} y2={e.y} stroke={legColour(g.ym)} strokeWidth={4} strokeLinecap="round" /></> : null}
          </React.Fragment>; })}
        {f.pts.map((p, i) => <Circle key={i} cx={p.x} cy={p.y} r={4} fill={reached(i) ? '#fff' : 'rgba(255,255,255,.4)'} stroke={INK} strokeWidth={1.5} />)}
        {head ? <><Circle cx={head.x} cy={head.y} r={11} fill="rgba(255,255,255,.25)" /><Circle cx={head.x} cy={head.y} r={7} fill={l ? legColour(l.ym) : '#fff'} stroke="#fff" strokeWidth={3} /></> : null}
      </Svg>
      {names.filter(n => reached(n.i)).map(n => <Text key={n.i} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8} style={{ position: 'absolute', left: Math.max(6, Math.min(w - 126, n.x - 60)), top: n.y - 24, width: 120, textAlign: 'center', color: '#fff', fontWeight: '800', fontSize: vfs(12), ...lit }}>{n.text}</Text>)}
      <View pointerEvents="none" style={{ position: 'absolute', left: 14, right: 14, top: 14, alignItems: 'center' }}>
        <Text accessibilityLiveRegion="none" numberOfLines={1} adjustsFontSizeToFit style={{ color: '#fff', fontWeight: '900', fontSize: vfs(40), letterSpacing: 0.5, ...lit }}>{nf(done ? ts.km : r?.km ?? 0)} km</Text>
        <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(14), ...lit }}>{r ? monthWord(r.ym, lang) : ''}</Text>
        <Text numberOfLines={2} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(18), textAlign: 'center', marginTop: 4, ...lit }}>{titleOf(ts)}</Text>
      </View>
      <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(6,12,22,.8)', paddingHorizontal: 14, paddingVertical: 10 }}>
        <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15) }}>{done || !l ? `${stops.length} ${$t(K + 'stops', 'stops')}, ${ts.days} ${$t(K + 'days', 'days')}` : [from, to].filter(Boolean).join(' → ') || `${$t(K + 'leg', 'Leg')} ${r!.leg + 1}`}</Text>
        <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8} style={{ color: l ? legColour(l.ym) : '#fff', fontWeight: '700', fontSize: vfs(13) }}>{done || !l ? `${monthWord(ymOf(stops[0]?.at ?? 0), lang)} ${$t(K + 'to', 'to')} ${monthWord(ymOf(stops[stops.length - 1]?.at ?? 0), lang)}` : `+${nf(l.km)} km`}</Text>
        {tiles.length && ground?.credit ? <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8} style={{ color: 'rgba(255,255,255,.7)', fontSize: vfs(10), marginTop: 2 }}>{ground.credit}</Text> : null}
      </View>
    </View>
  );
}

const Shell = ({ ts, w, children, say }: { ts: LineStory; w: number; children: React.ReactNode; say: string }) => (
  <View style={{ width: w, borderRadius: 22, overflow: 'hidden', backgroundColor: INK, alignSelf: 'center', padding: 16, gap: 12 }} accessibilityLabel={say}>
    <View><Text numberOfLines={2} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(18) }}>{titleOf(ts)}</Text>
      <Text style={{ color: 'rgba(255,255,255,.75)', fontSize: vfs(13) }}>{nf(ts.km)} km, {ts.stops.length} {$t(K + 'stops', 'stops')}</Text></View>
    {children}
  </View>);

/** One line down the page, a month at a time. */
function MonthsCard({ ts }: { ts: LineStory }) {
  const w = useW(), lang = useLang(), rows = useMemo(() => monthsOf(ts.stops), [ts.stops]);
  return (
    <Shell ts={ts} w={w} say={`${titleOf(ts)}: ${rows.length} ${$t(K + 'months', 'months')}, ${nf(ts.km)} km`}>
      <View>{rows.map((m, i) => <View key={m.ym} style={{ flexDirection: 'row', gap: 12 }}>
        <View style={{ width: 16, alignItems: 'center' }}><View style={{ width: 3, height: 6, backgroundColor: i ? 'rgba(255,255,255,.25)' : 'transparent' }} /><View style={{ width: 14, height: 14, borderRadius: 7, backgroundColor: legColour(m.ym), borderWidth: 2, borderColor: '#fff' }} /><View style={{ width: 3, flex: 1, backgroundColor: i + 1 < rows.length ? 'rgba(255,255,255,.25)' : 'transparent' }} /></View>
        <View style={{ flex: 1, paddingBottom: 14 }}>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 6 }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15) }}>{monthWord(m.ym, lang)}</Text><Text style={{ color: legColour(m.ym), fontWeight: '800', fontSize: vfs(15) }}>{m.km >= 1 ? `+${nf(m.km)} km` : `${m.stops} ${$t(K + 'stops', 'stops')}`}</Text></View>
          {m.places.length ? <Text numberOfLines={3} style={{ color: 'rgba(255,255,255,.8)', fontSize: vfs(13), marginTop: 2 }}>{m.places.join(', ')}</Text> : null}
        </View></View>)}</View>
    </Shell>);
}

/** The stops as photo cards along a line; a stop without a photo keeps its place and its words. Small pictures, so a year stays one card and not a page. */
function PhotosCard({ ts, most = 8 }: { ts: LineStory; most?: number }) {
  const w = useW(), lang = useLang(), st = useMemo(() => byTime(ts.stops), [ts.stops]), shown = st.slice(0, most), more = st.length - shown.length;
  return (
    <Shell ts={ts} w={w} say={`${titleOf(ts)}: ${st.length} ${$t(K + 'stops', 'stops')}`}>
      <View>{shown.map((s, i) => { const c = legColour(ymOf(s.at)), uri = s.photo ? mediaUri(s.photo) : null; return <View key={i} style={{ flexDirection: 'row', gap: 12 }}>
        <View style={{ width: 16, alignItems: 'center' }}><View style={{ width: 3, height: 10, backgroundColor: i ? c : 'transparent' }} /><View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: c, borderWidth: 2, borderColor: '#fff' }} /><View style={{ width: 3, flex: 1, backgroundColor: i + 1 < shown.length || more > 0 ? c : 'transparent' }} /></View>
        <View style={{ flex: 1, flexDirection: 'row', gap: 10, paddingBottom: 14 }}>
          {uri ? <Image source={{ uri }} accessible={false} style={{ width: 76, height: 76, borderRadius: 14, backgroundColor: 'rgba(255,255,255,.08)' }} /> : null}
          <View style={{ flex: 1, gap: 2 }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15) }}>{s.place ?? $t(K + 'a_stop', 'A stop')}</Text>
            <Text style={{ color: c, fontWeight: '700', fontSize: vfs(13) }}>{dateWord(s.at, lang)}</Text>
            {s.note ? <Text numberOfLines={2} style={{ color: 'rgba(255,255,255,.85)', fontSize: vfs(13) }}>{s.note}</Text> : null}</View>
        </View></View>; })}</View>
      {more > 0 ? <Text style={{ color: 'rgba(255,255,255,.8)', fontSize: vfs(13) }}>{`+${more} ${$t(K + 'more_stops', 'more stops')}`}</Text> : null}
    </Shell>);
}

const Num = ({ n, word }: { n: string; word: string }) => <View style={{ flexGrow: 1, flexBasis: '40%', borderRadius: 14, backgroundColor: 'rgba(255,255,255,.07)', padding: 12 }}><Text numberOfLines={1} adjustsFontSizeToFit style={{ color: '#fff', fontWeight: '900', fontSize: vfs(24) }}>{n}</Text><Text style={{ color: 'rgba(255,255,255,.75)', fontSize: vfs(13) }}>{word}</Text></View>;
/** One card of totals, with the whole way as a small drawing. */
function YearCard({ ts }: { ts: LineStory }) {
  const w = useW(), lang = useLang(), t = useMemo(() => totalsOf(ts.stops), [ts.stops]), st = useMemo(() => byTime(ts.stops), [ts.stops]);
  const sw = w - 32, sh = 132, f = useMemo(() => frame(st, sw, sh, { top: 14, side: 18, bottom: 14 }), [st, sw]), legs = useMemo(() => legsOf(st), [st]);
  if (!t) return null;
  return (
    <Shell ts={ts} w={w} say={`${titleOf(ts)}: ${nf(ts.km)} km, ${t.places} ${$t(K + 'places', 'places')}, ${t.days} ${$t(K + 'days_out', 'days on the way')}`}>
      <View style={{ height: sh, borderRadius: 14, backgroundColor: SEA, overflow: 'hidden' }}><Svg width={sw} height={sh}>
        {legs.map((g, i) => { const p = f.pts[i], q = f.pts[i + 1]; return p && q ? <Line key={i} x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke={legColour(g.ym)} strokeWidth={3} strokeLinecap="round" /> : null; })}
        {f.pts.map((p, i) => <Circle key={i} cx={p.x} cy={p.y} r={3} fill="#fff" />)}</Svg></View>
      <Text numberOfLines={1} adjustsFontSizeToFit style={{ color: '#fff', fontWeight: '900', fontSize: vfs(44) }}>{nf(ts.km)} km</Text>
      <Text style={{ color: 'rgba(255,255,255,.8)', fontSize: vfs(13), marginTop: -8 }}>{`${dateWord(t.first, lang)} ${$t(K + 'to', 'to')} ${dateWord(t.last, lang)}`}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        <Num n={nf(t.places)} word={$t(K + 'places', 'places')} /><Num n={nf(t.days)} word={$t(K + 'days_out', 'days on the way')} /><Num n={nf(t.months)} word={$t(K + 'months', 'months')} /><Num n={nf(st.length)} word={$t(K + 'stops', 'stops')} /></View>
      {t.longest ? <Text style={{ color: '#fff', fontSize: vfs(14) }}><Text style={{ fontWeight: '800' }}>{$t(K + 'longest', 'Longest leg')}: </Text>{[t.longest.from, t.longest.to].filter(Boolean).join(' → ')}{t.longest.from || t.longest.to ? ', ' : ''}{nf(t.longest.km)} km</Text> : null}
      {t.busiest ? <Text style={{ color: '#fff', fontSize: vfs(14) }}><Text style={{ fontWeight: '800' }}>{$t(K + 'busiest', 'Most km in')}: </Text><Text style={{ color: legColour(t.busiest) }}>{monthWord(t.busiest, lang)}</Text></Text> : null}
    </Shell>);
}

/** The card of a timeline kind. The loop map is the maker's own card (screens/TripStory). */
export function TripLineCard({ ts, kind }: { ts: LineStory; kind: Exclude<LineKind, 'loop'> }) {
  if (!ts?.stops?.length) return null;
  return kind === 'run' ? <RunCard ts={ts} /> : kind === 'months' ? <MonthsCard ts={ts} /> : kind === 'photos' ? <PhotosCard ts={ts} /> : <YearCard ts={ts} />;
}

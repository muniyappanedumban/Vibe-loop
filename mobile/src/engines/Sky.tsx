// The live sky behind the greeting (features.liveSky, OFF; owner yes 26 Dec 2026): on Home, My Day and Travel, where the admin wants it (defaults.engines.skyPlaces). Sun, moon and stars come from the clock and the
// state in the profile; weather and warnings come from our staff (backend/app/live_sky.py). The place of the person is never asked. Without a connection the sky of the clock is still right.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Pressable, Text, useWindowDimensions, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { shownLang, t as $t, useConfig, useShownLang, useSwitch } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { openRoute } from '../lib/guard';
import { lowBatteryNow } from '../lib/lowBattery';
import { useReduceMotion } from '../lib/motion';
import { Icon } from '../components/Icon';
import { C, S, T, vfs } from '../theme/tokens';
import { useChoice } from './choice';
import { useKept } from './keep';
import { pointOf, skyAt, stateNear, WEATHERS, type Weather } from './skyRules';
import { landOf, SkyArt } from './skyArt';

const K = 'app.engines.Sky.';
export type SkyPlace = 'home' | 'myday' | 'travel' | 'chat'; const PLACES: SkyPlace[] = ['home', 'myday', 'travel', 'chat'];
type Warn = { id: string; kind: string; words: string; until: number };
type Now = { state: string | null; name: string | null; weather: Weather | null; high: number | null; air: number | null; warnings: Warn[]; at: number };
const NONE: Now = { state: null, name: null, weather: null, high: null, air: null, warnings: [], at: 0 }, FRESH = 20 * 60_000, OLD = 6 * 3_600_000;
const read = (r: any): Now => (r && typeof r === 'object' && Array.isArray(r.warnings) ? { ...NONE, ...r, weather: (WEATHERS as readonly string[]).includes(r.weather) ? r.weather : null } : NONE);
/** Whether the sky is shown in this place for this person. */
export function useSkyIn(where: SkyPlace): boolean { const on = useSwitch('liveSky'), places = useChoice('skyPlaces', PLACES as string[]); return on && places.includes(where); }

/** What the server says of the state's weather: asked at most every twenty minutes, kept on the phone, and forgotten when it is older than six hours. */
export function useWeather(on: boolean): Now {
  const [kept, put, ready] = useKept<Now>('sky', NONE, read), me = useSession(s => s.activeId), here = useIsFocused(), busy = useRef(false);
  useEffect(() => { if (!on || !ready || !here || busy.current || !online() || Date.now() - kept.at < FRESH) return; busy.current = true; const who = scope(); call<Now>('GET', '/sky/now').then(x => { if (same(who)) put({ ...read(x), at: Date.now() }); }).catch(() => { /* the sky of the clock is still right */ }).finally(() => { busy.current = false; }); }, [on, ready, here, me, kept.at]);
  const now = Date.now(); return now - kept.at > OLD ? { ...NONE, state: kept.state, name: kept.name } : { ...kept, warnings: kept.warnings.filter(w => w.until > now) };
}
/** The time in steps of one minute, only while the page is in front. */
function useMinute(run: boolean): number {
  const [t, setT] = useState(() => Date.now()); const here = useIsFocused(), [awake, setAwake] = useState(true); useEffect(() => { const a = AppState.addEventListener('change', s => setAwake(s === 'active')); return () => a.remove(); }, []);
  useEffect(() => { if (!run || !here || !awake) return; setT(Date.now()); const i = setInterval(() => setT(Date.now()), 60_000); return () => clearInterval(i); }, [run, here, awake]); return t;
}
export const weatherName = (w: Weather) => ({ clear: $t(K + 'clear', 'Clear'), cloud: $t(K + 'cloud', 'Cloudy'), rain: $t(K + 'rain', 'Rain'), storm: $t(K + 'storm', 'Storm'), fog: $t(K + 'fog', 'Fog'), hot: $t(K + 'hot', 'Hot'), cold: $t(K + 'cold', 'Cold') })[w];
/** What to do about it, in our own words, in the person's language. What staff wrote comes after. */
const advice = (k: string): string => ({ heat: $t(K + 'a_heat', 'Very hot today. Drink water often and stay out of the sun from 12 to 4.'), rain: $t(K + 'a_rain', 'Heavy rain today. Stay away from water on the road.'), storm: $t(K + 'a_storm', 'Storm today. Stay inside, away from trees and electric poles.'), air: $t(K + 'a_air', 'The air is bad today. Keep the windows closed and wear a mask outside.'),
  cold: $t(K + 'a_cold', 'Very cold today. Keep warm, and look after old people and babies.'), fog: $t(K + 'a_fog', 'Thick fog. Drive slowly, with your lights low.'), sea: $t(K + 'a_sea', 'The sea is rough today. Do not go into the water.') } as Record<string, string>)[k] ?? '';

/** "Saturday, 26 December" in the person's language. */
export function dayWords(): string { const lang = shownLang(useConfig.getState().cfg); try { return new Date().toLocaleDateString(`${lang || 'en'}-IN`, { weekday: 'long', day: 'numeric', month: 'long' }); } catch { return new Date().toDateString(); } }
/** `at`: another place than one's own (a place to travel to). Our staff's weather belongs to the state of the person, so there it is left out. */
export function SkyCard({ where, title, sub, at, style }: { where: SkyPlace; title: string; sub?: string; at?: { lat: number; lng: number }; style?: any }) {
  const on = useSkyIn(where), mine = useWeather(on && !at), lat = at?.lat, lng = at?.lng, got = useMemo(() => (lat !== undefined && lng !== undefined ? { ...NONE, state: stateNear(lat, lng) } : mine), [mine, lat, lng]), t = useMinute(on), rm = useReduceMotion(), here = useIsFocused(), cfg = useConfig(s => s.cfg), lang = useShownLang(), stars = useSwitch('starMap'); const [w, setW] = useState(0), [open, setOpen] = useState(''), id = useMemo(() => 'sky' + Math.random().toString(36).slice(2), []), { fontScale } = useWindowDimensions();
  const slow = isLowEnd() || lowBatteryNow(cfg), sky = useMemo(() => skyAt(t, lat !== undefined && lng !== undefined ? [lat, lng] : pointOf(got.state), got.weather, slow ? 24 : 60), [t, lat, lng, got.state, got.weather, slow]); if (!on) return null;
  const clock = (ms: number) => { try { return new Date(ms).toLocaleTimeString(`${lang || 'en'}-IN`, { hour: 'numeric', minute: '2-digit' }); } catch { return new Date(ms).toTimeString().slice(0, 5); } };
  const facts = at ? '' : [got.weather ? [weatherName(got.weather), got.high !== null ? `${got.high}°` : ''].filter(Boolean).join(' ') : got.high !== null ? `${got.high}°` : '', sky.next ? (sky.next.what === 'rise' ? $t(K + 'rise', 'Sunrise {t}') : $t(K + 'set', 'Sunset {t}')).replace('{t}', clock(sky.next.ms)) : '', got.name && got.weather ? got.name : ''].filter(Boolean).join(' · ');
  const height = Math.round(150 * Math.min(1.35, Math.max(1, fontScale * 0.92))), soft = { textShadowColor: 'rgba(4,10,30,.55)', textShadowRadius: 6, textShadowOffset: { width: 0, height: 1 } };
  return <View style={[{ marginBottom: S.md, gap: S.sm }, style]}>
    <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} style={{ minHeight: height, borderRadius: 24, overflow: 'hidden', backgroundColor: sky.colours.top }}>
      <View style={{ position: 'absolute', left: 0, top: 0 }}>{w ? <SkyArt sky={sky} kind={got.weather} land={landOf(got.state)} width={w} height={height} move={here && !rm && !slow} id={id} /> : null}</View>
      <View style={{ padding: S.md, gap: 2 }}><Text accessibilityRole="header" style={[{ color: '#fff', fontSize: vfs(24), lineHeight: vfs(30), fontWeight: '800' }, soft]}>{title}</Text>{sub ? <Text style={[{ color: '#fff', fontSize: vfs(14), fontWeight: '600' }, soft]}>{sub}</Text> : null}{facts ? <Text style={[{ color: '#fff', fontSize: vfs(13), fontWeight: '600' }, soft]}>{facts}</Text> : null}</View>
      {stars && sky.up < -6 ? <Pressable accessibilityRole="button" onPress={() => openRoute('StarMap')} style={{ position: 'absolute', right: S.sm, bottom: S.sm, minHeight: 44, borderRadius: 22, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(5,10,31,.82)' }}><Icon name="star" size={16} color="#FFD27A" /><Text style={{ color: '#fff', fontSize: vfs(13), fontWeight: '700' }}>{$t(K + 'stars', 'Which star is that?')}</Text></Pressable> : null}</View>
    {got.warnings.slice(0, 3).map(x => { const a = advice(x.kind), more = open === x.id, long = !!a && !!x.words; return <Pressable key={x.id} accessibilityRole={long ? 'button' : 'text'} accessibilityState={long ? { expanded: more } : undefined} onPress={long ? () => setOpen(more ? '' : x.id) : undefined} style={{ minHeight: 48, borderRadius: 16, paddingHorizontal: S.md, paddingVertical: S.sm, flexDirection: 'row', alignItems: 'center', gap: S.sm, backgroundColor: C.dangerSoft }}>
      <Icon name="bell" size={18} color={C.danger} /><Text style={[T.body, { flex: 1, color: C.ink }]}>{a || x.words}{more && x.words ? ` ${x.words}` : ''}</Text>{long ? <Icon name="chevron" size={16} color={C.inkSoft} /> : null}</Pressable>; })}</View>;
}

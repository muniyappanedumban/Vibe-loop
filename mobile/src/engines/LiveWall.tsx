// "Live wallpaper" (features.liveWallpaper, OFF; owner yes 26 Dec 2026): the sky of the hour behind the home screen, a person's own photo with the light of the hour, or their own short film. Moving wallpapers are an Android thing
// (modules/loopvib-wall, from the next app build on); an iPhone lets no app do it, there and on the web the sky can be saved as a picture. The pictures are drawn and kept on this phone; the sun is reckoned for the middle of the state.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Platform, useWindowDimensions, View } from 'react-native';
import Svg, { Circle, Defs, G, LinearGradient, Path, RadialGradient, Rect, Stop } from 'react-native-svg';
import { requireOptionalNativeModule } from 'expo';
import { t as $t } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { pickMedia } from '../lib/media';
import { useReduceMotion } from '../lib/motion';
import { savePng } from '../lib/savePng';
import { Btn, Card, Chip } from '../components/UI';
import { Head, Note, Page, useDo, wrap } from '../ideas/kit';
import { C, R, S } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { forPhoto, forSky, shots, type Shot } from './dayWall';
import { landOf, Scene, type Land } from './skyArt';
import { useWeather } from './Sky';
import { moonShape, pointOf, skyAt, type Sky } from './skyRules';
import { forget, smallCopy } from './smallCopy';
import { TINT } from './starsRules';

const K = 'app.engines.LiveWall.', KINDS = ['sky', 'photo', 'film'], W = 360, H = 780, SCENE = 190;
const N: any = Platform.OS === 'android' ? requireOptionalNativeModule('LoopvibWall') : null;
const can = (): boolean => { try { return !!N?.can(); } catch { return false; } }, nowOn = (): string => { try { return N?.now() ?? ''; } catch { return ''; } };
const nameOf = (f: string): string => ({ 'night.png': $t(K + 'night', 'Night'), 'dawn.png': $t(K + 'dawn', 'Dawn'), 'rise.png': $t(K + 'rise', 'Sunrise'), 'morning.png': $t(K + 'morning', 'Morning'), 'noon.png': $t(K + 'noon', 'Noon'), 'late.png': $t(K + 'late', 'Afternoon'), 'set.png': $t(K + 'set', 'Sunset'), 'dusk.png': $t(K + 'dusk', 'Dusk') } as Record<string, string>)[f] ?? '';

/** The sky as one tall drawing, so that it can be made into a picture. Words of the home screen stand on it: the upper part stays calm. */
const Tall = React.forwardRef<any, { sky: Sky; land: Land; width: number }>(function Tall({ sky, land, width }, ref) {
  const night = sky.up < -5, dim = Math.max(0.42, Math.min(0.78, 0.42 + (-sky.up / 30) * 0.4)), ink = `rgba(7,14,38,${night ? 0.92 : dim})`, far = `rgba(9,18,50,${night ? 0.6 : dim * 0.42})`, sun = sky.sun && { x: sky.sun.x * W, y: 60 + sky.sun.y * (H - SCENE) }, moon = sky.moon && { x: Math.max(46, Math.min(W - 46, sky.moon.x * W)), y: 70 + sky.moon.y * (H - SCENE - 60) }, deep = sky.up < 12, k = SCENE / 120;
  return <Svg ref={ref} width={width} height={(width * H) / W} viewBox={`0 0 ${W} ${H}`}>
    <Defs><LinearGradient id="wg" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={sky.colours.top} /><Stop offset="0.58" stopColor={sky.colours.mid} /><Stop offset="1" stopColor={sky.colours.low} /></LinearGradient>
      <RadialGradient id="ws" cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor={deep ? '#FFD9A0' : '#FFF6D6'} stopOpacity={0.95} /><Stop offset="0.3" stopColor={deep ? '#FFB25E' : '#FFE9A8'} stopOpacity={0.45} /><Stop offset="1" stopColor={deep ? '#FFB25E' : '#FFE9A8'} stopOpacity={0} /></RadialGradient></Defs>
    <Rect width={W} height={H} fill="url(#wg)" />{sky.stars.map((s, i) => <Circle key={i} cx={s.x * W} cy={s.y * (H - SCENE * 0.6)} r={s.r} fill={TINT[s.c] ?? '#fff'} />)}
    {sun ? <><Circle cx={sun.x} cy={sun.y} r={120} fill="url(#ws)" /><Circle cx={sun.x} cy={sun.y} r={22} fill={deep ? '#FFE0A6' : '#FFFBEA'} /></> : null}
    {moon && sky.moon ? <G transform={`translate(${moon.x} ${moon.y})`}><Circle r={40} fill="#fff" fillOpacity={0.07} /><Circle r={20} fill="#22305E" fillOpacity={0.55} /><G transform={`rotate(${sky.moon.grows ? 48 : -48})`}><Path d={moonShape(20, sky.moon.lit, sky.moon.grows)} fill="#FFF7E2" /></G></G> : null}
    <G transform={`translate(${(W - 360 * k) / 2} ${H - SCENE}) scale(${k})`}><Scene land={land} ink={ink} far={far} lamp={sky.up < -2} /></G></Svg>;
});
const fresh = () => new Promise<void>(ok => setTimeout(ok, 60));

export function LiveWall() {
  const may = useChoice('wallKinds', KINDS), fps = useMost('wallFps', 12), mb = useMost('wallMb', 60), rm = useReduceMotion(), { width } = useWindowDimensions(), { run, busy, toast, show } = useDo(), kept = useWeather(false).state;
  const at = useMemo(() => pointOf(kept), [kept]), land = landOf(kept), day = useMemo(() => shots(Date.now(), at), [at]), [pick, setPick] = useState(''), [job, setJob] = useState<Shot | null>(null), [able] = useState(can), [on, setOn] = useState(nowOn), art = useRef<any>(null), small = isLowEnd() ? 720 : 1080;
  const seen = day.find(d => d.file === pick), sky = useMemo(() => skyAt(seen?.ms ?? Date.now(), at, null, 90), [seen, at]), jobSky = useMemo(() => (job ? skyAt(job.ms, at, null, 90) : null), [job, at]), wait = useRef<((png: string) => void) | null>(null), low = isLowEnd() || rm;
  useEffect(() => { const s = AppState.addEventListener('change', x => { if (x === 'active') setOn(nowOn()); }); return () => s.remove(); }, []);
  // one picture after the other: each is drawn out of sight, read, and only then the next one begins
  useEffect(() => { if (!job) return; let live = true; const t = setTimeout(() => { const v = art.current; if (!v?.toDataURL) return; v.toDataURL((x: string) => { if (live) wait.current?.(x.replace(/^data:image\/png;base64,/, '').replace(/\s/g, '')); }, { width: small, height: Math.round((small * H) / W) }); }, 120); return () => { live = false; clearTimeout(t); }; }, [job, small]);
  const draw = async (s: Shot): Promise<string> => { const png = new Promise<string>((ok, no) => { const t = setTimeout(() => no(new Error($t(K + 'no', 'The picture could not be made here.'))), 15_000); wait.current = x => { clearTimeout(t); wait.current = null; if (x) ok(x); else no(new Error($t(K + 'no', 'The picture could not be made here.'))); }; }); setJob(s); try { return await png; } finally { setJob(null); await fresh(); } };
  const save = () => run(async () => { const s = seen ?? { file: 'now.png', ms: Date.now(), up: 0, way: 'b' as const }; if (await savePng(await draw(s), 'loopvib-sky')) show($t(K + 'saved', 'Picture saved')); });
  const open = (film: boolean) => { if (!N.open(film)) show($t(K + 'no_set', 'This phone does not let apps set a moving wallpaper.'), 'err'); };
  const setSky = () => run(async () => { const { File, Paths } = require('expo-file-system');
    for (const s of day) { const f = new File(Paths.cache, `wall-${s.file}`); try { await f.write(await draw(s), { encoding: 'base64' }); if (!(await N.put(f.uri, s.file, 40e6))) throw new Error($t(K + 'room', 'There is no room for the pictures on this phone.')); } finally { try { f.delete(); } catch { /* not written */ } } }
    N.rules(JSON.stringify(forSky(day, at, fps, low, Date.now()))); open(false); });
  const setPhoto = () => run(async () => { const p = await pickMedia('gallery', 'images'); if (!p) return; const c = await smallCopy(p.uri, p.width ?? 0, p.height ?? 0, 2400), ok = await N.put(c?.uri ?? p.uri, 'photo.jpg', 40e6); if (c) forget(c.uri); if (!ok) return show($t(K + 'big', 'This one is too big or cannot be read. Choose another one.'), 'err'); N.rules(JSON.stringify(forPhoto(at, fps, low, Date.now()))); open(false); });
  const setFilm = () => run(async () => { const p = await pickMedia('gallery', 'videos'); if (!p) return; if (!(await N.put(p.uri, 'film.mp4', mb * 1e6))) return show($t(K + 'big', 'This one is too big or cannot be read. Choose another one.'), 'err'); open(true); });
  const box = Math.min(width * 0.52, 220);
  return <Page title={$t(K + 'title', 'Live wallpaper')} sub={$t(K + 'sub', 'Your home screen follows the time of day')} toast={toast}>
    {may.includes('sky') ? <Card style={{ gap: S.sm, alignItems: 'center' }}>
      <View accessible accessibilityRole="image" accessibilityLabel={`${$t(K + 'look', 'The sky')}: ${seen ? nameOf(seen.file) : $t(K + 'now', 'Now')}`} style={{ borderRadius: R.lg, overflow: 'hidden', borderWidth: 1, borderColor: C.line }}><Tall sky={sky} land={land} width={box} /></View>
      <View style={wrap}><Chip label={$t(K + 'now', 'Now')} active={!seen} onPress={() => setPick('')} />{day.map(d => <Chip key={d.file} label={nameOf(d.file)} active={d.file === pick} onPress={() => setPick(d.file)} />)}</View>
      {able ? <Btn icon="image" title={busy ? $t(K + 'busy', 'Making the pictures…') : $t(K + 'set_sky', 'Set this sky')} disabled={busy || !day.length} onPress={setSky} /> : null}<Btn small kind="ghost" icon="download" title={$t(K + 'save', 'Save this one as a picture')} disabled={busy} onPress={save} />
      {on === 'sky' ? <Note>{$t(K + 'on', 'It is behind your home screen now. Set it again after some weeks, so sunrise and moon stay right.')}</Note> : null}</Card> : null}
    {able && (may.includes('photo') || may.includes('film')) ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'own', 'Something of your own')}</Head><View style={wrap}>{may.includes('photo') ? <Btn small icon="camera" title={$t(K + 'photo', 'My photo')} disabled={busy} onPress={setPhoto} /> : null}{may.includes('film') ? <Btn small icon="film" title={$t(K + 'film', 'My video')} disabled={busy} onPress={setFilm} /> : null}</View>
      <Note>{$t(K + 'own_w', 'A photo gets the light of the hour: warm in the morning and evening, deep blue at night. A video plays without sound. Both stay on this phone.')}</Note></Card> : null}
    <Card><Note>{able ? $t(K + 'phone', 'Your phone shows it first and asks before it is set. It rests when nobody looks and when the battery is low. To take it away, choose another wallpaper in the settings of your phone.') : Platform.OS === 'android' ? $t(K + 'newer', 'To let it move behind your home screen, this phone needs the newest app. You can save the sky as a picture now.') : $t(K + 'pic', 'Only Android phones let an app move the wallpaper. Here you can save the sky as a picture and choose it in your settings.')}</Note></Card>
    {job && jobSky ? <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ position: 'absolute', left: -4000, top: 0 }}><Tall key={job.file} ref={art} sky={jobSky} land={land} width={W} /></View> : null}
  </Page>;
}

// The live engines (owner 26 Dec 2026, all OFF; backend app/engines27.py and app/live_page.py). One page for all of them: our own server gives the drawing page, a locked web view
// (phones) or frame (web app) shows it, and the person's photo is handed to it on the phone. The photo is not uploaded; the finished picture goes to Create and nothing is posted by itself.
import { madeFrom } from '../../lib/mineMark';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Platform, Text, View, useWindowDimensions } from 'react-native';
import { useSession } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { useEngineRun } from '../../lib/engineRun';
import { bakeFrag, PLAIN } from '../../lib/glBake';
import { ALBUM, clipSecs, forPage, heard, LiveKey, MAY_PHOTO, NO_CUT, Own, ownOf, pageAddress, startValues, tell, TYPED, WORDS_ONLY } from '../../lib/liveEngines';
import { pickMany, pickMedia } from '../../lib/media';
import { FILE as MINE } from '../../lib/myAvatar';
import { toCreate } from '../../lib/toCreate';
import { C, S, T } from '../../theme/tokens';
import { SlideBar } from '../SlideBar';
import { Btn, Chip, Field, ToggleRow } from '../UI';
import { craftWords } from './live27/craftWords'; import { crowdWords } from './live27/crowdWords'; import { festWords } from './live27/festWords'; import { roadWords } from './live27/roadWords'; import { shopWords } from './live27/shopWords'; import type { LiveWords } from './live27/words';
const K = 'app.components.engines.LivePhoto.';
const more = () => [crowdWords(), shopWords(), roadWords(), craftWords(), festWords()], among = (what: keyof LiveWords, s: string) => { for (const p of more()) if (p[what][s] !== undefined) return p[what][s]; return s; };
const label = (s: string): string => (({
  rackBlur: $t(K + 'blur', 'Softness'), insideDepth: $t(K + 'depth', 'Depth'), mixerWarm: $t(K + 'warmth', 'Warmth'), cineSpeed: $t(K + 'speed', 'Speed'), studioRim: $t(K + 'rim', 'Light from the back'), holoBeam: $t(K + 'beam', 'Beam'),
  portalTo: $t(K + 'other_side', 'The other side'), portalSize: $t(K + 'size', 'Size'), materSpin: $t(K + 'light_turns', 'Light turns'), sliceCount: $t(K + 'strips', 'Strips'), behindStyle: $t(K + 'letters', 'Letters'), multiMost: $t(K + 'copies', 'Most copies'),
  expoSecs: $t(K + 'seconds', 'Seconds'), expoLight: $t(K + 'light', 'Light'), innerPlace: $t(K + 'place', 'Place'), wheelsContrast: $t(K + 'contrast', 'Contrast'), wheelsColour: $t(K + 'colour', 'Colour'), medalMetal: $t(K + 'metal', 'Metal'),
  chromeFinish: $t(K + 'finish', 'Finish'), signInk: $t(K + 'ink', 'Ink'), signReplay: $t(K + 'again_self', 'Writes itself again'),
  trailerBeat: $t(K + 'beat', 'Beat'), tableSlide: $t(K + 'slide', 'Slide'), cutsSpeed: $t(K + 'speed', 'Speed'), cutsChange: $t(K + 'cuts_change', 'Another cut each time'), wallRoller: $t(K + 'roller', 'Roller'), ticketLook: $t(K + 'ticket_look', 'Picture'), sculptTurn: $t(K + 'turning', 'Turning'), tunnelDrift: $t(K + 'drift', 'Drift'),
  posterFirst: $t(K + 'layout', 'Layout'), dollyPull: $t(K + 'strength', 'Strength'), scenePerson: $t(K + 'person_size', 'Size of the person'), sceneRain: $t(K + 'rain_mist', 'Rain and mist'), cardShine: $t(K + 'shine', 'Shine'), auraSparks: $t(K + 'sparks', 'Sparks'),
} as Record<string, string>)[s] ?? among('label', s));
const typed = (w: string): string => (({ word: $t(K + 'your_word', 'Your word'), film: $t(K + 'film_name', 'Film name'), star: $t(K + 'starring', 'Starring'), medal: $t(K + 'medal_words', 'Words on the medal'), card: $t(K + 'card_name', 'Name of the card'), name: $t(K + 'name', 'Name'),
  line: $t(K + 'line', 'Your line'), first: $t(K + 'line_first', 'First line'), second: $t(K + 'line_second', 'Second line'), last: $t(K + 'line_last', 'Last line'), title: $t(K + 'line_title', 'Title') } as Record<string, string>)[w] ?? among('typed', w));
/** The words the page draws itself, and the names of the choices: the page has English inside and gets this phone's language from here. */
const words = (): Record<string, string> => ({
  Clear: $t(K + 'p_clear', 'Clear'), Near: $t(K + 'p_near', 'Near'), Far: $t(K + 'p_far', 'Far'), 'Look around': $t(K + 'p_look', 'Look around'), 'One photo, with depth': $t(K + 'p_one', 'One photo, with depth'), 'Paint with your finger': $t(K + 'p_paint', 'Paint with your finger'),
  'Only the painted part moves': $t(K + 'p_only', 'Only the painted part moves'), 'Tap where you want to be': $t(K + 'p_tap', 'Tap where you want to be'), '{n} in one picture': $t(K + 'p_n', '{n} in one picture'), 'Draw with light': $t(K + 'p_draw', 'Draw with light'), 'Shutter open {n} s': $t(K + 'p_open', 'Light is on for {n} s'),
  'Through the window: ': $t(K + 'p_window', 'Through the window: '), 'Move your finger over it': $t(K + 'p_move', 'Move your finger over it'), 'Drag to turn the light': $t(K + 'p_turn', 'Drag to turn the light'), 'Tap to strike again, drag to spin': $t(K + 'p_strike', 'Tap to strike again, drag to spin'), 'Sign with your finger': $t(K + 'p_sign', 'Sign with your finger'),
  '{name} is here': $t(K + 'p_here', '{name} is here'), 'For {name}': $t(K + 'p_for', 'For {name}'), 'A LoopVib story by {name}': $t(K + 'p_story', 'A LoopVib story by {name}'), 'A LOOPVIB PICTURE': $t(K + 'p_picture', 'A LOOPVIB PICTURE'), you: $t(K + 'p_you', 'you'),
  Shadows: $t(K + 'p_shadows', 'Shadows'), Middle: $t(K + 'p_middle', 'Middle'), Lights: $t(K + 'p_lights', 'Lights'), Neon: $t(K + 'p_neon', 'Neon'), Lamps: $t(K + 'p_lamps', 'Lamps'), Sky: $t(K + 'p_sky', 'Sky'), Sun: $t(K + 'p_sun', 'Sun'),
  Chrome: $t(K + 'p_chrome', 'Chrome'), Gold: $t(K + 'p_gold', 'Gold'), Silver: $t(K + 'p_silver', 'Silver'), Copper: $t(K + 'p_copper', 'Copper'), Glass: $t(K + 'p_glass', 'Glass'), Marble: $t(K + 'p_marble', 'Marble'), Pearl: $t(K + 'p_pearl', 'Pearl'), 'Night blue': $t(K + 'p_night', 'Night blue'), White: $t(K + 'p_white', 'White'),
  Ice: $t(K + 'p_ice', 'Ice'), Violet: $t(K + 'p_violet', 'Violet'), Mint: $t(K + 'p_mint', 'Mint'), Amber: $t(K + 'p_amber', 'Amber'), Warm: $t(K + 'p_warm', 'Warm'), Rainbow: $t(K + 'p_rainbow', 'Rainbow'), Lake: $t(K + 'p_lake', 'Lake'), Loft: $t(K + 'p_loft', 'Room'), Street: $t(K + 'p_street', 'Street'),
  Solid: $t(K + 'p_solid', 'Solid'), Outline: $t(K + 'p_outline', 'Outline'), Sunset: $t(K + 'p_sunset', 'Sunset'), '2 am rain': $t(K + 'p_rain', 'Night rain'), 'Old wedding': $t(K + 'p_wedding', 'Old wedding'), 'Desert noon': $t(K + 'p_noon', 'Desert noon'), 'Green room': $t(K + 'p_green', 'Green room'),
  Away: $t(K + 'p_away', 'Away'), 'A quiet day': $t(K + 'p_quiet', 'A quiet day'), 'An easy day': $t(K + 'p_easy', 'An easy day'), 'A lively day': $t(K + 'p_lively', 'A lively day'), 'Your loudest day': $t(K + 'p_loud', 'Your loudest day'), '{n} seconds of voice': $t(K + 'p_voice', '{n} seconds of voice'),
  Dawn: $t(K + 'p_dawn', 'Dawn'), City: $t(K + 'p_city', 'City'), Traveller: $t(K + 'p_traveller', 'Traveller'), Date: $t(K + 'p_date', 'Date'), Seat: $t(K + 'p_seat', 'Seat'), 'A keepsake, not a ticket for travel': $t(K + 'p_keepsake', 'A keepsake, not a ticket for travel'), 'Tilt it. Pull the stub down.': $t(K + 'p_tilt', 'Tilt it. Pull the stub down.'), 'Have a good trip': $t(K + 'p_trip', 'Have a good trip'),
  Gather: $t(K + 'p_gather', 'Gather'), 'Roll the paint over your wall': $t(K + 'p_roll', 'Roll the paint over your wall'), 'Deep lagoon': $t(K + 'p_lagoon', 'Deep lagoon'), 'Burnt brick': $t(K + 'p_brick', 'Burnt brick'), 'Mango peel': $t(K + 'p_mango', 'Mango peel'), 'Late violet': $t(K + 'p_late', 'Late violet'), 'Dusty rose': $t(K + 'p_rose', 'Dusty rose'),
  Whip: $t(K + 'p_whip', 'Whip'), Punch: $t(K + 'p_punch', 'Punch'), Burn: $t(K + 'p_burn', 'Burn'), Shatter: $t(K + 'p_shatter', 'Shatter'), Drip: $t(K + 'p_drip', 'Drip'), Liquid: $t(K + 'p_liquid', 'Liquid'), Melt: $t(K + 'p_melt', 'Melt'), ...Object.assign({}, ...more().map(p => p.drawn)),
});
/** The picked photo as text for the page, not larger than it needs. */
async function asText(f: { uri: string; width?: number; height?: number; name?: string }, most = 1600): Promise<string> {
  if (f.name?.startsWith(MINE)) { if (f.uri.startsWith('data:image/png')) return f.uri; if (Platform.OS !== 'web') { const F: any = await import('expo-file-system/legacy'); return `data:image/png;base64,${await F.readAsStringAsync(f.uri, { encoding: 'base64' })}`; } }      // my own avatar keeps its see-through background: the page cuts along it
  const p = await bakeFrag(f.uri, f.width ?? 0, f.height ?? 0, PLAIN, {}, most); if (p.uri.startsWith('data:')) return p.uri;      // bakeFrag has noted what is in it
  const F: any = await import('expo-file-system/legacy'); const b = await F.readAsStringAsync(p.uri, { encoding: 'base64' }); F.deleteAsync(p.uri, { idempotent: true }).catch(() => {}); return madeFrom(`data:image/jpeg;base64,${b}`, p.uri);
}
/** Every picture that the page was given, however deep it lies. */
const inPage = (x: unknown): string[] => (typeof x === 'string' ? (x.startsWith('data:') ? [x] : []) : x && typeof x === 'object' ? Object.values(x).flatMap(inPage) : []);
async function asPlace(data: string, name: string): Promise<string> { if (Platform.OS === 'web') return data; const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}${name}`; await F.writeAsStringAsync(to, data.slice(data.indexOf(',') + 1), { encoding: 'base64' }); return to; }

/** Made around a sound: a button offers it, it starts silent. The value is the switch of the engine itself that must be on, '' = none. */
const SOUNDS: Partial<Record<LiveKey, string>> = { foleyPads: '', scoreScene: '', frontRow: '', lampMood: '', liveDial: '', doorEye: 'kn', ghostRun: '', shadowPose: '', voiceFlyer: '', secretDoor: '', lightHockey: '', towerOfUs: '', laserLine: '', findEachOther: 'snd', fitsRide: 'snd' };
/** real: what an engine shows that is the person's own (LiveReal.tsx). look: it is only looked at, nothing is made of it. */
export type Real = { data: Record<string, unknown>; album?: string[]; look?: boolean };
export function LivePhoto({ engine, navigation, real, at, onAct, bare, wide, sound }: { /** the page may play its own sounds (after a tap); not given = it is silent */ sound?: boolean; /** a touch in the picture that means something: its name and value */ onAct?: (name: string, val: string | number | boolean) => void; /** only the picture, no buttons under it */ bare?: boolean; /** the most it may be wide */ wide?: number; engine: LiveKey; navigation: any; real?: Real; /** where a sound is playing, 0 to 1 */ at?: number | null }) {
  const server = useSession(s => s.apiUrl), me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const sent = useConfig(c => (c.cfg.defaults as any)?.social); const { still, save } = useEngineRun(engine), run = still ? 'still' : save ? 'save' : 'full'; const win = useWindowDimensions();
  const src = pageAddress(server, engine), many = ALBUM[engine], may = MAY_PHOTO.includes(engine), only = may || !!real || WORDS_ONLY.includes(engine), first = (me?.name ?? '').trim().split(/\s+/)[0] ?? '';
  const [v, setV] = useState<Record<string, any>>(() => ({ ...startValues(engine, sent), ...Object.fromEntries((TYPED[engine] ?? []).map(q => [q.c, (q.what === 'star' || q.what === 'name' || q.what === 'medal' ? first : q.what === 'film' ? $t(K + 'my_film', 'My film') : q.what === 'card' ? $t(K + 'my_card', 'My card') : q.what === 'line' ? $t(K + 'a_line', 'Rainy street at night') : q.what === 'first' ? $t(K + 'a_first', 'It began here') : q.what === 'second' ? $t(K + 'a_second', 'All of us') : q.what === 'last' ? $t(K + 'a_last', 'One more time') : q.what === 'title' ? $t(K + 'a_title', 'OUR DAYS') : $t(K + 'hello', 'HELLO')).slice(0, q.n)])) }));
  const [ready, setReady] = useState<{ clips: boolean } | null>(null), [photo, setPhoto] = useState(false), [fix, setFix] = useState<'keep' | 'drop' | null>(null), [busy, setBusy] = useState<'' | 'photo' | 'shot' | 'clip'>(''), [err, setErr] = useState(''), [turn, setTurn] = useState(0);
  const gate = SOUNDS[engine], offer = sound === undefined && gate !== undefined && (gate === '' || v[gate] === true), [loud, setLoud] = useState(false), play = sound ?? (gate === undefined ? undefined : offer && loud);
  useEffect(() => { if (gate === undefined) return; const quiet = () => setLoud(false), left = navigation?.addListener?.('blur', quiet), app = AppState.addEventListener('change', s => { if (s !== 'active') quiet(); }); return () => { left?.(); app.remove(); }; }, [gate, navigation]);   // never heard behind another page
  const web = useRef<any>(null), frame = useRef<any>(null), live = useRef(true), own = useRef<{ data?: Record<string, unknown>; album?: string[] }>(real ? { data: real.data, ...(real.album ? { album: real.album } : {}) } : {}).current, picture = useRef<{ photo?: string; album?: string[]; data?: unknown }>(own), now = useRef(v); now.current = v; const wait = useRef<any>(null);
  const say = useCallback((m: unknown) => { if (Platform.OS === 'web') { try { frame.current?.contentWindow?.postMessage(JSON.stringify(m), new URL(src).origin); } catch { /* not open yet */ } } else web.current?.injectJavaScript(tell(m)); }, [src]);
  const cant = () => $t(K + 'cant', 'This could not be drawn on this phone'); const free = () => { clearTimeout(wait.current); if (live.current) setBusy(''); };
  const begin = (what: 'photo' | 'shot' | 'clip', secs: number) => { setErr(''); setBusy(what); clearTimeout(wait.current); wait.current = setTimeout(() => { if (live.current) { setBusy(''); setErr(cant()); } }, secs * 1000); };
  useEffect(() => { live.current = true; return () => { live.current = false; clearTimeout(wait.current); }; }, []);
  useEffect(() => { if (ready) say({ run }); }, [ready, run, say]);
  useEffect(() => { if (ready && at !== undefined) say({ at }); }, [ready, at, say]);
  useEffect(() => { if (ready && play !== undefined) say({ sound: play }); }, [ready, play, say]);
  const on = useCallback(async (text: unknown) => {
    const m = heard(text); if (!m || !live.current) return;
    if (m.ready) { if (!m.gl) { setErr(cant()); return; } setReady({ clips: !!m.clips }); say({ say: words(), name: first, handle: me?.handle ?? '', o: forPage(engine, now.current), run, ...picture.current }); return; }
    if (m.cut) { setPhoto(true); free(); return; } if (m.act === 'own') { const [c, x] = String(m.val).split(':'); if (ownOf(engine).some(o => o.c === c && o.options?.includes(x!))) setV(o => ({ ...o, [c!]: x })); return; }   /* a choice made inside the picture moves the chip under it */
    if (m.act) { act.current?.(m.act, m.val!); return; }
    if (m.err) { free(); setErr(m.err === 'photo' ? $t(K + 'bad_photo', 'This photo could not be opened. Try another one.') : m.err === 'clip' ? $t(K + 'no_clip', 'This phone could not save a clip. The picture still works.') : cant()); return; }
    try {
      if (m.shot) { const uri = madeFrom(await asPlace(m.shot, `live-${Date.now()}.jpg`), ...inPage(picture.current)); free(); if (live.current) await toCreate(navigation, { uri, w: m.w ?? 1080, h: m.h ?? 1440 }, engine); }
      if (m.clip) { const name = `live-${Date.now()}.mp4`, uri = madeFrom(await asPlace(m.clip, name), ...inPage(picture.current)); free(); if (live.current) navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, name, mime: 'video/mp4', kind: 'video', width: m.w, height: m.h, durationSec: m.sec }] } }, { pop: true }); }
    } catch { free(); if (live.current) setErr(cant()); }
  }, [engine, first, me?.handle, navigation, say, run]);
  useEffect(() => { if (Platform.OS !== 'web') return; const W: any = globalThis; const f = (e: any) => { if (e.source === frame.current?.contentWindow) on(e.data); }; W.addEventListener('message', f); return () => W.removeEventListener('message', f); }, [on]);
  // facts that change while it is open (a vote, a place on the road) reach the page without starting it again
  const facts = JSON.stringify(real?.data ?? null), told = useRef(facts); useEffect(() => { if (!ready || !real || told.current === facts) return; told.current = facts; own.data = real.data; picture.current = { ...picture.current, data: real.data }; say({ data: real.data, keep: 1 }); }, [ready, facts]);
  const act = useRef(onAct); act.current = onAct;
  const put = (c: string, x: any) => { setV(o => ({ ...o, [c]: x })); say({ o: forPage(engine, { [c]: x }) }); };
  const choose = async (from: 'gallery' | 'camera') => { try { const f = await pickMedia(from, 'images'); if (!f || !live.current) return; begin('photo', 25); setFix(null); const photo = await asText(f); picture.current = { ...own, photo }; say({ fix: null, photo }); } catch (e: any) { free(); if (live.current) setErr(e?.message ?? cant()); } };
  const chooseMany = async () => { if (!many) return; try { const f = await pickMany('gallery', { allow: 'images', max: many[1] }); if (!f.length || !live.current) return; if (f.length < many[0]) { setErr($t(K + 'more', 'Choose at least {n} photos').replace('{n}', String(many[0]))); return; }
    begin('photo', 60); const album: string[] = []; for (const x of f) { album.push(await asText(x, 960)); if (!live.current) return; } picture.current = { album }; say({ album }); } catch (e: any) { free(); if (live.current) setErr(e?.message ?? cant()); } };
  const mend = (to: 'keep' | 'drop' | null) => { setFix(to); say({ fix: to }); };
  const say1 = useMemo(words, []); const w = Math.min(win.width - S.lg * 2, win.height * 0.56 * 0.75, wide ?? 520), h = Math.round(w * 4 / 3), can = !!ready && !busy && !fix && (only || photo);
  const View1 = Platform.OS === 'web' ? React.createElement('iframe', { ref: frame, key: turn, src, title: $t(K + 'picture', 'Your picture. Touch and drag it.'), onLoad: () => say({ hello: 1 }), referrerPolicy: 'origin', ...(engine === 'voiceFlyer' ? { allow: 'microphone' } : {}), style: { width: w, height: h, border: 0, borderRadius: 18 } })
    : (() => { const { WebView } = require('react-native-webview'); return <WebView key={turn} ref={web} source={{ uri: src }} originWhitelist={[new URL(server).origin]} onMessage={(e: any) => on(e.nativeEvent.data)} onError={() => setErr($t(K + 'no_net', 'The page did not open. Check your connection.'))} onHttpError={() => setErr($t(K + 'no_net', 'The page did not open. Check your connection.'))}
      onContentProcessDidTerminate={() => { setReady(null); setTurn(n => n + 1); }} onRenderProcessGone={() => { setReady(null); setTurn(n => n + 1); }} incognito domStorageEnabled={false} thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} setSupportMultipleWindows={false}
      geolocationEnabled={false} mixedContentMode="never" mediaCapturePermissionGrantType={engine === 'voiceFlyer' ? 'grantIfSameHostElseDeny' : 'deny'} javaScriptEnabled {...(play === undefined ? {} : { mediaPlaybackRequiresUserAction: false, allowsInlineMediaPlayback: true })} scrollEnabled={false} bounces={false} overScrollMode="never" onShouldStartLoadWithRequest={(r: { url: string }) => r.url === src} style={{ width: w, height: h, backgroundColor: 'transparent' }} />; })();
  const again = () => { setErr(''); setReady(null); setTurn(n => n + 1); };
  const control = (o: Own) => o.t === 'int' ? <SlideBar key={o.c} label={label(o.s)} min={o.min} max={o.max} step={Math.max(1, Math.round((o.max! - o.min!) / 40))} unit="" value={v[o.c]} onChange={x => put(o.c, x)} />
    : o.t === 'bool' ? <ToggleRow key={o.c} label={label(o.s)} value={v[o.c]} onChange={(x: boolean) => put(o.c, x)} />
      : <View key={o.c} style={{ gap: 6 }}><Text style={T.small}>{label(o.s)}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{o.options!.map(x => <Chip key={x} label={say1[x] ?? x} active={v[o.c] === x} onPress={() => put(o.c, x)} />)}</View></View>;
  return <View style={{ gap: S.md }}>
    <View style={{ alignSelf: 'center', width: w, height: h, borderRadius: 18, overflow: 'hidden', backgroundColor: '#07070c' }}>{View1}</View>
    {offer && ready ? <ToggleRow label={$t(K + 'sound', 'Sound')} value={loud} onChange={setLoud} /> : null}
    {!only && !photo ? <Text style={[T.small, { color: C.inkSoft, textAlign: 'center' }]}>{$t(K + 'example', 'This is an example with drawn pictures. Choose your own and it becomes yours.')}</Text> : null}
    {err ? <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{err}</Text>{!ready ? <Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={again} /> : null}</View> : null}
    {busy ? <Text style={T.small} accessibilityLiveRegion="polite">{busy === 'photo' ? $t(K + 'cutting', 'Looking at your photo on this phone…') : busy === 'clip' ? $t(K + 'filming', 'Saving the clip…') : $t(K + 'saving', 'Making your picture…')}</Text> : null}
    {bare ? null : fix ? <View style={{ gap: S.sm }}><Text style={T.small}>{$t(K + 'fix_how', 'Paint over what the cut got wrong.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Chip label={$t(K + 'keep', 'This is me')} active={fix === 'keep'} onPress={() => mend('keep')} /><Chip label={$t(K + 'drop', 'This is not me')} active={fix === 'drop'} onPress={() => mend('drop')} /></View><Btn title={$t(K + 'done', 'Done')} onPress={() => mend(null)} /></View> : <>
      {(TYPED[engine] ?? []).map(q => <Field key={q.c} label={typed(q.what)} value={v[q.c]} maxLength={q.n} onChangeText={(x: string) => put(q.c, x)} />)}
      {ownOf(engine).map(control)}
      {photo && picture.current.photo && !NO_CUT.includes(engine) ? <Btn kind="ghost" title={$t(K + 'fix', 'Fix the cut-out')} disabled={!!busy} onPress={() => mend('drop')} /> : null}
      {only && !may ? null : many ? <Btn kind={photo ? 'ghost' : undefined} icon="image" title={photo ? $t(K + 'other_many', 'Other photos') : $t(K + 'choose_many', 'Choose photos')} disabled={!!busy || !ready} onPress={chooseMany} /> : <View style={{ flexDirection: 'row', gap: S.sm }}><Btn style={{ flex: 1 }} kind={photo ? 'ghost' : undefined} icon="image" title={picture.current.photo ? $t(K + 'other', 'Another photo') : $t(K + 'choose', 'Choose a photo')} disabled={!!busy || !ready} onPress={() => choose('gallery')} />{Platform.OS === 'web' ? null : <Btn style={{ flex: 1 }} kind="ghost" icon="camera" title={$t(K + 'camera', 'Camera')} disabled={!!busy || !ready} onPress={() => choose('camera')} />}</View>}
      {!real?.look && (only || photo) ? <View style={{ flexDirection: 'row', gap: S.sm }}><Btn style={{ flex: 1 }} title={$t(K + 'use', 'Use the picture')} disabled={!can} onPress={() => { begin('shot', 20); say({ shot: 1 }); }} />{ready?.clips ? <Btn style={{ flex: 1 }} kind="ghost" icon="film" title={$t(K + 'clip', 'Use a short clip')} disabled={!can} onPress={() => { const n = clipSecs(sent); begin('clip', engine === 'photoTrailer' ? 60 : n + 25); say({ clip: n }); }} /> : null}</View> : null}
      {real && !may ? null : <Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'private', 'Your photo stays on this phone until you post it.')}</Text>}</>}
  </View>;
}

// The social engines that have a page of their own (owner 26 Dec 2026). One route, one page for each `kind`; without a kind, the list of those that are on.
// Each has its own admin switch (all OFF, backend app/social_engines.py) and is checked here, so an old link never opens one that is off.
import React from 'react';
import { Text } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import type { LiveKey } from '../lib/liveEngines';
import { C, T } from '../theme/tokens';
import { Card, Header, Row, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { EmptyNote } from '../components/ListStates';
import { AutoCollage } from '../components/engines/AutoCollage';
import { DailyMoment } from '../components/engines/DailyMoment';
import { FourSolo } from '../components/engines/FourRow';
import { FriendOrbit } from '../components/engines/FriendOrbit';
import { LoopScan } from '../components/engines/LoopCode';
import { LivePhoto } from '../components/engines/LivePhoto';
import { Me3d } from '../components/engines/Me3d';
import { useMineHidden } from '../lib/mineHide';
import { LivingTicket, WeekAura } from '../components/engines/LiveReal';
import { MirrorLens } from '../components/engines/MirrorLens';
import { PhotoBooth } from '../components/engines/PhotoBooth';
import { VibeDeck } from '../components/engines/VibeDeck';
import { WeekRecap } from '../components/engines/WeekRecap';
import { cityPages } from '../components/engines/live27/city'; import { craftPages } from '../components/engines/live27/craft'; import { crowdPages } from '../components/engines/live27/crowd'; import { festPages } from '../components/engines/live27/fest'; import { homePages } from '../components/engines/live27/home'; import { movePages } from '../components/engines/live27/move'; import { roadPages } from '../components/engines/live27/road'; import { shopPages } from '../components/engines/live27/shop'; import type { EnginePage } from '../components/engines/live27/page';
const K = 'app.screens.Engines.';
export type { EnginePage };
const live = (key: LiveKey, title: string, sub: string, icon: any): EnginePage => ({ key, title, sub, icon, page: LivePhoto });
export const enginePages = (): EnginePage[] => [
  { key: 'photoBooth', title: $t(K + 'booth', 'Photo booth'), sub: $t(K + 'booth_sub', 'A strip of photos with your words on it'), icon: 'camera', page: PhotoBooth },
  { key: 'autoCollage', title: $t(K + 'collage', 'Collage'), sub: $t(K + 'collage_sub', 'Your photos laid out by themselves'), icon: 'layers', page: AutoCollage },
  { key: 'mirrorLens', title: $t(K + 'mirror', 'Mirror lens'), sub: $t(K + 'mirror_sub', 'A photo folded into a turning pattern'), icon: 'image', page: MirrorLens },
  { key: 'fourInRow', title: $t(K + 'four', 'Four in a row'), sub: $t(K + 'four_sub', 'Against the phone, or with a friend in a chat'), icon: 'spark', page: FourSolo },
  { key: 'friendOrbit', title: $t(K + 'orbit', 'Friend orbit'), sub: $t(K + 'orbit_sub', 'Your closest friends circle round you'), icon: 'user', page: FriendOrbit },
  { key: 'dailyMoment', title: $t(K + 'moment', 'Daily moment'), sub: $t(K + 'moment_sub', 'One photo a day, at a surprise minute'), icon: 'camera', page: DailyMoment },
  { key: 'weekRecap', title: $t(K + 'recap', 'Your week'), sub: $t(K + 'recap_sub', 'Four cards about your last seven days'), icon: 'chart', page: WeekRecap },
  { key: 'vibeDeck', title: $t(K + 'deck', 'Vibe deck'), sub: $t(K + 'deck_sub', 'New people who like the same things'), icon: 'spark', page: VibeDeck },
  { key: 'loopCode', title: $t(K + 'code', 'Scan a Loop code'), sub: $t(K + 'code_sub', 'Add a friend with the camera'), icon: 'camera', page: LoopScan },
  // the live engines (backend app/engines27.py): one component draws them all
  live('rackFocus', $t(K + 'live_rackFocus', 'Move the focus'), $t(K + 'live_rackFocus_sub', 'Tap what should be sharp'), 'image'),
  live('stepInside', $t(K + 'live_stepInside', 'Step inside a photo'), $t(K + 'live_stepInside_sub', 'Look around inside one photo'), 'image'),
  live('lightMixer', $t(K + 'live_lightMixer', 'Light mixer'), $t(K + 'live_lightMixer_sub', 'Change the lights after the photo'), 'bulb'),
  live('cinemagraph', $t(K + 'live_cinemagraph', 'One moving part'), $t(K + 'live_cinemagraph_sub', 'Paint what should move'), 'film'),
  live('studioLight', $t(K + 'live_studioLight', 'Studio light'), $t(K + 'live_studioLight_sub', 'A lamp you hold in your hand'), 'bulb'),
  live('hologram', $t(K + 'live_hologram', 'Hologram'), $t(K + 'live_hologram_sub', 'Stand in a beam of light'), 'image'),
  live('portalWindow', $t(K + 'live_portalWindow', 'Window in a photo'), $t(K + 'live_portalWindow_sub', 'Look into another place'), 'image'),
  live('materialMe', $t(K + 'live_materialMe', 'Gold, glass or marble me'), $t(K + 'live_materialMe_sub', 'See yourself in another material'), 'image'),
  live('timeSlice', $t(K + 'live_timeSlice', 'A day in strips'), $t(K + 'live_timeSlice_sub', 'Sunrise to midnight in one photo'), 'image'),
  live('titleBehind', $t(K + 'live_titleBehind', 'Title behind you'), $t(K + 'live_titleBehind_sub', 'A big word behind the person'), 'text'),
  live('multiMe', $t(K + 'live_multiMe', 'Many of me'), $t(K + 'live_multiMe_sub', 'Tap and you are there too'), 'image'),
  live('longExposure', $t(K + 'live_longExposure', 'Draw with light'), $t(K + 'live_longExposure_sub', 'Your finger is the torch'), 'bulb'),
  live('innerWorld', $t(K + 'live_innerWorld', 'A place inside a person'), $t(K + 'live_innerWorld_sub', 'A lake, a street or a room in you'), 'image'),
  live('colourWheels', $t(K + 'live_colourWheels', 'Colour wheels'), $t(K + 'live_colourWheels_sub', 'Shadows, middle and lights'), 'image'),
  live('filmPoster', $t(K + 'live_filmPoster', 'Film poster'), $t(K + 'live_filmPoster_sub', 'Six layouts with your title'), 'film'),
  live('dollyZoom', $t(K + 'live_dollyZoom', 'World rushes in'), $t(K + 'live_dollyZoom_sub', 'You stay, the place moves'), 'film'),
  live('struckMedal', $t(K + 'live_struckMedal', 'Struck medal'), $t(K + 'live_struckMedal_sub', 'A medal with your words'), 'star'),
  live('holoPass', $t(K + 'live_holoPass', 'Shiny card'), $t(K + 'live_holoPass_sub', 'You inside a card that shines'), 'star'),
  live('chromeName', $t(K + 'live_chromeName', 'Name in metal'), $t(K + 'live_chromeName_sub', 'Your name in liquid metal'), 'text'),
  live('signGlass', $t(K + 'live_signGlass', 'Sign the photo'), $t(K + 'live_signGlass_sub', 'Your own hand on your photo'), 'text'),
  live('photoTrailer', $t(K + 'live_photoTrailer', 'Trailer from photos'), $t(K + 'live_photoTrailer_sub', 'Your photos, cut on the beat'), 'film'),
  live('photoTable', $t(K + 'live_photoTable', 'Photos on a table'), $t(K + 'live_photoTable_sub', 'Push them, pile them, pick one up'), 'layers'),
  live('photoCuts', $t(K + 'live_photoCuts', 'Film cuts by hand'), $t(K + 'live_photoCuts_sub', 'Slide from one photo to the next'), 'film'),
  live('wallPaint', $t(K + 'live_wallPaint', 'Try a wall colour'), $t(K + 'live_wallPaint_sub', 'Roll a colour on your own wall'), 'image'),
  live('sceneWords', $t(K + 'live_sceneWords', 'A scene from one line'), $t(K + 'live_sceneWords_sub', 'Write one line and see the place'), 'text'),
  { key: 'weekAura', title: $t(K + 'live_weekAura', 'Your week as a glow'), sub: $t(K + 'live_weekAura_sub', 'Loud days burn, calm days breathe'), icon: 'spark', page: WeekAura },
  { key: 'livingTicket', title: $t(K + 'live_livingTicket', 'Shiny travel keepsake'), sub: $t(K + 'live_livingTicket_sub', 'A ticket you saved, to tilt and tear'), icon: 'bookmark', page: LivingTicket },
  ...crowdPages(), ...shopPages(), ...roadPages(), ...craftPages(), ...festPages(), ...homePages(), ...cityPages(), ...movePages(),
  { key: 'me3d', title: $t(K + 'me3d', 'My 3D person'), sub: $t(K + 'me3d_sub', 'One of our 36 people: a move, a mood, your words, their clothes'), icon: 'user', page: Me3d, own: true, mine: 'me3d' },
];
const useOn = (e: EnginePage) => useConfig(c => [e.key, ...(e.needs ?? [])].every(k => (c.cfg.features as any)?.[k] === true));      // with every switch it stands on, as the server asks
function Page({ e, ...p }: any) { const on = useOn(e); const Body = e.page; return <Screen scroll={!e.own}><Header title={e.title} />{on ? <Body {...p} engine={e.key} /> : <OffNote text={$t(K + 'off', 'It opens here when it is switched on.')} />}</Screen>; }
<<<<<<< HEAD
function Line({ e, navigation }: { e: EnginePage; navigation: any }) { return useOn(e) ? <Row icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.push('Engines', { kind: e.key })} /> : null; }
/** The pages whose every switch is on: the list shows these, and says so plainly when there is none (LV-G15). */
export const openEngines = (all: EnginePage[], f: Record<string, unknown> | undefined) => all.filter(x => [x.key, ...(x.needs ?? [])].every(k => f?.[k] === true));
||||||| 694a3239f
function Line({ e, navigation }: { e: EnginePage; navigation: any }) { return useOn(e) ? <Row icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.push('Engines', { kind: e.key })} /> : null; }
=======
function Line({ e, navigation }: { e: EnginePage; navigation: any }) { const hid = useMineHidden(e.mine); return useOn(e) && !hid ? <Row icon={e.icon} title={e.title} sub={e.sub} onPress={() => navigation.push('Engines', { kind: e.key })} /> : null; }
>>>>>>> refs/keep/vl15-me3d-3
export function Engines({ navigation, route }: any) {
  const all = enginePages(); const e = all.find(x => x.key === route?.params?.kind); const f = useConfig(c => c.cfg.features as any); const none = openEngines(all, f).length === 0; if (e) return <Page key={e.key} e={e} navigation={navigation} route={route} />;
  return <Screen><Header title={$t(K + 'title', 'Fun with photos and friends')} /><Text style={[T.small, { color: C.inkSoft, marginBottom: 8 }]}>{$t(K + 'why', 'Small things to make and play. Nothing is posted until you say so.')}</Text><Card>{none ? <EmptyNote text={$t(K + 'none', 'Nothing here yet. LoopVib turns these on one by one.')} /> : all.map(x => <Line key={x.key} e={x} navigation={navigation} />)}</Card></Screen>;
}

// Live engines: the chat, the trip and the ride (owner 26 Dec 2026, all OFF; backend app/live27/road.py). Their pages; those of the chat open in place (roadChat.tsx).
import React from 'react';
import { t as $t } from '../../../lib/config';
import { LivePhoto } from '../LivePhoto';
import { DreamPlace, GoldenSeat, RouteFilm, TripGlobe } from './roadTrip';
import { BeatRain, BrightWay, FitsRide, RiderHud } from './roadRide';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.road.';
/** Drawn from words or taste alone: nothing about anybody. */
const Toy = ({ engine, navigation }: any) => <LivePhoto engine={engine} navigation={navigation} />;
export const roadPages = (): EnginePage[] => [
  { key: 'typedAlive', title: $t(K + 'alive_title', 'Typed alive'), sub: $t(K + 'alive_sub', 'A line that plays the way you typed it'), icon: 'text', page: Toy },
  { key: 'tripGlobe', title: $t(K + 'globe_title', 'My trips on a globe'), sub: $t(K + 'globe_sub', 'Your trips as lines of light'), icon: 'globe', page: TripGlobe },
  { key: 'routeFilm', title: $t(K + 'rfilm_title', 'Trip as a film'), sub: $t(K + 'rfilm_sub', 'Fly over your plan, day by day'), icon: 'film', page: RouteFilm },
  { key: 'goldenSeat', title: $t(K + 'seat_title', 'The golden window seat'), sub: $t(K + 'seat_sub', 'Left or right: who gets the low sun'), icon: 'bulb', page: GoldenSeat },
  { key: 'dreamPlace', title: $t(K + 'dream_title', 'A place by feeling'), sub: $t(K + 'dream_sub', 'Move four feelings and a land follows'), icon: 'wand', page: DreamPlace },
  { key: 'balconyView', title: $t(K + 'balcony_title', 'A balcony at any hour'), sub: $t(K + 'balcony_sub', 'A drawn room by the sea, hills or city'), icon: 'image', page: Toy },
  { key: 'dronePreview', title: $t(K + 'drone_title', 'Fly over a drawn land'), sub: $t(K + 'drone_sub', 'Two thumbs, one small flight'), icon: 'motion', page: Toy },
  { key: 'riderHud', title: $t(K + 'hud_title', 'Next turn on the road'), sub: $t(K + 'hud_sub', 'Big letters for a phone in a holder'), icon: 'compass', page: RiderHud },
  { key: 'brightWay', title: $t(K + 'bright_title', 'The way with working lights'), sub: $t(K + 'bright_sub', 'Ways and the broken lights reported on them'), icon: 'bulb', page: BrightWay },
  { key: 'beatRain', title: $t(K + 'rain_title', 'Beat the rain'), sub: $t(K + 'rain_sub', 'How much longer it takes, and when to go'), icon: 'clock', page: BeatRain },
  { key: 'fitsRide', title: $t(K + 'fits_title', 'People and bags on a ride'), sub: $t(K + 'fits_sub', 'Bike, auto or car: which one takes it'), icon: 'gift', page: FitsRide },
];

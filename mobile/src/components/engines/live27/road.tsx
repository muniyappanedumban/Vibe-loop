// Live engines: the chat, the trip and the ride (owner 26 Dec 2026, all OFF; backend app/live27/road.py). Their pages; those of the chat open in place (roadChat.tsx).
import React from 'react';
import { t as $t } from '../../../lib/config';
import { LivePhoto } from '../LivePhoto';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.road.';
/** Drawn from words or taste alone: nothing about anybody. */
const Toy = ({ engine, navigation }: any) => <LivePhoto engine={engine} navigation={navigation} />;
export const roadPages = (): EnginePage[] => [
  { key: 'typedAlive', title: $t(K + 'alive_title', 'Typed alive'), sub: $t(K + 'alive_sub', 'A line that plays the way you typed it'), icon: 'text', page: Toy },
];

// Lifts, visits and parcels from inside a chat (chatGo, OFF). lib/chatGo.ts decides what opens with what; the pages themselves ask, show the price and book.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { t as $t, useSwitch } from '../lib/config';
import { goes, liftTo, type Go } from '../lib/chatGo';
import { S, vfs } from '../theme/tokens';
import type { ChatIconName } from './ChatIcon';
import { CChip } from './ui';

const K = 'app.chat.ChatGo.';
const ICON: Record<Go['key'], ChatIconName> = { lift: 'pin', visit: 'clock', food: 'pin', parcel: 'send' };
const WORDS = (k: Go['key']) => (({ lift: $t(K + 'lift', 'Find a lift'), visit: $t(K + 'visit', 'Book a table or visit'), food: $t(K + 'food', 'Find food near by'), parcel: $t(K + 'parcel', 'Send a parcel') }) as const)[k];

/** Chips of the "+" of a chat. */
export function GoChips({ people, one, close }: { people: number; one: string | null; close: () => void }) {
  const on = useSwitch('chatGo'), lift = useSwitch('lift'), shop = useSwitch('shop'), visit = useSwitch('shopBookings'), food = useSwitch('shopFoodFind'), parcel = useSwitch('shopParcels'), nav = useNavigation<any>(); if (!on) return null;
  return <>{goes({ lift, shop, visit, food, parcel }, people, one).map(g => <CChip key={g.key} icon={ICON[g.key]} label={WORDS(g.key)} onPress={() => { close(); nav.navigate(g.to, g.params); }} />)}</>;
}

/** Under a place or a way somebody sent: a lift there. */
export function LiftThere({ to, from, color }: { to: { lat: number; lng: number; name?: string }; from?: { lat: number; lng: number; name?: string }; color: string }) {
  const on = useSwitch('chatGo'), lift = useSwitch('lift'), nav = useNavigation<any>(), p = on && lift ? liftTo(to, from) : null; if (!p) return null;
  return <View style={{ alignItems: 'flex-start', marginTop: S.xs }}><Pressable accessibilityRole="button" onPress={() => nav.navigate('LiftFind', p)} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color, fontWeight: '700', fontSize: vfs(13) }}>{from ? $t(K + 'this_way', 'Find a lift for this way') : $t(K + 'there', 'Find a lift there')}</Text></Pressable></View>;
}

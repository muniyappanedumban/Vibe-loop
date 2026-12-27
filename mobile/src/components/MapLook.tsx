// The map in the LoopVib look (features.loopLook; owner's newest pattern, 27 Dec, step 74): round buttons on the map, the VibeMap mark, round pins. Switch off: the pages draw what they always drew.
import React from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useSwitch } from '../lib/config';
import { C, S, T, vfs } from '../theme/tokens';
import { Icon, type IconName } from './Icon';

const DEEP = '#143A9E', MAIN = '#2A66FA', PAPER = 'rgba(255,255,255,0.94)';
export const MAP_CORNER = 32;
export const useMapLook = () => useSwitch('loopLook');

export function MapRound({ icon, words, label, onPress, active, disabled }: { icon?: IconName; words?: string; label: string; onPress: () => void; active?: boolean; disabled?: boolean }) {
  return <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!disabled, ...(active == null ? {} : { selected: active }) }}
    style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', opacity: disabled ? 0.6 : 1, backgroundColor: active ? MAIN : PAPER }}>
    {icon ? <Icon name={icon} size={21} color={active ? '#FFFFFF' : DEEP} /> : <Text maxFontSizeMultiplier={1.3} style={{ fontWeight: '800', fontSize: vfs(13), color: active ? '#FFFFFF' : DEEP }}>{words}</Text>}</Pressable>;
}

export const MapMark = ({ name }: { name: string }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5, minHeight: 27, borderRadius: 30, paddingLeft: 5, paddingRight: 11, backgroundColor: 'rgba(8,14,40,0.78)' }}>
  <Image source={require('../../assets/icon.png')} accessible={false} style={{ width: 19, height: 19, borderRadius: 6 }} /><Text maxFontSizeMultiplier={1.3} style={{ color: '#FFFFFF', fontSize: vfs(13), fontWeight: '700', flexShrink: 1 }}>{name}</Text></View>;

const SIGNS: [string, string][] = [['restaurant cafe fast_food tea_stall', 'gift'], ['supermarket convenience shop mall marketplace', 'shop'], ['hotel guest_house hostel', 'building'], ['atm bank', 'cash'],
  ['hospital clinic pharmacy doctors', 'plus'], ['museum gallery attraction', 'image'], ['viewpoint peak', 'eye'], ['fuel', 'bolt'], ['charging_station', 'plug']];
/** The sign on a pin, by the kind of the place; not known = a plain pin. */
export const signOf = (kind: string): IconName => (SIGNS.find(([k]) => k.split(' ').includes(kind))?.[1] ?? 'pin') as IconName;

/** One round pin. Many of them in view: smaller, so they do not hide each other. */
export const pinSize = (many: number) => (many > 14 ? 34 : 50);
export const MapPin = ({ icon, size, chosen }: { icon: IconName; size: number; chosen: boolean }) => <View style={{ width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: '#FFFFFF', borderWidth: chosen ? 5 : 1, borderColor: chosen ? MAIN : 'rgba(20,58,158,0.25)' }}>
  <Icon name={icon} size={size > 40 ? 24 : 17} color={DEEP} /></View>;

/** Three facts of a way, large. */
export const WayFacts = ({ facts }: { facts: [string, string][] }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 18, marginTop: S.sm }}>{facts.map(([a, b]) => <View key={b} accessible accessibilityLabel={`${a}, ${b}`}>
  <Text style={{ fontSize: vfs(24), fontWeight: '700', color: C.ink }}>{a}</Text><Text style={T.small}>{b}</Text></View>)}</View>;

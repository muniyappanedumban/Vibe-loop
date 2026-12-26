// The languages as tiles with the first letter of each (features.loopLook, OFF; owner 26 Dec, package step 69). Switch OFF: the chips the page always drew (children).
import React from 'react';
import { PixelRatio, Pressable, Text, View } from 'react-native';
import { useSwitch } from '../lib/config';
import { tileOf } from '../theme/loopRules';
import { C, S, vfs, vsp } from '../theme/tokens';
import { Icon } from './Icon';

const LETTER: Record<string, string> = { ta: 'அ', hi: 'अ', mr: 'अ', ne: 'अ', sa: 'अ', kok: 'अ', mai: 'अ', doi: 'अ', brx: 'अ', te: 'అ', kn: 'ಅ', ml: 'അ', bn: 'অ', as: 'অ', gu: 'અ', pa: 'ੳ', or: 'ଅ', ur: 'ا', ks: 'ا', sd: 'ا', sat: 'ᱚ', mni: 'ꯀ' };
export type LangTile = { key: string; label: string; active: boolean; pick: () => void };
export function LangTiles({ items, children }: { items: LangTile[]; children: React.ReactElement }) {
  const on = useSwitch('loopLook'); if (!on) return children;
  const wide = PixelRatio.getFontScale() > 1.3;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: 10 }}>{items.map(l => <Pressable key={l.key} onPress={l.pick} accessibilityRole="button" accessibilityLabel={l.label} accessibilityState={{ selected: l.active }}
    style={{ flexGrow: 1, flexBasis: wide ? '100%' : '46%', minHeight: vsp(116), borderRadius: 26, overflow: 'hidden', backgroundColor: tileOf(l.key), justifyContent: 'flex-end', padding: 10, borderWidth: 5, borderColor: l.active ? C.violet : 'transparent' }}>
    <Text accessibilityElementsHidden importantForAccessibility="no" allowFontScaling={false} style={{ position: 'absolute', right: 10, top: 0, fontSize: 64, lineHeight: 84, fontWeight: '800', color: '#0A0F1E' }}>{LETTER[l.key.split('-')[0]!] ?? 'A'}</Text>
    <View style={{ alignSelf: 'flex-start', maxWidth: '100%', backgroundColor: '#0A0F1E', borderRadius: 16, paddingHorizontal: 13, paddingVertical: 3, flexDirection: 'row', alignItems: 'center', gap: 6 }}><Text style={{ color: '#FFFFFF', fontWeight: '700', fontSize: vfs(14), flexShrink: 1 }}>{l.label}</Text>{l.active ? <Icon name="check" size={16} color="#FFFFFF" /> : null}</View></Pressable>)}</View>;
}

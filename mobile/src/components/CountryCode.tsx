// The country code in front of a mobile number: a small Indian flag and +91 (owner, 27 Dec: "default country code 91 with India flag").
// India only, because the server sends codes to Indian mobile numbers and refuses all others (auth_otp.normalize_phone): no list of countries that could not work.
import React from 'react';
import { StyleProp, Text, View, ViewStyle } from 'react-native';
import Svg, { Circle, G, Line, Rect } from 'react-native-svg';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { Ev } from '../lib/motionEvent';

export function IndiaFlag({ width = 24 }: { width?: number }) {
  return <Svg width={width} height={width * 2 / 3} viewBox="0 0 36 24" accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
    <Rect width={36} height={24} rx={3} fill="#fff" /><Rect width={36} height={8} fill="#FF9933" /><Rect y={16} width={36} height={8} fill="#138808" />
    <G stroke="#000080" strokeWidth={0.6}>{[0, 30, 60, 90, 120, 150].map(d => <Line key={d} x1={18} y1={8.8} x2={18} y2={15.2} transform={`rotate(${d} 18 12)`} />)}</G>
    <Circle cx={18} cy={12} r={3.3} fill="none" stroke="#000080" strokeWidth={0.8} /><Rect x={0.25} y={0.25} width={35.5} height={23.5} rx={2.8} fill="none" stroke="rgba(0,0,0,0.18)" strokeWidth={0.5} />
  </Svg>;
}
export function CountryCode({ color, style }: { color: string; style?: StyleProp<ViewStyle> }) {
  return <View accessible accessibilityLabel={$t('app.components.PhoneField.country_code_plus_91_india', 'Country code plus 91, India')} style={[{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, minHeight: 50, paddingHorizontal: vsp(10) }, style]}>
    <Ev motionKey="both.signin_flag_wave" kind="wobble"><IndiaFlag /></Ev><Text style={{ fontWeight: '700', fontSize: vfs(16), color }}>+91</Text></View>;
}

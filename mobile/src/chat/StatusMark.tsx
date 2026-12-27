/** Owner 15 Dec: the round message-status marks (lib/statusMarks). 'ticks' draws the classic ✓ / ✓✓ exactly as before. */
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { t as $t } from '../lib/config';
import type { MarkStyle } from '../lib/statusMarks';
import { loopWorn } from '../theme/skyline';

const READ = '#5CE1E6', SUN = '#FFB21E', LOOP = 2 * Math.PI * 5.4;
export function StatusMark({ status, style, onBubble, dim, read, face }: { status: string; style: MarkStyle; onBubble: boolean; dim: string; read: string; face?: string }) {
  const label = status === 'read' ? $t('app.chat.StatusMark.seen', 'Seen') : status === 'delivered' ? $t('app.chat.StatusMark.delivered', 'Delivered') : $t('app.chat.StatusMark.sent', 'Sent');
  if (style === 'ticks') return <Text accessibilityLabel={`Message ${status}`} style={{ fontSize: vfs(12), fontWeight: '800', color: status === 'read' ? read : dim }}>{status === 'sent' ? '✓' : '✓✓'}</Text>;
  if (style === 'words') return (
    <View accessibilityLabel={label} style={{ borderRadius: 9, paddingHorizontal: vsp(7), paddingVertical: vsp(1), backgroundColor: status === 'read' ? READ : onBubble ? 'rgba(255,255,255,.22)' : 'rgba(120,130,160,.18)' }}>
      <Text style={{ fontSize: vfs(10), fontWeight: '800', color: status === 'read' ? '#0B1F3A' : onBubble ? '#FFFFFF' : dim }}>{label}</Text>
    </View>);
  if (style === 'face' && status === 'read') return (
    <View accessibilityLabel={label} style={{ width: 15, height: 15, borderRadius: 8, backgroundColor: '#F4B183', alignItems: 'center', justifyContent: 'center' }}>
      <Text style={{ fontSize: vfs(9), fontWeight: '800', color: '#3A1D00' }}>{(face || '•').trim().charAt(0).toUpperCase()}</Text>
    </View>);
  // loop: our own ring. Sent = half of it, delivered = the open ring of the logo, seen = it closes round the sun
  if (style === 'loop') return <View accessibilityLabel={label}><Svg width={14} height={14} viewBox="0 0 14 14">
    <Circle cx={7} cy={7} r={5.4} fill="none" stroke={status === 'read' ? (loopWorn() && onBubble ? '#FFFFFF' : READ) : dim} strokeWidth={status === 'read' ? 2 : 1.7} strokeLinecap="round" strokeDasharray={status === 'read' ? undefined : `${LOOP * (status === 'delivered' ? 0.76 : 0.45)} ${LOOP}`} transform="rotate(-20 7 7)" />
    {status === 'read' ? <Circle cx={7} cy={7} r={2.3} fill={SUN} /> : status === 'delivered' ? <Circle cx={7} cy={7} r={1.7} fill={dim} /> : null}</Svg></View>;
  // rings, and face before it is read: ring = sent; ring with a dot (rings) or a filled ring (face) = delivered; filled circle with a check = read
  return (
    <View accessibilityLabel={label}><Svg width={13} height={13} viewBox="0 0 14 14">
      {status === 'read' ? <><Circle cx={7} cy={7} r={6.2} fill={READ} /><Path d="M4.2 7.2l1.9 1.9 3.7-3.9" stroke="#0B1F3A" strokeWidth={1.6} fill="none" strokeLinecap="round" strokeLinejoin="round" /></>
        : <><Circle cx={7} cy={7} r={5.5} fill={status === 'delivered' && style === 'face' ? dim : 'none'} stroke={dim} strokeWidth={1.6} />{status === 'delivered' && style === 'rings' ? <Circle cx={7} cy={7} r={2.4} fill={dim} /> : null}</>}
    </Svg></View>);
}

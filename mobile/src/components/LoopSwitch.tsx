// The switch of the LoopVib look (owner's package): 54 by 32, blue when on, a clear grey edge colour when off, a tick on the white knob, so on and off differ by more than colour.
// Toggle (Glow) and CToggle (Hush) draw it while features.loopLook is on.
import React from 'react';
import { Pressable, View } from 'react-native';
import { isRtl } from '../lib/rtl';
import type { SkyColors } from '../theme/skyline';
import { Icon } from './Icon';
export function LoopSwitch({ c, value, label, onPress }: { c: SkyColors; value: boolean; label: string; onPress: () => void }) {
  return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={onPress} hitSlop={8} style={{ width: 54, height: 32, borderRadius: 32, padding: 3, backgroundColor: value ? c.main : c.edge }}>
      <View style={{ width: 26, height: 26, borderRadius: 26, backgroundColor: '#FFFFFF', alignItems: 'center', justifyContent: 'center', transform: [{ translateX: value ? (isRtl() ? -22 : 22) : 0 }] }}>{value ? <Icon name="check" size={16} color="#2A66FA" /> : null}</View>
    </Pressable>
  );
}

// The way in, in the LoopVib look (features.loopLook, OFF; owner 26 Dec, package step 69): the loop print, and our ring that closes with every finished step. Only at the last step is it closed.
// Switch OFF: the page draws what it always drew (children). Nothing here can be pressed, and the page itself says the step in words.
import { t as $t } from '../lib/config';
import React from 'react';
import { View } from 'react-native';
import { useSwitch } from '../lib/config';
import { vsp } from '../theme/tokens';
import { LoopPrint } from '../engines/LoopPrint';
import { BrandMark } from './BrandMark';
import { StateRing } from './MoneyTop';

export function DoorTop({ at, who = 'LoopVib', style, children = null }: { at: number; who?: string; style?: object; children?: React.ReactElement | null }) {
  const on = useSwitch('loopLook'); if (!on) return children;
  return <View accessible accessibilityLabel={$t("app.components.DoorTop.loopvib", "LoopVib")} style={[{ height: vsp(156), borderRadius: 34, overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }, style]}><LoopPrint who={who} set="loopvib" cols={11} rows={5} />
    <View style={{ width: 124, height: 124, borderRadius: 62, backgroundColor: '#0A0F1E', alignItems: 'center', justifyContent: 'center' }}><StateRing full={at} tone={at >= 1 ? 'good' : 'wait'} size={116} /><View style={{ position: 'absolute' }}><BrandMark size={46} /></View></View></View>;
}

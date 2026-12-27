// The top of a chat page in the LoopVib look (features.loopLook): the words stand on the page itself, no coloured band behind them (the owner's newest pattern).
// `face` makes it the top of one chat: a floating pill with the face, the name and the round buttons.
import { useBarRoom } from '../../lib/barRoom';
import React from 'react';
import { Pressable, Text, View, useWindowDimensions } from 'react-native';
import { t as $t } from '../../lib/config';
import { vfs, vsp } from '../../theme/tokens';
import { useSkyline } from '../../theme/skylineHooks';
import { ChatIcon } from '../ChatIcon';
import { CC } from '../theme';

/** The round buttons in the pill of a chat have no ground of their own. */
export const InPill = React.createContext(false);
export type HeadProps = { title: string; sub?: string; mark?: React.ReactNode; right?: React.ReactNode; onBack?: () => void; logo?: boolean; onLongPress?: () => void; face?: React.ReactNode };
export function LoopHead({ title, sub, mark, right, onBack, logo, onLongPress, face }: HeadProps) {
  const room = useBarRoom(s => s.h), gap = room ? <View style={{ height: room }} /> : null;      // the live-location bar lies under the first row: the title and the page begin below it
  const sky = useSkyline('hush'), narrow = useWindowDimensions().width < 372; const ink = sky?.c.ink ?? CC.ink, soft = sky?.c.inkSoft ?? CC.inkSoft;
  const back = onBack ? <Pressable onPress={onBack} accessibilityRole="button" accessibilityLabel={$t('app.chat.night.NightKit.back', 'Back')} hitSlop={2}
    style={({ pressed }) => ({ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: face ? 'transparent' : sky?.c.surface2 ?? CC.surface, opacity: pressed ? 0.7 : 1 })}><ChatIcon name="back" size={18} color={ink} /></Pressable> : null;
  const words = (size: number) => <Pressable accessibilityRole={onLongPress ? 'button' : undefined} disabled={!onLongPress} onLongPress={onLongPress} style={{ flex: 1, minWidth: 0, minHeight: 44, justifyContent: 'center' }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(5) }}><Text accessibilityRole="header" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={{ color: ink, fontSize: vfs(size), fontWeight: face ? '600' : '700', letterSpacing: face ? 0 : -0.3, flexShrink: 1, fontFamily: face ? sky?.font.body : sky?.font.heading, textAlign: 'left' }}>{title}</Text>{mark}</View>
    {sub ? <Text numberOfLines={face ? 1 : 2} style={{ color: soft, fontSize: vfs(13), textAlign: 'left' }}>{sub}</Text> : null}</Pressable>;
  if (face) return <><View style={{ flexDirection: 'row', alignItems: 'center', gap: 4, minHeight: 56, marginHorizontal: -vsp(8), marginTop: 8, marginBottom: 8, padding: 5, borderRadius: 40, borderWidth: 1, backgroundColor: sky?.c.surface ?? CC.surface, borderColor: sky?.c.line ?? CC.line }}>
    {back}{narrow ? null : face}<View style={{ flex: 1, minWidth: 0, marginLeft: 6, flexDirection: 'row' }}>{words(16.5)}</View><InPill.Provider value>{right}</InPill.Provider></View>{gap}</>;
  return <View style={{ marginBottom: vsp(14), gap: right ? vsp(6) : 0 }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(12), minHeight: 48 }}>{back}{right ? <View style={{ flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'flex-end', gap: vsp(8) }}>{right}</View> : words(logo ? 32 : 26)}</View>{gap}
    {right ? <View style={{ flexDirection: 'row' }}>{words(logo ? 32 : 26)}</View> : null}
  </View>;
}

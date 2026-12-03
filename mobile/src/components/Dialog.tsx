// Shows lib/dialog's question in the colours of the section one is in (Glow or Hush, light or dark). Back or a tap outside = cancel.
import React from 'react';
import { View, Text, Pressable, ScrollView } from 'react-native';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { Fx, MoModal, useMotion } from '../lib/motion';
import { HOLDS } from '../lib/holds';
import { inkOn } from '../lib/contrast';
import { answer, useDialog } from '../lib/dialog';
import { Lx } from '../lib/lexicon';

export function DialogHost({ hush }: { hush: boolean }) {
  const top = useDialog(s => s.queue[0]); const mo = useMotion('both.toasts');
  if (!top) return null;
  const P = hush ? { bg: CC.surface, ink: CC.ink, soft: CC.inkSoft, primary: CC.teal, line: CC.line } : { bg: C.surface, ink: C.ink, soft: C.inkSoft, primary: C.violet, line: C.line };
  const no = () => answer(top.cancelValue);
  return (
    <MoModal transparent visible animationType="fade" onRequestClose={no} statusBarTranslucent>
      <Pressable {...HOLDS} accessibilityLabel="Cancel" onPress={no} style={{ flex: 1, backgroundColor: 'rgba(8,10,24,0.55)', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
        <Fx on={mo} kind="pop" trigger={top} style={{ width: 360, maxWidth: '100%' }}>
          <Pressable {...HOLDS} onPress={() => {}} style={{ backgroundColor: P.bg, borderRadius: 24, padding: 22, borderWidth: 1, borderColor: P.line }}>
            <Text accessibilityRole="header" accessibilityLiveRegion="assertive" style={{ fontSize: 19, fontWeight: '800', color: P.ink }}><Lx s={top.title} /></Text>
            {top.message ? <ScrollView style={{ maxHeight: 300, marginTop: 8 }}><Text style={{ fontSize: 15, lineHeight: 21, color: P.soft }}><Lx s={top.message} /></Text></ScrollView> : null}
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 20 }}>
              {top.buttons.map(b => {
                const bg = b.kind === 'secondary' ? P.bg : b.kind === 'destructive' ? C.danger : P.primary;
                return <Pressable key={b.text} onPress={() => answer(b.value)} accessibilityRole="button" accessibilityLabel={b.text}
                  style={({ pressed }) => ({ flexGrow: 1, flexBasis: 120, minHeight: 48, paddingHorizontal: 16, paddingVertical: 10, borderRadius: 16, alignItems: 'center', justifyContent: 'center', backgroundColor: bg, borderWidth: 1, borderColor: b.kind === 'secondary' ? P.line : bg, opacity: pressed ? 0.8 : 1 })}>
                  <Text maxFontSizeMultiplier={1.4} style={{ fontWeight: '700', fontSize: 15, textAlign: 'center', color: b.kind === 'secondary' ? P.ink : inkOn(bg) }}><Lx s={b.text} /></Text></Pressable>;
              })}
            </View>
          </Pressable>
        </Fx>
      </Pressable>
    </MoModal>
  );
}

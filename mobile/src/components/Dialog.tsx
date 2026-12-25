// iPhone: a second Modal can't open over an open one, so the question lies over the whole window there.
// Shows lib/dialog's question in the colours of the section one is in (Glow or Hush, light or dark). Back or a tap outside = cancel.
import { t as $t } from '../lib/config';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo } from 'react';
import { Keyboard, Platform, View, Text, Pressable, ScrollView } from 'react-native';
import { FullWindowOverlay } from 'react-native-screens';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { Fx, MoModal, useMotion } from '../lib/motion';
import { HOLDS } from '../lib/holds';
import { inkOn } from '../lib/contrast';
import { answer, useDialog } from '../lib/dialog';
import { Lx } from '../lib/lexicon';

export function DialogHost({ hush }: { hush: boolean }) {
  const top = useDialog(s => s.queue[0]); const mo = useMotion('both.toasts');
  const since = useMemo(() => Date.now(), [top]);
  useEffect(() => { if (top) Keyboard.dismiss(); }, [top]);      // the keyboard would cover it on an iPhone
  if (!top) return null;
  const P = hush ? { bg: CC.surface, ink: CC.ink, soft: CC.inkSoft, primary: CC.teal, line: CC.line } : { bg: C.surface, ink: C.ink, soft: C.inkSoft, primary: C.violet, line: C.line };
  const reply = (v: unknown) => { if (Date.now() - since > 400) answer(top, v); };      // a double tap on the last question doesn't answer this one unread
  const no = () => reply(top.cancelValue);
  const card = (
      <Pressable key={top.id} {...HOLDS} onAccessibilityEscape={no} accessibilityLabel={$t("app.components.Dialog.close", "Close")} onPress={no} style={{ flex: 1, backgroundColor: 'rgba(8,10,24,0.55)', alignItems: 'center', justifyContent: 'center', padding: vsp(24) }}>
        <Fx on={mo} kind="pop" trigger={top} style={{ width: 360, maxWidth: '100%' }}>
          <Pressable {...HOLDS} onPress={() => {}} style={{ backgroundColor: P.bg, borderRadius: 24, padding: vsp(22), borderWidth: 1, borderColor: P.line }}>
            <Text accessibilityRole="header" accessibilityLiveRegion="assertive" style={{ fontSize: vfs(19), fontWeight: '800', color: P.ink }}><Lx s={top.title} /></Text>
            {top.message ? <ScrollView style={{ maxHeight: 300, marginTop: 8 }}><Text style={{ fontSize: vfs(15), lineHeight: 22, color: P.soft }}><Lx s={top.message} /></Text></ScrollView> : null}
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: 20 }}>
              {top.buttons.map(b => {
                const bg = b.kind === 'secondary' ? P.bg : b.kind === 'destructive' ? C.danger : P.primary;
                return <Pressable key={b.text} onPress={() => reply(b.value)} accessibilityRole="button" accessibilityLabel={b.text}
                  style={({ pressed }) => ({ flexGrow: 1, flexBasis: 120, minHeight: 48, paddingHorizontal: vsp(16), paddingVertical: vsp(10), borderRadius: 16, alignItems: 'center', justifyContent: 'center', backgroundColor: bg, borderWidth: 1, borderColor: b.kind === 'secondary' ? P.line : bg, opacity: pressed ? 0.8 : 1 })}>
                  <Text maxFontSizeMultiplier={1.4} style={{ fontWeight: '700', fontSize: vfs(15), textAlign: 'center', color: b.kind === 'secondary' ? P.ink : inkOn(bg) }}><Lx s={b.text} /></Text></Pressable>;
              })}
            </View>
          </Pressable>
        </Fx>
      </Pressable>
  );
  return Platform.OS === 'ios' ? <FullWindowOverlay unstable_accessibilityContainerViewIsModal>{card}</FullWindowOverlay>
    : <MoModal transparent visible animationType="fade" onRequestClose={no} statusBarTranslucent>{card}</MoModal>;
}

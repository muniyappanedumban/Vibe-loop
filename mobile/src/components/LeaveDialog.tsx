// R90: the "Leave VibeLoop?" question as our own bottom sheet (not the stock alert): clear title, what happens, Stay as the main button.
// Opened by lib/backNav when Android back is pressed on a module's home (admin: menus.back.home = confirm).
import { t as $t } from '../lib/config';
import React from 'react';
import { HOLDS } from '../lib/holds';
import { View, Text, Pressable, BackHandler } from 'react-native';
import { create } from 'zustand';
import { MoModal } from '../lib/motion';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
export const useLeave = create<{ open: boolean }>(() => ({ open: false }));
export const askLeave = () => useLeave.setState({ open: true });
export function LeaveDialog() {
  const open = useLeave(s => s.open); const close = () => useLeave.setState({ open: false });
  return <MoModal visible={open} transparent animationType="slide" onRequestClose={close}>
    <Pressable {...HOLDS} accessibilityLabel={$t("app.components.LeaveDialog.stay_in_vibeloop", "Stay in VibeLoop")} style={{ flex: 1, backgroundColor: '#0006', justifyContent: 'flex-end' }} onPress={close}>
      <Pressable {...HOLDS} onPress={() => {}} style={{ backgroundColor: C.bg, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg, paddingBottom: S.xl }}>
        <View style={{ alignSelf: 'center', width: 40, height: 5, borderRadius: 3, backgroundColor: C.line, marginBottom: S.md }} />
        <Text style={[T.h2, { textAlign: 'center' }]}>{$t("app.components.LeaveDialog.leave_vibeloop", "Leave VibeLoop?")}</Text>
        <Text style={[T.small, { textAlign: 'center', marginTop: S.xs, marginBottom: S.md }]}>{$t("app.components.LeaveDialog.your_chats_and_drafts_stay_as_they_are_y", "Your chats and drafts stay as they are. You'll still get notifications you turned on.")}</Text>
        <Btn title={$t("app.components.LeaveDialog.stay", "Stay")} onPress={close} />
        <Btn kind="ghost" title={$t("app.components.LeaveDialog.leave", "Leave")} onPress={() => { close(); BackHandler.exitApp(); }} style={{ marginTop: S.sm }} />
      </Pressable>
    </Pressable>
  </MoModal>;
}

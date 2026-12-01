// R90: the "Leave VibeLoop?" question as our own bottom sheet (not the stock alert): clear title, what happens, Stay as the main button.
// Opened by lib/backNav when Android back is pressed on a module's home (admin: menus.back.home = confirm).
import React from 'react';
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
    <Pressable accessibilityLabel="Stay in VibeLoop" style={{ flex: 1, backgroundColor: '#0006', justifyContent: 'flex-end' }} onPress={close}>
      <Pressable onPress={() => {}} style={{ backgroundColor: C.bg, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg, paddingBottom: S.xl }}>
        <View style={{ alignSelf: 'center', width: 40, height: 5, borderRadius: 3, backgroundColor: C.line, marginBottom: S.md }} />
        <Text style={[T.h2, { textAlign: 'center' }]}>Leave VibeLoop?</Text>
        <Text style={[T.small, { textAlign: 'center', marginTop: S.xs, marginBottom: S.md }]}>Your chats and drafts stay as they are. You'll still get notifications you turned on.</Text>
        <Btn title="Stay" onPress={close} />
        <Btn kind="ghost" title="Leave" onPress={() => { close(); BackHandler.exitApp(); }} style={{ marginTop: S.sm }} />
      </Pressable>
    </Pressable>
  </MoModal>;
}

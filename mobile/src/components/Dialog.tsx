// One themed in-app dialog for the whole app (owner, 29 Nov): replaces native Alert.alert / window.confirm.
// Rounded card, title + optional message, primary / secondary / destructive buttons, Glow or Hush palette, Dark-aware
// (reads C/CC at render), motion behind useMotion (reduce-motion aware), accessible: alert role, focus on open,
// Android back = cancel. Use `confirm({...})` (Promise<boolean>), `notify(title, message?)`, or `showDialog({...})`.
import React, { useEffect } from 'react';
import { View, Text, Pressable, Modal, BackHandler, AccessibilityInfo } from 'react-native';
import { create } from 'zustand';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { Fx, useMotion } from '../lib/motion';
import { useSession } from '../lib/api';

export type DialogButton = { text: string; kind?: 'primary' | 'secondary' | 'destructive'; value?: any };
export type DialogSpec = { title: string; message?: string; buttons?: DialogButton[]; module?: 'social' | 'chat'; cancelValue?: any };
type Open = DialogSpec & { resolve: (v: any) => void };
const useDialog = create<{ queue: Open[] }>(() => ({ queue: [] }));

export function showDialog<T = any>(spec: DialogSpec): Promise<T> {
  return new Promise(resolve => useDialog.setState(s => ({ queue: [...s.queue, { ...spec, resolve }] })));
}
export function confirm(o: { title: string; message?: string; ok?: string; cancel?: string; destructive?: boolean; module?: 'social' | 'chat' }): Promise<boolean> {
  return showDialog<boolean>({ title: o.title, message: o.message, module: o.module, cancelValue: false,
    buttons: [{ text: o.cancel ?? 'Cancel', kind: 'secondary', value: false }, { text: o.ok ?? 'OK', kind: o.destructive ? 'destructive' : 'primary', value: true }] });
}
export function notify(title: string, message?: string, module?: 'social' | 'chat'): Promise<void> {
  return showDialog({ title, message, module, buttons: [{ text: 'OK', kind: 'primary' }] });
}
export const useConfirm = () => confirm;

function close(v: any) {
  const top = useDialog.getState().queue[0]; if (!top) return;
  useDialog.setState(s => ({ queue: s.queue.slice(1) })); top.resolve(v);
}

/** Mount once at the app root. */
export function DialogHost() {
  const top = useDialog(s => s.queue[0]); const mo = useMotion('both.toasts');   // same family as toasts: rise/pop in, off with Reduce Motion
  const stored = useSession(s => s.module);
  useEffect(() => {
    if (!top) return;
    AccessibilityInfo.announceForAccessibility?.(top.title + (top.message ? '. ' + top.message : ''));
    const sub = BackHandler.addEventListener('hardwareBackPress', () => { close(top.cancelValue); return true; });
    return () => sub.remove();
  }, [top]);
  if (!top) return null;
  const hush = (top.module ?? stored) === 'chat';
  const P = hush ? { bg: CC.surface, ink: CC.ink, soft: CC.inkSoft, primary: CC.teal, line: CC.line } : { bg: C.surface, ink: C.ink, soft: C.inkSoft, primary: C.violet, line: C.line };
  const buttons = top.buttons?.length ? top.buttons : [{ text: 'OK', kind: 'primary' as const }];
  return (
    <Modal transparent visible animationType="fade" onRequestClose={() => close(top.cancelValue)} statusBarTranslucent>
      <Pressable accessibilityLabel="Close dialog" onPress={() => close(top.cancelValue)} style={{ flex: 1, backgroundColor: 'rgba(8,10,24,0.55)', alignItems: 'center', justifyContent: 'center', padding: 28 }}>
        <Fx on={mo} kind="pop" trigger={top}>
          <Pressable onPress={() => {}} accessible accessibilityRole="alert" accessibilityViewIsModal
            style={{ width: 320, maxWidth: '100%', backgroundColor: P.bg, borderRadius: 24, padding: 22, borderWidth: 1, borderColor: P.line, shadowColor: '#000', shadowOpacity: 0.25, shadowRadius: 24, elevation: 12 }}>
            <Text style={{ fontSize: 19, fontWeight: '800', color: P.ink }}>{top.title}</Text>
            {top.message ? <Text style={{ fontSize: 15, lineHeight: 21, color: P.soft, marginTop: 8 }}>{top.message}</Text> : null}
            <View style={{ flexDirection: 'row', justifyContent: 'flex-end', gap: 10, marginTop: 20, flexWrap: 'wrap' }}>
              {buttons.map((b, i) => {
                const k = b.kind ?? (i === buttons.length - 1 ? 'primary' : 'secondary');
                const bg = k === 'primary' ? P.primary : k === 'destructive' ? C.danger : 'transparent';
                return <Pressable key={b.text + i} onPress={() => close(b.value)} accessibilityRole="button" accessibilityLabel={b.text}
                  style={({ pressed }) => ({ minHeight: 44, paddingHorizontal: 18, borderRadius: 999, justifyContent: 'center', backgroundColor: bg, borderWidth: k === 'secondary' ? 1 : 0, borderColor: P.line, opacity: pressed ? 0.8 : 1 })}>
                  <Text style={{ fontWeight: '700', fontSize: 15, color: k === 'secondary' ? P.ink : '#fff' }}>{b.text}</Text></Pressable>;
              })}
            </View>
          </Pressable>
        </Fx>
      </Pressable>
    </Modal>
  );
}

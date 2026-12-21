// The 6-digit code: one real input lies over the drawn boxes, so a touch lands on it and Android opens the keyboard itself.
// (A 1-dot input kept the focus without a keyboard after the page before it closed, and a touch on the boxes then did nothing.)
import { vfs } from '../theme/tokens';
import React, { useEffect, useRef } from 'react';
import { Keyboard, Platform, StyleSheet, TextInput, View, type StyleProp, type TextInputProps, type ViewStyle } from 'react-native';
import { keysStep } from '../lib/codeKeys';

export function CodeEntry({ children, boxes, ...input }: { children: React.ReactNode; boxes?: StyleProp<ViewStyle> } & TextInputProps) {
  const ref = useRef<any>(null); const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const open = (tries = 0) => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      const box = ref.current; if (!box) return;
      const step = keysStep(Platform.OS, box.isFocused(), Platform.OS === 'web' ? true : Keyboard.isVisible(), tries);
      if (step === 'done') return;
      if (step === 'again') box.blur();      // focus() on an input that has the focus does nothing
      timer.current = setTimeout(() => { ref.current?.focus(); open(tries + 1); }, step === 'again' ? 60 : 0);
    }, tries ? 450 : 250);      // the page before has closed its own keyboard by then
  };
  useEffect(() => { open(); return () => { if (timer.current) clearTimeout(timer.current); }; }, []);
  return (
    <View>
      <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={boxes}>{children}</View>
      <TextInput ref={ref} keyboardType="number-pad" maxLength={6} textContentType="oneTimeCode" autoComplete={Platform.OS === 'android' ? 'sms-otp' : 'one-time-code'} caretHidden
        {...input} onPressIn={() => open(1)} style={[StyleSheet.absoluteFill, over]} />
    </View>);
}
// tiny clear letters: a touch anywhere puts the cursor after the last digit
const over = { opacity: 0.02, color: 'transparent', backgroundColor: 'transparent', fontSize: vfs(1), padding: 0, borderWidth: 0 } as const;

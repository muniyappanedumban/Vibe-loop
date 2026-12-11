// R190 Skyline sign-in (features.skyline, OFF): the look of the approved preview, light / dark / glass. Only the look lives here:
// NewSignIn keeps the one sign-in logic (requestOtp, verifyOtp, routing) and hands this view its state.
// Motion comes from the motion catalogue (both.signin_*), so the admin's motion switches and the phone's reduce-motion stop it.
import React, { useState } from 'react';
import { View, Text, Pressable, TextInput, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Fx, useMotion } from '../lib/motion';
import { t as $t } from '../lib/config';
import type { useSkyline } from '../theme/skylineHooks';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;
type P = { sky: Sky; step: 'id' | 'code'; ident: string; setIdent: (v: string) => void; code: string; onCode: (v: string) => void;
  busy: boolean; send: () => void; verify: () => void; back: () => void; create: () => void; note: string | null; toast: React.ReactNode };

export default function SkySignIn(p: P) {
  const { c, glass, type, radius, space, shadow } = p.sky;
  const floats = useMotion('both.signin_floats'), mark = useMotion('both.signin_mark_glint'), title = useMotion('both.signin_title_rise');
  const fields = useMotion('both.signin_fields_rise'), shine = useMotion('both.signin_button_shine'), press = useMotion('both.signin_button_press');
  const [focus, setFocus] = useState(false); const [down, setDown] = useState(false);
  const panel = { backgroundColor: c.surface, borderRadius: radius.sheet, borderWidth: glass ? 1 : 0, borderColor: c.line, ...(glass || p.sky.mode === 'dark' ? null : shadow.card) };
  const ring = focus ? { borderColor: c.accent, borderWidth: 2 } : { borderColor: c.line, borderWidth: 1 };
  return (
    <View style={[st.fill, { backgroundColor: c.bg }]}>
      {(glass?.glows ?? [[c.accent, 10, 8, 40], [c.accent2, 92, 40, 36]]).map(([col, x, y, r], k) => (
        <Fx key={k} on={floats} kind="float" style={[st.glow, { left: `${x - r / 2}%`, top: `${y - r / 3}%`, width: `${r * 1.4}%`, aspectRatio: 1, backgroundColor: col, opacity: glass ? 0.55 : 0.18 }]}><View /></Fx>
      ))}
      <View style={[st.body, { padding: space.xxl, gap: space.md }]}>
        <Fx on={mark} kind="float"><LinearGradient colors={c.gradient as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.mark, { borderRadius: radius.tile + 6 }, shadow.cta]}>
          <Text style={[st.markT, { color: '#fff' }]} accessibilityRole="header">VL</Text></LinearGradient></Fx>
        <Fx on={title} kind="rise"><View>
          <Text style={[type.display, { color: c.ink, fontSize: 32, lineHeight: 36, marginTop: space.md }]}>{p.step === 'id' ? $t('app.screens.SkySignIn.welcome', 'Welcome back') : $t('app.screens.SkySignIn.check', 'Check your messages')}</Text>
          <Text style={[type.body, { color: c.inkSoft, marginTop: 4 }]}>{p.step === 'id' ? $t('app.screens.SkySignIn.sub', 'Glow out loud. Hush in private.') : `${$t('app.screens.SkySignIn.sent_to', 'We sent a 6-digit code to')} ${p.ident}`}</Text>
        </View></Fx>
        <Fx on={fields} kind="rise"><View style={[panel, { padding: space.l, gap: space.md }]}>
          {p.step === 'id' ? (<>
            <Text style={[type.label, { color: c.inkSoft }]}>{$t('app.screens.SkySignIn.id_label', 'Phone number or email')}</Text>
            <TextInput value={p.ident} onChangeText={p.setIdent} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} autoCapitalize="none"
              placeholder="98765 43210 or you@example.com" placeholderTextColor={c.inkSoft} accessibilityLabel={$t('app.screens.SkySignIn.id_label', 'Phone number or email')}
              keyboardAppearance={p.sky.mode === 'light' ? 'light' : 'dark'} style={[st.input, ring, { borderRadius: radius.input + 4, color: c.ink, backgroundColor: c.surface2 }]} />
          </>) : (
            <TextInput value={p.code} onChangeText={p.onCode} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} keyboardType="number-pad" maxLength={6}
              accessibilityLabel={$t('app.screens.SkySignIn.code_label', '6-digit code')} keyboardAppearance={p.sky.mode === 'light' ? 'light' : 'dark'}
              style={[st.input, st.code, ring, { borderRadius: radius.input + 4, color: c.ink, backgroundColor: c.surface2 }]} />
          )}
          <Pressable onPress={p.step === 'id' ? p.send : p.verify} disabled={p.busy || (p.step === 'code' && p.code.length !== 6)} onPressIn={() => setDown(true)} onPressOut={() => setDown(false)}
            accessibilityRole="button" style={{ transform: [{ scale: press && down ? 0.97 : 1 }], opacity: p.busy ? 0.7 : 1 }}>
            <Fx on={shine} kind="shimmer" loop><LinearGradient colors={c.gradient as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={[st.cta, { borderRadius: radius.pill }, glass ? null : shadow.cta]}>
              <Text style={[type.h3, { color: '#fff' }]}>{p.busy ? '…' : p.step === 'id' ? $t('app.screens.SkySignIn.send', 'Send code') : $t('app.screens.SkySignIn.verify', 'Verify')}</Text>
            </LinearGradient></Fx>
          </Pressable>
          {p.step === 'code' ? <Pressable onPress={p.back} accessibilityRole="button" style={st.link}><Text style={[type.label, { color: c.accent }]}>{$t('app.screens.SkySignIn.other', 'Use a different number or email')}</Text></Pressable> : null}
        </View></Fx>
        {p.step === 'id' ? <Pressable onPress={p.create} accessibilityRole="button" style={st.link}><Text style={[type.bodySm, { color: c.inkSoft }]}>{$t('app.screens.SkySignIn.new', 'New to VibeLoop?')} <Text style={{ color: c.accent, fontWeight: '800' }}>{$t('app.screens.SkySignIn.create', 'Create an account')}</Text></Text></Pressable> : null}
        {p.note ? <Text style={[type.small, { color: c.danger }]} accessibilityRole="alert">{p.note}</Text> : null}
      </View>
      {p.toast}
    </View>
  );
}

const st = StyleSheet.create({
  fill: { flex: 1, overflow: 'hidden' },
  glow: { position: 'absolute', borderRadius: 999 },
  body: { flex: 1, justifyContent: 'center' },
  mark: { width: 72, height: 72, alignItems: 'center', justifyContent: 'center' },
  markT: { fontSize: 26, fontWeight: '800' },
  input: { minHeight: 52, paddingHorizontal: 14, fontSize: 16 },
  code: { fontSize: 26, letterSpacing: 10, textAlign: 'center' },
  cta: { height: 54, alignItems: 'center', justifyContent: 'center' },
  link: { alignItems: 'center', paddingVertical: 8, minHeight: 44, justifyContent: 'center' },
});

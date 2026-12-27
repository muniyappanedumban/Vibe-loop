// R190 Skyline sign-in (features.skyline, OFF): the look of the approved preview, light / dark / glass. Only the look lives here:
// NewSignIn keeps the one sign-in logic (requestOtp, verifyOtp, routing) and hands this view its state.
// Glass draws the shared SkyGlassGround (drifting under both.signin_floats). Motion comes from the motion catalogue (both.signin_*), so the admin's motion switches and the phone's reduce-motion stop it.
import { DoorTop } from '../components/DoorTop';
import { sayWith } from '../lib/sayWith';
import { vfs, vsp } from '../theme/tokens';
import { BrandMark } from '../components/BrandMark';
import React, { useRef, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, TextInput, StyleSheet, KeyboardAvoidingView } from 'react-native';
import { CodeEntry } from '../components/CodeEntry';
import { CodeBox, CodeShake } from '../components/CodeBox';
import { CountryCode } from '../components/CountryCode';
import { keepIdent, showsCode } from '../lib/signIdent';
import { LinearGradient } from 'expo-linear-gradient';
import { mainOf } from '../theme/skyline';
import { Fx, useMotion } from '../lib/motion';
import { t as $t } from '../lib/config';
import type { useSkyline } from '../theme/skylineHooks';
import { SkyGlassGround } from '../components/SkyGlassGround';
import { CinemaHero } from '../components/SignInCinema';
import { useConfig } from '../lib/config';
import { Icon, IconName } from '../components/Icon';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;
type P = { sky: Sky; step: 'id' | 'code'; ident: string; setIdent: (v: string) => void; code: string; onCode: (v: string) => void;
  busy: boolean; send: () => void; verify: () => void; back: () => void; create: () => void; note: string | null; toast: React.ReactNode; /** "New code in 12s"; null: a new code may be asked for now */ wait: string | null;
  /** where the code went, as the server masks it */ sentTo?: string; /** shown only when no SMS/email provider is connected */ demoCode?: string | null; demoSms?: boolean };

export default function SkySignIn(p: P) {
  const { c, glass, type, radius, space, shadow } = p.sky;
  const floats = useMotion('both.signin_floats'), mark = useMotion('both.signin_mark_glint'), title = useMotion('both.signin_title_rise');
  const fields = useMotion('both.signin_fields_rise'), shine = useMotion('both.signin_button_shine'), press = useMotion('both.signin_button_press');
  const bg = useMotion('both.signin_bg'), glow = useMotion('both.signin_box_glow'), shake = useMotion('both.signin_error_shake');
  const cine = useConfig(x => (x.cfg.features as any).signinCinema === true) && p.step === 'id';   // owner 12 Dec: the same cinematic hero as the classic sign-in
  const [focus, setFocus] = useState(false); const [down, setDown] = useState(false); const [hover, setHover] = useState<string | null>(null);   // hover: web and pointer devices
  const panel = { backgroundColor: c.surface, borderRadius: radius.sheet, borderWidth: glass ? 1 : 0, borderColor: c.line, ...(glass || p.sky.mode === 'dark' ? null : shadow.card) };
  const ring = focus ? { borderColor: c.accent, borderWidth: 2, ...(glow ? { shadowColor: c.accent, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 0 } } : null) }
    : hover === 'input' ? { borderColor: c.accent, borderWidth: 1 } : { borderColor: c.line, borderWidth: 1 };
  const hv = (k: string) => ({ onHoverIn: () => setHover(k), onHoverOut: () => setHover(h => (h === k ? null : h)) });
  return (
    <KeyboardAvoidingView behavior="padding" style={[st.fill, { backgroundColor: c.bg }]}>{/* redesign 19 Dec: Android draws edge to edge, so the window no longer shrinks for the keyboard; without this the number and code boxes sat under it */}
      {glass ? <SkyGlassGround glass={glass} base={c.bg} drift={floats} /> : null}
      <View style={[st.body, { padding: space.xxl, gap: space.md }]}>
        {cine ? <CinemaHero colors={c.gradient as any} title={$t('app.screens.SkySignIn.welcome', 'Welcome back')} sub={$t('app.screens.SkySignIn.sub', 'Glow out loud. Hush in private.')} tab="in" signupOpen onTab={m => { if (m === 'up') p.create(); }} /> : <>
        {/* Round D design: a colour band with two drifting picture cards, the ring and the LOOPVIB word (owner 19 Dec) */}
        <DoorTop at={p.step === 'id' ? 0.3 : 0.7}>
        <LinearGradient colors={p.step === 'id' ? ['#2F6BFF', '#1638B8'] : ['#6A4DFF', '#2F6BFF']} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.band, { borderRadius: radius.sheet }]}>
          <Fx on={floats} kind="float" style={[st.card1]}><LinearGradient colors={['#FF6A4D', '#FFB21E']} style={st.cardFill} /></Fx>
          <Fx on={floats} kind="sway" style={[st.card2]}><LinearGradient colors={['#6A4DFF', '#FF6A4D']} style={st.cardFill} /></Fx>
          <Fx on={mark} kind="float"><View accessibilityRole="header" accessibilityLabel={$t("app.screens.SkySignIn.loopvib", "LoopVib")}><BrandMark size={56} /></View></Fx>
          <Text style={st.word}>{$t("app.screens.SkySignIn.loopvib_2", "LOOPVIB")}</Text>
          <Text style={st.by}>{$t('app.splash.by', 'LOOPVIB · A product of DENDO')}</Text>
        </LinearGradient>
        </DoorTop>
        <Fx on={title} kind="rise" trigger={p.step}><View>
          <Text style={[type.display, { color: c.ink, fontSize: vfs(30), lineHeight: 38, fontWeight: '900', marginTop: space.sm }]}>{p.step === 'id' ? $t('app.screens.SkySignIn.your_number', 'Your number') : $t('app.screens.SkySignIn.enter_code', 'Enter the code')}</Text>
          <Text style={[type.body, { color: c.inkSoft, marginTop: 4 }]}>{p.step === 'id' ? $t('app.screens.SkySignIn.we_send', 'We send a 6-digit code.') : sayWith($t('app.screens.SkySignIn.sent_to', 'We sent a 6-digit code to {x}'), p.sentTo ?? p.ident)}</Text>
        </View></Fx>
        </>}
        <Fx on={fields} kind="rise" trigger={p.step}><View style={[panel, { padding: space.l, gap: space.md }]}>
          {p.step === 'id' ? (<>
            <Text style={[type.label, { color: c.inkSoft }]}>{$t('app.screens.SkySignIn.id_label', 'Phone number or email')}</Text>
            <View {...hv('input')} style={[ring, st.inputRow, { borderRadius: radius.input + 4, backgroundColor: c.surface2 }]}>{showsCode(p.ident) ? <CountryCode color={c.ink} style={{ paddingRight: 0 }} /> : null}<TextInput value={p.ident} onChangeText={v => p.setIdent(keepIdent(v))} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} autoCapitalize="none" autoCorrect={false} autoComplete="username" returnKeyType="send" onSubmitEditing={p.send}
              placeholder="98765 43210" placeholderTextColor={c.inkSoft} accessibilityLabel={$t('app.screens.SkySignIn.id_label', 'Phone number or email')}
              keyboardAppearance={p.sky.mode === 'light' ? 'light' : 'dark'} style={[st.input, { flex: 1, minWidth: 0, color: c.ink }]} /></View>
          </>) : (<>
            {p.demoCode ? <Fx on={fields} kind="drop"><View style={[st.demo, { backgroundColor: c.surface2, borderRadius: radius.input }]}>
              <Icon name="flag" size={18} color={c.inkSoft} />
              <View style={{ flex: 1 }}><Text style={[type.label, { color: c.ink }]}>{p.demoSms ? $t('app.screens.SkySignIn.demo_sms', 'Demo mode: SMS is not connected') : $t('app.screens.SkySignIn.demo_email', 'Demo mode: email is not connected')}</Text>
                <Text style={[type.small, { color: c.inkSoft }]}>{$t('app.screens.SkySignIn.demo_code', 'Your code is')} <Text style={{ color: c.ink, fontWeight: '800', letterSpacing: 2 }}>{p.demoCode}</Text></Text></View>
              <Pressable onPress={() => p.onCode(p.demoCode!)} accessibilityRole="button" {...hv('usecode')} style={[st.use, { borderRadius: radius.pill, backgroundColor: hover === 'usecode' ? c.accent : c.surface, borderColor: c.accent }]}><Text style={[type.label, { color: hover === 'usecode' ? c.onAccent : c.accent }]}>{$t('app.screens.SkySignIn.use', 'Use')}</Text></Pressable>
            </View></Fx> : null}
            <CodeShake wrong={p.note}><CodeEntry boxes={st.boxes} value={p.code} onChangeText={p.onCode} onFocus={() => setFocus(true)} onBlur={() => setFocus(false)} accessibilityLabel={$t('app.screens.SkySignIn.code_label', '6-digit code')} keyboardAppearance={p.sky.mode === 'light' ? 'light' : 'dark'}>
              {[0, 1, 2, 3, 4, 5].map(i => { const at = p.code.length === i && focus; return (
                <CodeBox key={i} i={i} digit={p.code[i]} here={at} busy={p.busy} color={c.accent} style={[st.box, { borderRadius: radius.input, backgroundColor: c.surface2, borderColor: at || p.code[i] || hover === 'boxes' ? c.accent : c.line, borderWidth: at ? 2 : 1, transform: [{ translateY: at ? -3 : 0 }] },
                  at && glow ? { shadowColor: c.accent, shadowOpacity: 0.35, shadowRadius: 10, shadowOffset: { width: 0, height: 0 } } : null]}>
                  {p.code[i] ? <Text style={[type.title, { color: c.ink }]}>{p.code[i]}</Text> : null}
                </CodeBox>); })}
            </CodeEntry></CodeShake>
          </>)}
          <Pressable onPress={p.step === 'id' ? p.send : p.verify} disabled={p.busy || (p.step === 'code' ? p.code.length !== 6 : !!p.wait)} onPressIn={() => setDown(true)} onPressOut={() => setDown(false)} {...hv('cta')}
            accessibilityRole="button" style={{ transform: [{ scale: press && down ? 0.97 : hover === 'cta' ? 1.02 : 1 }, { translateY: hover === 'cta' && !down ? -2 : 0 }], opacity: p.busy ? 0.7 : 1 }}>
            <Fx on={shine} kind="shimmer" loop><LinearGradient colors={mainOf(c).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={[st.cta, { borderRadius: radius.pill }, glass ? null : shadow.cta]}>
              <Text style={[type.h3, { color: mainOf(c).ink }]}>{p.busy ? (p.step === 'id' ? $t('app.screens.NewSignIn.sending', 'Sending…') : $t('app.screens.NewSignIn.checking', 'Checking…')) : p.step === 'id' ? p.wait ?? $t('app.screens.SkySignIn.send', 'Send code') : $t('app.screens.SkySignIn.verify', 'Verify')}</Text>
            </LinearGradient></Fx>
          </Pressable>
          {p.step === 'code' ? <Pressable onPress={p.send} disabled={p.busy || !!p.wait} accessibilityRole="button" accessibilityState={{ disabled: p.busy || !!p.wait }} style={st.link}><Text style={[type.label, { color: p.wait ? c.inkSoft : c.accent }]}>{p.wait ?? $t('app.screens.NewSignIn.again', 'Send a new code')}</Text></Pressable> : null}
          {p.step === 'code' ? <Pressable onPress={p.back} accessibilityRole="button" style={st.link} {...hv('back')}><Text style={[type.label, { color: c.accent, textDecorationLine: hover === 'back' ? 'underline' : 'none' }]}>{$t('app.screens.SkySignIn.other', 'Use a different number or email')}</Text></Pressable> : null}
        </View></Fx>
        {p.step === 'id' && !cine ? <Pressable onPress={p.create} accessibilityRole="button" style={[st.link, { opacity: hover === 'create' ? 0.8 : 1 }]} {...hv('create')}><Text style={[type.bodySm, { color: c.inkSoft }]}>{$t('app.screens.SkySignIn.new', 'New to LoopVib?')} <Text style={{ color: c.accent, fontWeight: '800' }}>{$t('app.screens.SkySignIn.create', 'Create an account')}</Text></Text></Pressable> : null}
        {p.note ? <Fx on={shake} kind="wobble" trigger={p.note}><Text style={[type.small, { color: c.danger }]} accessibilityRole="alert">{p.note}</Text></Fx> : null}
      </View>
      {p.toast}
    </KeyboardAvoidingView>
  );
}

// The graphic around the mark: Glow (spark), Hush (lock) and Ad Desk (chart) circling it; each drifts in its own way under both.signin_bg.
const ORBIT: { icon: IconName; kind: 'float' | 'sway' | 'nudge'; at: object }[] = [
  { icon: 'spark', kind: 'float', at: { top: 0, right: 6 } }, { icon: 'lock', kind: 'sway', at: { bottom: 4, left: 0 } }, { icon: 'chart', kind: 'nudge', at: { bottom: 0, right: 0 } }];
const CHIPS: { k: string; icon: IconName; label: string }[] = [{ k: 'glow', icon: 'spark', label: 'Glow: share out loud' }, { k: 'hush', icon: 'lock', label: 'Hush: private chats' }];

const st = liveSheet(() => StyleSheet.create({
  orbit: { width: 132, height: 112, justifyContent: 'center', paddingLeft: vsp(22) },
  ring: { position: 'absolute', left: 6, top: 6, width: 104, height: 104, borderRadius: 52, borderWidth: 1, borderStyle: 'dashed' },
  dot: { position: 'absolute', width: 32, height: 32, borderRadius: 16, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: vsp(12), paddingVertical: vsp(6) },
  fill: { flex: 1, overflow: 'hidden' },
  band: { height: 190, padding: vsp(20), justifyContent: 'flex-end', overflow: 'hidden' },
  card1: { position: 'absolute', width: 96, height: 124, right: 64, top: -14, transform: [{ rotate: '-8deg' }] },
  card2: { position: 'absolute', width: 86, height: 112, right: -12, top: 30, transform: [{ rotate: '9deg' }] },
  cardFill: { flex: 1, borderRadius: 22, opacity: 0.95 },
  word: { color: '#fff', fontSize: vfs(34), fontWeight: '900', letterSpacing: -0.5, marginTop: 8 },
  by: { color: '#fff', opacity: 0.8, fontSize: vfs(10), letterSpacing: 1.5, marginTop: 2 },
  body: { flex: 1, justifyContent: 'center', width: '100%', maxWidth: 480, alignSelf: 'center' },   // tablets, desktop and TV: one centred column, never a 1400-wide field
  mark: { width: 72, height: 72, alignItems: 'center', justifyContent: 'center' },
  markT: { fontSize: vfs(26), fontWeight: '800' },
  input: { minHeight: 52, paddingHorizontal: vsp(14), fontSize: vfs(16) },
  inputRow: { flexDirection: 'row', alignItems: 'center', overflow: 'hidden' },
  boxes: { flexDirection: 'row', justifyContent: 'space-between', gap: 8 },
  box: { flex: 1, maxWidth: 52, height: 58, alignItems: 'center', justifyContent: 'center' },
  demo: { flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(12) },
  use: { paddingHorizontal: vsp(16), minHeight: 36, justifyContent: 'center', borderWidth: 1 },
  cta: { height: 54, alignItems: 'center', justifyContent: 'center' },
  link: { alignItems: 'center', paddingVertical: vsp(8), minHeight: 44, justifyContent: 'center' },
}));

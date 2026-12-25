// R132 screen 60 (owner-approved prototype): "This can't be posted". The words stay in the composer, so they can be edited.
import React from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { appealWords, useBlocked } from '../lib/blockedPost';
export function BlockedPost({ navigate }: { navigate: (route: string, params?: object) => void }) {
  const b = useBlocked(x => x.b); if (!b) return null;
  const close = () => useBlocked.setState({ b: null });
  return <MoModal low transparent visible animationType="fade" onRequestClose={close}><View style={{ flex: 1, backgroundColor: '#0006', justifyContent: 'flex-end' }}>
    <View accessibilityViewIsModal style={{ backgroundColor: C.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg }}>
      <Ev motionKey="both.r132_safety_blocked_notice" kind="wobble"><Text style={T.h3} accessibilityRole="header">{$t("app.components.BlockedPost.title", "This can’t be posted")}</Text></Ev>
      <Text style={[T.body, { marginTop: S.xs }]}>{b.rule ? `${$t("app.components.BlockedPost.breaks_the_rules_on", "It breaks the LoopVib rules on:")} ${b.rule}` : $t("app.components.BlockedPost.breaks_the_rules", "It breaks the LoopVib rules.")}</Text>
      <Text style={[T.small, { marginTop: S.xs }]}>{b.suspended ? $t("app.components.BlockedPost.suspended", "Your account is suspended. You can appeal after you sign in with a code.")
        : `${b.warning && b.of ? `${$t("app.components.BlockedPost.warning", "Warning")} ${b.warning}/${b.of}. ` : ''}${$t("app.components.BlockedPost.more_warnings", "More warnings can suspend your account.")}`}</Text>
      {b.suspended ? null : <Btn title={$t("app.components.BlockedPost.edit", "Edit and try again")} style={{ marginTop: S.md }} onPress={close} />}
      {/* a suspended person's session has ended and Speak Up refuses them: signing in again leads to Account standing, where the appeal works */}
      {b.suspended ? <Btn title={$t("app.components.BlockedPost.sign_in", "Sign in with a code to appeal")} style={{ marginTop: S.md }} onPress={() => { close(); navigate('SignIn'); }} />
        : <Btn kind="ghost" title={$t("app.components.BlockedPost.appeal", "I think this is a mistake")} style={{ marginTop: S.sm }} onPress={() => { const details = appealWords(b); close(); navigate('SpeakUp', { category: 'grievance', details }); }} />}
      {b.suspended ? <Btn kind="ghost" title={$t("app.components.BlockedPost.close", "Close")} style={{ marginTop: S.sm }} onPress={close} /> : null}
    </View></View></MoModal>;
}

// Account hub (owner order, 7 Dec): one new "Account" screen that opens today's own screens. It adds no new server route and
// shows only while features.newAuthUI is ON (System.tsx row). Security, devices, two-factor, your data and deletion stay as they are.
import { vfs } from '../theme/tokens';
import React from 'react';
import { liveSheet } from '../theme/liveSheet';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row } from '../components/UI';
import { useSkyline } from '../theme/skylineHooks';
import { t as $t } from '../lib/config';
import { Glyph } from '../components/Glyph';

const LINKS: { to: string; title: string; sub: string }[] = [
  { to: 'SecurityCenter', title: 'Security', sub: 'Sign-ins, devices and alerts' },
  { to: 'Devices', title: 'Your devices and sessions', sub: 'See where you are signed in' },
  { to: 'TwoFactor', title: 'Two-factor sign-in', sub: 'Authenticator app and recovery codes' },
  { to: 'AccountActivity', title: 'Login and account activity', sub: 'Sign-ins, new devices and security changes' },
  { to: 'MyData', title: 'Download my data', sub: 'A copy of everything we keep about you' },
  { to: 'AccountStanding', title: 'Account standing', sub: 'Removed content, limits and appeals' },
  { to: 'DeleteAccount', title: 'Delete account', sub: 'Request deletion (30-day grace period)' },
];

export default function AccountHub({ navigation }: any) {
  const sky = useSkyline('glow');   // R190 full rebuild: the kit's list line (icon chevron, left edge)
  return (
    <Screen>
      <Header title={$t('app.screens.AccountHub.title', 'Account')} sub={$t('app.screens.AccountHub.sub', 'Your sign-in, security and data in one place')} />
      <Card>
        {LINKS.map((l, i) => (
          sky ? <Row key={l.to} title={$t(`app.screens.AccountHub.${l.to}`, l.title)} sub={$t(`app.screens.AccountHub.${l.to}_sub`, l.sub)} onPress={() => navigation.navigate(l.to)} /> :
          <Pressable key={l.to} onPress={() => navigation.navigate(l.to)} accessibilityRole="button" accessibilityLabel={l.title}
            style={[st.row, i === LINKS.length - 1 && { borderBottomWidth: 0 }]}>
            <View style={{ flex: 1 }}>
              <Text style={st.title}>{$t(`app.screens.AccountHub.${l.to}`, l.title)}</Text>
              <Text style={st.sub}>{$t(`app.screens.AccountHub.${l.to}_sub`, l.sub)}</Text>
            </View>
            <Glyph t="chevron" style={st.chev} />
          </Pressable>
        ))}
      </Card>
    </Screen>
  );
}

const st = liveSheet(() => StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: S.md, borderBottomWidth: 1, borderBottomColor: C.line, minHeight: 44 },
  title: { ...T.body, color: C.ink, fontWeight: '700' } as any,
  sub: { ...T.small, color: C.inkSoft, marginTop: 2 } as any,
  chev: { color: C.inkSoft, fontSize: vfs(22) },
}));

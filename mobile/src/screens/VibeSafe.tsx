import { useConfig } from '../lib/config';
// Vibe Safe (EM-14-019): scam awareness + where to report, in one place. Plain facts, real links — no fake controls.
import React from 'react';
import { Text, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row } from '../components/UI';

const SIGNS: [string, string][] = [
  ['Asking for an OTP or code', 'No real company, friend or VibeLoop staff needs your OTP. Sharing it lets someone take over your account or money.'],
  ['“Scan this QR / enter your UPI PIN to receive money”', 'You never need a PIN or QR scan to receive money. A PIN is only for paying.'],
  ['KYC / account “expiring today”', 'Banks don’t ask you to update KYC through a chat link. Open the bank’s own app instead.'],
  ['Prize, lottery or job that needs a fee first', 'Real prizes and jobs never ask you to pay to release money or start work.'],
  ['“Install AnyDesk / screen share to help you”', 'Screen-sharing apps let strangers see your OTPs and banking apps.'],
  ['Look-alike links', 'Check the real website before you type anything. Look at the whole address, not just the start.'],
  ['Pressure and secrecy', '“Do it now”, “don’t tell anyone” and emotional stories are classic pressure tricks.'],
];

export function VibeSafe({ navigation }: any) {
  const on = useConfig(x => x.cfg.features.vibeSafe === true);   // OFF by default, also when opened by navigation
  if (!on) return <Screen><Header title="Vibe Safe" /><Text style={T.small}>Vibe Safe is turned off by VibeLoop.</Text></Screen>;
  return (
    <Screen>
      <Header title="Vibe Safe" sub="Spot scams · report · get help" />
      <Card style={{ marginBottom: 12 }}>
        <Text style={T.h3} accessibilityRole="header">Warning signs</Text>
        {SIGNS.map(([t, d]) => <Row key={t} icon="shield" title={t} sub={d} />)}
      </Card>
      <Card style={{ marginBottom: 12 }}>
        <Text style={T.h3} accessibilityRole="header">If something feels wrong</Text>
        <Row icon="flag" title="Report to VibeLoop (Speak Up)" sub="Scams, impersonation, harassment — a person reviews it" onPress={() => navigation.navigate('SpeakUp')} />
        <Row icon="shield" title="Privacy & safety settings" sub="Block, restrict, who can message you" onPress={() => navigation.navigate('Trust')} />
        <Row icon="bell" title="Lost money? Call 1930" sub="India’s national cyber-crime helpline; report fast" onPress={() => Linking.openURL('tel:1930').catch(() => {})} />
        <Row icon="globe" title="cybercrime.gov.in" sub="File a cyber-crime complaint online" onPress={() => Linking.openURL('https://cybercrime.gov.in').catch(() => {})} />
      </Card>
      <Text style={[T.small, { marginBottom: 20 }]}>In an emergency call 112.</Text>
    </Screen>
  );
}

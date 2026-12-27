import { AlsoHere } from '../components/AlsoHere';
import { t as $t } from '../lib/config';
import { useConfig } from '../lib/config';
// Vibe Safe (EM-14-019): scam awareness + where to report, in one place. Plain facts, real links — no fake controls.
import React from 'react';
import { Text, Linking } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row } from '../components/UI';
import { OffNote } from '../components/OffNote';

const SIGNS: [string, string][] = [
  ['Asking for an OTP or code', 'No real company, friend or LoopVib staff needs your OTP. Sharing it lets someone take over your account or money.'],
  ['“Scan this QR / enter your UPI PIN to receive money”', 'You never need a PIN or QR scan to receive money. A PIN is only for paying.'],
  ['KYC / account “expiring today”', 'Banks don’t ask you to update KYC through a chat link. Open the bank’s own app instead.'],
  ['Prize, lottery or job that needs a fee first', 'Real prizes and jobs never ask you to pay to release money or start work.'],
  ['“Install AnyDesk / screen share to help you”', 'Screen-sharing apps let strangers see your OTPs and banking apps.'],
  ['Look-alike links', 'Check the real website before you type anything. Look at the whole address, not just the start.'],
  ['Pressure and secrecy', '“Do it now”, “don’t tell anyone” and emotional stories are classic pressure tricks.'],
];

export function VibeSafe({ navigation }: any) {
  const on = useConfig(x => x.cfg.features.vibeSafe === true);   // OFF by default, also when opened by navigation
  if (!on) return <Screen><Header title={$t("app.screens.VibeSafe.vibe_safe", "Vibe Safe")} /><OffNote text={$t("app.screens.VibeSafe.vibe_safe_is_turned_off_by_vibeloop", "Vibe Safe is turned off by LoopVib.")} of={['vibeSafe']} /></Screen>;
  return (
    <Screen>
      <Header title={$t("app.screens.VibeSafe.vibe_safe", "Vibe Safe")} sub={$t("app.screens.VibeSafe.spot_scams_report_get_help", "Spot scams · report · get help")} />
      <Card style={{ marginBottom: 12 }}>
        <Text style={T.h3} accessibilityRole="header">{$t("app.screens.VibeSafe.warning_signs", "Warning signs")}</Text>
        {SIGNS.map(([t, d]) => <Row key={t} icon="shield" title={t} sub={d} />)}
      </Card>
      <Card style={{ marginBottom: 12 }}>
        <Text style={T.h3} accessibilityRole="header">{$t("app.screens.VibeSafe.if_something_feels_wrong", "If something feels wrong")}</Text>
        <Row icon="flag" title={$t("app.screens.VibeSafe.report_to_vibeloop_speak_up", "Report to LoopVib (Speak Up)")} sub={$t("app.screens.VibeSafe.scams_impersonation_harassment_a_person_", "Scams, impersonation, harassment — a person reviews it")} onPress={() => navigation.navigate('SpeakUp')} />
        <Row icon="shield" title={$t("app.screens.VibeSafe.privacy_safety_settings", "Privacy & safety settings")} sub={$t("app.screens.VibeSafe.block_restrict_who_can_message_you", "Block, restrict, who can message you")} onPress={() => navigation.navigate('Trust')} />
        <Row icon="bell" title={$t("app.screens.VibeSafe.lost_money_call_1930", "Lost money? Call 1930")} sub={$t("app.screens.VibeSafe.india_s_national_cyber_crime_helpline_re", "India’s national cyber-crime helpline; report fast")} onPress={() => Linking.openURL('tel:1930').catch(() => {})} />
        <Row icon="globe" title={$t("app.screens.VibeSafe.cybercrime_gov_in", "cybercrime.gov.in")} sub={$t("app.screens.VibeSafe.file_a_cyber_crime_complaint_online", "File a cyber-crime complaint online")} onPress={() => Linking.openURL('https://cybercrime.gov.in').catch(() => {})} />
      </Card>
      <AlsoHere routes={['SafetyCentre']} navigation={navigation} />
      <Text style={[T.small, { marginBottom: 20 }]}>{$t("app.screens.VibeSafe.in_an_emergency_call_112", "In an emergency call 112.")}</Text>
    </Screen>
  );
}

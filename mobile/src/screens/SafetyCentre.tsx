// Safety centre (CAT10K M043.A10) — one place for the safety tools that already exist, plus the account recovery guide
// (M043.A07) and plain safety tips (M043.A06). Every row opens a real screen; rows switched off in the catalogue hide.
import { HelpHead } from '../engines/AreaLook';
import { TourSpot } from '../components/Tour';
import React from 'react';
import { Linking, Text, View } from 'react-native';
import { HubTiles } from '../components/HubTiles';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Section } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { useHelpOn } from './HelpNow';
import { useCatalogOn, itemId } from '../lib/catalog10k';
import { HandyRow } from '../handy/Row';

const TIPS = [
  'LoopVib staff never ask for your password, OTP or UPI PIN — in chats, calls or email.',
  'Only open files and links you expected. A message saying "urgent" or "you won" is a common trick.',
  'Turn on two-factor sign-in, and keep your recovery codes somewhere safe and offline.',
  'If someone threatens you or asks for money to keep a photo private, don\'t pay. Block, report, and keep the evidence.',
  'In danger right now? Call 112. Cyber crime helpline: 1930.',
];
const RECOVERY = [
  'Can\'t sign in? Use "Lost access to your email?" on the sign-in screen.',
  'Tell us your @handle, an email we can reply to, and details only the owner would know (when you joined, people you chat with, recent posts).',
  'Our team checks it and replies to that email. We never ask for your password.',
  'Once your account is back: change your password, sign out other devices, and turn on two-factor sign-in.',
];

export function SafetyCentre({ navigation }: any) {
  const tips = useCatalogOn(itemId(43, 6, 1), 'glow'); const guide = useCatalogOn(itemId(43, 7, 1), 'glow'); const help = useHelpOn(), area = useSwitch('areaScreens'), walk = useSwitch('walkHome'), loop = useSwitch('loopLook');
  const go = (s: string, p?: any) => () => navigation.navigate(s, p);
  return (
    <Screen>
      <Header title={$t("app.screens.SafetyCentre.safety_centre", "Safety centre")} sub={$t("app.screens.SafetyCentre.tools_to_stay_in_control_of_who_reaches_", "Tools to stay in control of who reaches you")} />
      {area ? <TourSpot id="safety.help"><HelpHead help={help} onHelp={go('HelpNow')} /></TourSpot> : null}
      {loop ? <View style={{ marginBottom: S.md }}><HubTiles doors={[
        { key: 'face', icon: 'user', title: $t("app.screens.SafetyCentre.uses_my_face", "Someone uses my face or name"), sub: $t("app.screens.SafetyCentre.uses_my_face_sub", "Tell us, a person checks it"), open: go('SpeakUp', { category: 'impersonation' }) },
        { key: 'fear', icon: 'flag', title: $t("app.screens.SafetyCentre.frightens_me", "Someone frightens me"), sub: $t("app.screens.SafetyCentre.frightens_me_sub", "Report it. In danger now, call 112"), open: go('SpeakUp', { category: 'harassment' }) },
        { key: 'child', icon: 'shield', title: $t("app.screens.SafetyCentre.child_in_danger", "A young person is in danger"), sub: $t("app.screens.SafetyCentre.child_in_danger_sub", "It goes in as urgent"), open: go('SpeakUp', { category: 'child_safety' }) },
        { key: 'money', icon: 'bell', title: $t("app.screens.SafetyCentre.money_taken", "My money was taken"), sub: $t("app.screens.SafetyCentre.money_taken_sub", "Opens your phone to call 1930, the cyber crime helpline"), open: () => Linking.openURL('tel:1930').catch(() => {}) },
      ]}><></></HubTiles></View> : null}
      <Card>
        {help && !area ? <TourSpot id="safety.help"><Row icon="live" tint={C.danger} title={$t('app.HelpNow.title', 'Help in danger')} onPress={go('HelpNow')} /></TourSpot> : null}
        {walk ? <Row icon="pin" title={$t('app.HelpNow.walk', 'Walk me home')} sub={$t("app.screens.SafetyCentre.walk_sub", "Friends you choose stay with you on the way")} onPress={go('Engines', { kind: 'walkHome' })} /> : null}
        <Row icon="shield" title={$t("app.screens.SafetyCentre.security_centre", "Security centre")} sub={$t("app.screens.SafetyCentre.sign_ins_devices_two_factor", "Sign-ins, devices, two-factor")} onPress={go('SecurityCenter')} />
        <Row icon="lock" title={$t("app.screens.SafetyCentre.privacy", "Privacy")} sub={$t("app.screens.SafetyCentre.who_can_see_and_contact_you", "Who can see and contact you")} onPress={go('Settings', { section: 'privacy' })} />
        <Row icon="users" title={$t("app.screens.SafetyCentre.blocked_people", "Blocked people")} sub={$t("app.screens.SafetyCentre.people_who_can_t_reach_you_in_hush", "People who can't reach you in Hush")} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} />
        <Row icon="flag" title={$t("app.screens.SafetyCentre.report_something", "Report something")} sub={$t("app.screens.SafetyCentre.harassment_scams_impersonation", "Harassment, scams, impersonation")} onPress={go('SpeakUp')} />
        <Row icon="clock" title={$t("app.screens.SafetyCentre.my_reports", "My reports")} sub={$t("app.screens.SafetyCentre.see_what_happened_to_what_you_reported", "See what happened to what you reported")} onPress={go('SpeakUp', { tab: 'mine' })} />
        <Row icon="shield" title={$t("app.screens.SafetyCentre.sos_lane", "SOS Lane")} sub={$t("app.screens.SafetyCentre.emergency_numbers_and_what_to_do", "Emergency numbers and what to do")} onPress={go('PageView', { slug: 'sos-lane' })} />
      </Card>
      {tips ? <Section title={$t("app.screens.SafetyCentre.safety_tips", "Safety tips")}><Card>{TIPS.map(t => <Text key={t} style={[T.body, { marginBottom: 8 }]}>• {t}</Text>)}</Card></Section> : null}
      {guide ? <Section title={$t("app.screens.SafetyCentre.if_you_lose_access_to_your_account", "If you lose access to your account")}><Card>
        {RECOVERY.map((t, i) => <Text key={t} style={[T.body, { marginBottom: 8 }]}>{i + 1}. {t}</Text>)}
        <Row icon="user" title={$t("app.screens.SafetyCentre.start_account_recovery", "Start account recovery")} onPress={go('AccountRecovery')} />
      </Card></Section> : null}
      <HandyRow sec="safe" ids={['where-a-link-really-goes', 'how-long-to-guess-it', 'code-in-words', 'are-you-really-you']} navigation={navigation} />
    </Screen>
  );
}

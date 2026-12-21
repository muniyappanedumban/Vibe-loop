// Safety centre (CAT10K M043.A10) — one place for the safety tools that already exist, plus the account recovery guide
// (M043.A07) and plain safety tips (M043.A06). Every row opens a real screen; rows switched off in the catalogue hide.
import { TourSpot } from '../components/Tour';
import React from 'react';
import { Text } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Section } from '../components/UI';
import { t as $t } from '../lib/config';
import { useHelpOn } from './HelpNow';
import { useCatalogOn, itemId } from '../lib/catalog10k';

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
  const tips = useCatalogOn(itemId(43, 6, 1), 'glow'); const guide = useCatalogOn(itemId(43, 7, 1), 'glow'); const help = useHelpOn();
  const go = (s: string, p?: any) => () => navigation.navigate(s, p);
  return (
    <Screen>
      <Header title="Safety centre" sub="Tools to stay in control of who reaches you" />
      <Card>
        {help ? <TourSpot id="safety.help"><Row icon="live" tint={C.danger} title={$t('app.HelpNow.title', 'Help in danger')} onPress={go('HelpNow')} /></TourSpot> : null}
        <Row icon="shield" title="Security centre" sub="Sign-ins, devices, two-factor" onPress={go('SecurityCenter')} />
        <Row icon="lock" title="Privacy" sub="Who can see and contact you" onPress={go('Settings', { section: 'privacy' })} />
        <Row icon="users" title="Blocked people" sub="People who can't reach you in Hush" onPress={go('HushBlocked')} />
        <Row icon="flag" title="Report something" sub="Harassment, scams, impersonation" onPress={go('SpeakUp')} />
        <Row icon="clock" title="My reports" sub="See what happened to what you reported" onPress={go('SpeakUp', { tab: 'mine' })} />
        <Row icon="shield" title="SOS Lane" sub="Emergency numbers and what to do" onPress={go('PageView', { slug: 'sos-lane' })} />
      </Card>
      {tips ? <Section title="Safety tips"><Card>{TIPS.map(t => <Text key={t} style={[T.body, { marginBottom: 8 }]}>• {t}</Text>)}</Card></Section> : null}
      {guide ? <Section title="If you lose access to your account"><Card>
        {RECOVERY.map((t, i) => <Text key={t} style={[T.body, { marginBottom: 8 }]}>{i + 1}. {t}</Text>)}
        <Row icon="user" title="Start account recovery" onPress={go('AccountRecovery')} />
      </Card></Section> : null}
    </Screen>
  );
}

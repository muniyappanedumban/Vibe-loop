// Simple LoopVib (owner, 13 Dec, point 6): Settings in at most 8 groups with search on top. Every row opens an existing page; the search
// finds every other setting, and "All settings" opens the full page, so nothing is lost. Rules in lib/settingsSimple.ts.
// The same page on both sides (Hush draws it with the Hush kit); "More tools" and Sign out are last: people come here for their account.
import { t as $t } from '../lib/config';
import React, { useMemo } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Row } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { SettingsFinder, SETTINGS_INDEX } from './SettingsFinder';
import { simpleGroups } from '../lib/settingsSimple';
import { openEntry } from '../lib/settingsSearch';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { tabAlias } from '../lib/tabs';
import { useConfig, useFeature } from '../lib/config';
import { MoreTools } from '../components/MoreTools';
import { SignOutButton } from '../components/SignOutButton';
import { CScreen, CHeader, CCard, CRow, ct } from '../chat/ui';
import { SkySide } from '../theme/skylineHooks';

export function SettingsSimple({ navigation, side = 'glow' }: { navigation: any; side?: 'glow' | 'hush' }) {
  const features = useConfig(x => x.cfg.features) as any; const sections = useConfig(x => (x.cfg as any).sections);
  const groups = useMemo(() => simpleGroups(SETTINGS_INDEX, features, sections), [features, sections]);
  const all = () => { const r = side === 'hush' ? 'HushSettings' : 'SettingsHub'; if (navigation.push) navigation.push(r, { full: true }); else navigation.navigate(r, { full: true }); };
  const open = (e: any) => openEntry(e, navigation, useSectionsOpen.getState().reveal, tabAlias);
  const title = $t('app.screens.SettingsSimple.title', 'Settings'); const helpT = $t('app.screens.SettingsSimple.help', 'Help'); const allT = $t('app.screens.SettingsSimple.all', 'All settings');
  const allSub = $t('app.screens.SettingsSimple.all_sub', 'Look, motion, app lock and every other setting');
  const gName = (k: string, l: string) => $t('app.screens.SettingsSimple.group.' + k, l); const rName = (id: string, l: string) => $t('app.screens.SettingsSimple.row.' + id, l);
  if (side === 'hush') return (
    <CScreen>
      <CHeader title={title} />
      <SkySide.Provider value="hush"><SettingsFinder navigation={navigation} side="hush" /></SkySide.Provider>
      {groups.map(g => <CCard key={g.key} style={{ marginBottom: 12 }}>
        <Text style={[ct.small, { marginBottom: 4 }]} accessibilityRole="header">{gName(g.key, g.label)}</Text>
        {g.rows.map(r => <CRow key={r.e.id} title={rName(r.e.id, r.title)} onPress={() => open(r.e)} />)}
      </CCard>)}
      <CCard style={{ marginBottom: 12 }}>
        <CRow title={helpT} onPress={() => navigation.navigate('ContentHub')} />
        <CRow title={allT} sub={allSub} onPress={all} />
      </CCard>
      <SkySide.Provider value="hush"><MoreTools /><SignOutButton navigation={navigation} /></SkySide.Provider>
    </CScreen>
  );
  return (
    <Screen>
      <Header title={title} />
      <SettingsFinder navigation={navigation} side="glow" />
      {groups.map(g => <Card key={g.key} style={{ marginBottom: 12 }}>
        <Text style={[T.small, { marginBottom: 4 }]} accessibilityRole="header">{gName(g.key, g.label)}</Text>
        {g.rows.map(r => <Row key={r.e.id} icon={g.icon as any} title={rName(r.e.id, r.title)} onPress={() => open(r.e)} />)}
      </Card>)}
      <Card style={{ marginBottom: 12 }}>
        <Row icon="bulb" title={helpT} onPress={() => navigation.navigate('ContentHub')} />
        <TourAgain />
        <TaglinesMine />
        <Row icon="gear" title={allT} sub={allSub} onPress={all} />
      </Card>
      <MoreTools />
      <SignOutButton navigation={navigation} />
    </Screen>
  );
}

// 19 Dec taglines (features.taglines, OFF): the person's own off for every LoopVib line.
function TaglinesMine() {
  const on = useFeature('taglines'); const [off, setOff] = React.useState<boolean | null>(null); const [bad, setBad] = React.useState(false);
  React.useEffect(() => { if (on) call<{ off: boolean }>('GET', '/me/taglines').then(x => setOff(x.off)).catch(() => {}); }, [on]);
  if (!on || off === null) return null;
  return <Row icon="spark" title={off ? $t('app.screens.SettingsSimple.taglines_on', 'Show LoopVib lines') : $t('app.screens.SettingsSimple.taglines_off', 'Hide LoopVib lines')} sub={bad ? $t('app.screens.SettingsSimple.not_saved', 'Not saved. Check your connection and try again.') : undefined} onPress={() => call<{ off: boolean }>('PUT', '/me/taglines', { off: !off }).then(x => { setOff(x.off); setBad(false); }).catch(() => setBad(true))} />;
}

// 19 Dec tours (features.appTour, OFF): show every tour once more, or keep them off for me.
function TourAgain() {
  const on = useFeature('appTour'); const [off, setOff] = React.useState<boolean | null>(null); const [said, setSaid] = React.useState('');
  React.useEffect(() => { if (on) call<{ off: boolean }>('GET', '/me/tours').then(x => setOff(x.off)).catch(() => {}); }, [on]);
  if (!on || off === null) return null;
  return <>
    <Row icon="play" title={$t('app.screens.SettingsSimple.tour_again', 'Show the tours again')} sub={said || undefined} onPress={() => call('POST', '/me/tours/again').then(() => { setOff(false); setSaid($t('app.screens.SettingsSimple.tour_again_done', 'Each part shows its tour on your next visit.')); }).catch(() => setSaid($t('app.screens.SettingsSimple.not_saved', 'Not saved. Check your connection and try again.')))} />
    <Row icon="close" title={off ? $t('app.screens.SettingsSimple.tour_on', 'Turn tours on') : $t('app.screens.SettingsSimple.tour_off', 'Turn tours off')} onPress={() => call<{ off: boolean }>('PUT', '/me/tours', { off: !off }).then(x => setOff(x.off)).catch(() => setSaid($t('app.screens.SettingsSimple.not_saved', 'Not saved. Check your connection and try again.')))} />
  </>;
}

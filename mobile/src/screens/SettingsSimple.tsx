// Simple LoopVib (owner, 13 Dec, point 6): Settings in at most 8 groups with search on top. Every row opens an existing page; the search
// finds every other setting, and "All settings" opens the full page, so nothing is lost. Rules in lib/settingsSimple.ts.
import { t as $t } from '../lib/config';
import React, { useMemo } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row } from '../components/UI';
import { SettingsFinder, SETTINGS_INDEX } from './SettingsFinder';
import { simpleGroups } from '../lib/settingsSimple';
import { openEntry } from '../lib/settingsSearch';
import { useSectionsOpen } from '../lib/sectionsOpenStore';
import { tabAlias } from '../lib/tabs';
import { useConfig } from '../lib/config';
import { MoreTools } from '../components/MoreTools';

export function SettingsSimple({ navigation }: any) {
  const features = useConfig(x => x.cfg.features) as any; const sections = useConfig(x => (x.cfg as any).sections);
  const groups = useMemo(() => simpleGroups(SETTINGS_INDEX, features, sections), [features, sections]);
  return (
    <Screen>
      <Header title={$t('app.screens.SettingsSimple.title', 'Settings')} />
      <SettingsFinder navigation={navigation} side="glow" />
      <MoreTools />
      {groups.map(g => <Card key={g.key}>
        <Text style={[T.small, { marginBottom: 4 }]} accessibilityRole="header">{$t('app.screens.SettingsSimple.group.' + g.key, g.label)}</Text>
        {g.rows.map(r => <Row key={r.e.id} icon={g.icon as any} title={$t('app.screens.SettingsSimple.row.' + r.e.id, r.title)}
          onPress={() => openEntry(r.e, navigation, useSectionsOpen.getState().reveal, tabAlias)} />)}
      </Card>)}
      <Card>
        <Row icon="bulb" title={$t('app.screens.SettingsSimple.help', 'Help')} onPress={() => navigation.navigate('ContentHub')} />
        <Row icon="gear" title={$t('app.screens.SettingsSimple.all', 'All settings')} sub={$t('app.screens.SettingsSimple.all_sub', 'Look, motion, app lock and every other setting')} onPress={() => navigation.push ? navigation.push('SettingsHub', { full: true }) : navigation.navigate('SettingsHub', { full: true })} />
      </Card>
    </Screen>
  );
}

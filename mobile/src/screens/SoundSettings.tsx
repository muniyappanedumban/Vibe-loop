// Settings > Sound and picture: the person's own choices, inside what the admin allows (lib/clearSound).
import React from 'react';
import { Text } from 'react-native';
import { t as $t } from '../lib/config';
import { Screen, Header, Card, ToggleRow } from '../components/UI';
import { SoundControls, hasControls } from '../components/SoundControls';
import { setSound, useSound } from '../lib/soundPrefs';
import { S, T } from '../theme/tokens';

export function SoundSettings() {
  const [c, p] = useSound();
  return <Screen><Header title={$t('app.screens.SoundSettings.title', 'Sound and picture')} sub={$t('app.screens.SoundSettings.sub', 'Kept on this phone')} />
    {!hasControls(c, true) && !c?.rji ? <Text style={T.small}>{$t('app.screens.SoundSettings.off', 'These settings are not available right now.')}</Text> : null}
    {c && hasControls(c, true) ? <Card><SoundControls c={c} p={p} /></Card> : null}
    {c?.rji ? <Card style={{ marginTop: S.md }}><ToggleRow label={$t('app.screens.SoundSettings.rji', 'RJI may change my sound')} value={p.rji} onChange={v => setSound({ ...p, rji: v })} />
      <Text style={T.small}>{$t('app.screens.SoundSettings.rji_note', 'RJI always asks first. You tap yes or no.')}</Text></Card> : null}
  </Screen>;
}

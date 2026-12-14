// Settings > Sound and picture: the person's own choices, inside what the admin allows (lib/clearSound).
import React from 'react';
import { Text } from 'react-native';
import { t as $t } from '../lib/config';
import { Screen, Header, Card, ToggleRow } from '../components/UI';
import { SoundControls, hasControls, hasWatch } from '../components/SoundControls';
import { setSound, useSound } from '../lib/soundPrefs';
import { S, T } from '../theme/tokens';

export function SoundSettings() {
  const [c, p] = useSound(); const any = hasControls(c, true) || !!c?.notes || hasWatch(c);
  return <Screen><Header title={$t('app.screens.SoundSettings.title', 'Sound and picture')} sub={$t('app.screens.SoundSettings.sub', 'Kept on this phone')} />
    {!any && !c?.rji ? <Text style={T.small}>{$t('app.screens.SoundSettings.off', 'These settings are not available right now.')}</Text> : null}
    {c && any ? <Card><SoundControls c={c} p={p} place="all" /></Card> : null}
    {c?.rji ? <Card style={{ marginTop: S.md }}><ToggleRow label={$t('app.screens.SoundSettings.rji', 'RAJI may change my sound')} value={p.rji} onChange={v => setSound({ ...p, rji: v })} />
      <Text style={T.small}>{$t('app.screens.SoundSettings.rji_note', 'RAJI always asks first. You tap yes or no.')}</Text></Card> : null}
  </Screen>;
}

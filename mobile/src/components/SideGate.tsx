// Around the Glow tabs and the Hush tabs: a side the admin switched off is never drawn. The person goes to the other side; with both off, one
// honest page that still leads to the settings (account, own data, sign out).
import React, { useEffect } from 'react';
import { View, Text } from 'react-native';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import { t as $t, useConfig } from '../lib/config';
import { landOn, type Side } from '../lib/sides';
import { switchModule } from './ModuleSwitch';
import { Screen, Btn } from './UI';
import { PlainPage } from './Gate';
import { T } from '../theme/tokens';

export const sideGate = (side: Side, Comp: React.ComponentType<any>) => function SideGate(props: any) {
  const land = useConfig(x => landOn(x.cfg.modules, side)); const focused = useIsFocused(); const nav = useNavigation<any>();
  useEffect(() => { if (focused && land && land !== side) switchModule(nav, land); }, [focused, land]);
  if (land === side) return <><PlainPage name="Main" /><Comp {...props} /></>;
  if (land) return null;
  return <Screen><View style={{ alignItems: 'center', marginTop: 80, gap: 12 }}>
    <Text style={[T.h2, { textAlign: 'center' }]}>{$t('app.components.SideGate.off', 'LoopVib is taking a short break')}</Text>
    <Text style={[T.small, { textAlign: 'center' }]}>{$t('app.components.SideGate.why', 'Nothing of yours is lost. Please come back a little later.')}</Text>
    <Btn kind="ghost" title={$t('app.components.SideGate.settings', 'Open settings')} onPress={() => nav.navigate('SettingsHub')} />
  </View></Screen>;
};

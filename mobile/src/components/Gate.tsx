import { t as $t } from '../lib/config';
import { useBlueprint, BlueprintScreen } from './Blueprint';
// Wraps every stack screen: if the server config turns a screen off for this user's region/slab, show an honest notice.
import React from 'react';
import { View, Text } from 'react-native';
import { useConfig } from '../lib/config';
import { sectionOn } from '../lib/sectionSwitches';
import { Screen, Header, Btn } from './UI';
import { Icon } from './Icon';
import { C, T } from '../theme/tokens';
export function gate(key: string, Comp: React.ComponentType<any>) {
  const Gated = (props: any) => {
    const on = useConfig(s => s.cfg.screens[key] !== false && sectionOn(key, s.cfg.features)); const where = useConfig(s => s.cfg.resolvedFor);
    const bp = useBlueprint(key);  // EM-03 Blueprint: a published server layout replaces the built-in UI
    if (on && bp) return <BlueprintScreen layout={bp} navigation={props.navigation} />;
    if (on) return <Comp {...props} />;
    return (
      <Screen>
        <Header title={$t("app.components.Gate.not_available_here", "Not available here")} />
        <View style={{ alignItems: 'center', marginTop: 40, gap: 12 }}>
          <Icon name="globe" size={48} color={C.violet} />
          <Text style={[T.h2, { textAlign: 'center' }]}>{$t("app.components.Gate.this_section_is_turned_off_right_now", "This section is turned off right now")}</Text>
          <Text style={[T.small, { textAlign: 'center' }]}>{$t("app.components.Gate.country", "Country")} {where.country} · zone {where.zone} · plan {where.slab}. VibeLoop controls availability per region; nothing is broken.</Text>
          <Btn kind="ghost" title={$t("app.components.Gate.go_back", "Go back")} onPress={() => props.navigation.goBack()} />
        </View>
      </Screen>
    );
  };
  Gated.displayName = `Gate(${key})`;
  return Gated;
}

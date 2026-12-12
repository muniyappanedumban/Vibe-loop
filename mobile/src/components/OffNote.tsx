// R190 (vibeloop2 design check): one look for a switched-off screen, the same as the section gate's page (globe, heading,
// the reason, Go back). The screen keeps its own Header above it.
import React from 'react';
import { View, Text } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Icon } from './Icon';
import { Btn } from './UI';
import { C, T } from '../theme/tokens';
import { t as $t } from '../lib/config';

export function OffNote({ text }: { text: string }) {
  const nav = useNavigation<any>();
  return (
    <View style={{ alignItems: 'center', marginTop: 40, gap: 12 }}>
      <Icon name="globe" size={48} color={C.violet} />
      <Text style={[T.h2, { textAlign: 'center' }]}>{$t("app.components.Gate.this_section_is_turned_off_right_now", "This section is turned off right now")}</Text>
      <Text style={[T.small, { textAlign: 'center' }]}>{text}</Text>
      {nav.canGoBack() ? <Btn kind="ghost" title={$t("app.components.Gate.go_back", "Go back")} onPress={() => nav.goBack()} /> : null}
    </View>
  );
}

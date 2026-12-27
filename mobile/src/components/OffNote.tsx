// One look for every page that is switched off, also behind the section gate (Gate): globe, heading, the reason, Go back. The page keeps its own Header above it.
// It promises no date. Staff (the server says so in the config, never the app) also read which switch is off, so nobody has to guess it.
import React from 'react';
import { View, Text } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Icon } from './Icon';
import { Btn } from './UI';
import { C, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { offKeys } from '../lib/offKeys';
import { sayWith } from '../lib/sayWith';

type Props = { text: string; /** the switches this page needs: staff see the ones that are off */ of?: string[]; /** the page's own name in the admin's list of pages, when that is what is off */ page?: string; /** staff's own note for this page */ remark?: string | null };
export function OffNote({ text, of, page, remark }: Props) {
  const nav = useNavigation<any>(); const cfg = useConfig(s => s.cfg); const keys = offKeys(cfg, of, page);
  return (
    <View style={{ alignItems: 'center', marginTop: 40, gap: 12 }}>
      <Icon name="globe" size={48} color={C.violet} />
      <Text accessibilityRole="header" style={[T.h2, { textAlign: 'center' }]}>{$t("app.components.Gate.this_section_is_turned_off_right_now", "This section is turned off right now")}</Text>
      <Text style={[T.small, { textAlign: 'center' }]}>{text}</Text>
      {remark ? <Text testID="gate-remark" style={[T.body, { textAlign: 'center', marginTop: 4 }]}>{remark}</Text> : null}
      {keys ? <Text testID="off-staff" style={[T.tiny, { textAlign: 'center' }]}>{sayWith($t('app.components.OffNote.staff', 'Staff only: off in admin: {x}'), keys)}</Text> : null}
      {nav.canGoBack() ? <Btn kind="ghost" title={$t("app.components.Gate.go_back", "Go back")} onPress={() => nav.goBack()} /> : null}
    </View>
  );
}

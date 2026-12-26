import { vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { t as $t } from '../lib/config';
import { C } from '../theme/tokens';
import { Icon } from './Icon';

/** A small flag beside what somebody else wrote: opens Speak Up about exactly that. `id` is "<key>:<id>" (backend report_items.py); a question of the Ask Box has its own type.
 *  With children (a row's button) it stands beside them. Nothing on one's own. */
export function ReportFlag({ id, type = 'item', mine, children }: { id: string; type?: 'item' | 'ask' | 'service' | 'moment' | 'famphoto' | 'choir'; mine?: boolean; children?: React.ReactNode }) {
  const nav = useNavigation<any>();
  if (mine) return <>{children}</>;
  const flag = <Pressable accessibilityRole="button" accessibilityLabel={$t("app.components.ReportFlag.report", "Report")} hitSlop={14} onPress={() => nav.navigate('SpeakUp', { target: { type, id } })} style={{ padding: vsp(4), alignSelf: 'center' }}>
    <Icon name="flag" size={16} color={C.inkSoft} /></Pressable>;
  return children ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>{children}{flag}</View> : flag;
}

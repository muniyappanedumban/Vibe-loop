// Polish (owner "nothing missing", 19 Dec): list loading and empty states. Behind features.lookCompact:
// OFF keeps today's spinner and plain line; ON shows skeleton rows, and an icon + one line + an action for empty lists.
import React from 'react';
import { ActivityIndicator, Text, View, type ViewStyle } from 'react-native';
import { useFeature } from '../lib/config';
import { ListSkeleton } from '../lib/motion';
import { C, T } from '../theme/tokens';
import { Icon, type IconName } from './Icon';
import { Btn } from './UI';
import { FestLoad, FestMark } from './FestivalDay';

export function ListLoading({ rows = 3, style }: { rows?: number; style?: ViewStyle }) {
  const on = useFeature('lookCompact');
  return <FestLoad>{on ? <ListSkeleton rows={rows} /> : <ActivityIndicator color={C.violet} style={style} />}</FestLoad>;
}

export function EmptyNote({ text, icon = 'spark', action, onAction }: { text: string; icon?: IconName; action?: string; onAction?: () => void }) {
  const on = useFeature('lookCompact');
  if (!on) return action && onAction ? <View style={{ gap: 8, alignItems: 'flex-start' }}><Text style={T.small}>{text}</Text><Btn small kind="ghost" title={action} onPress={onAction} /></View> : <Text style={T.small}>{text}</Text>;      // the next step is not a matter of looks
  return <View style={{ alignItems: 'center', paddingVertical: 20, gap: 8 }}>
    <View accessible={false} style={{ width: 56, height: 56, borderRadius: 28, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><FestMark size={44}><Icon name={icon} size={26} color={C.violet} /></FestMark></View>
    <Text style={[T.small, { textAlign: 'center' }]}>{text}</Text>
    {action && onAction ? <Btn small kind="ghost" title={action} onPress={onAction} /> : null}
  </View>;
}

// Teacher check (features.teacherCheck, OFF): the words people see beside a checked tutor, and the tutor's own door to ask. Server: teacher_check.py; papers and asking: Trust & seals.
import { vsp } from '../theme/tokens';
import React, { useCallback, useState } from 'react';
import { Platform, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Card, Row } from './UI';
import { Seal } from './Seal';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';

type State = { state: 'none' | 'in_review' | 'checked' | 'refused'; reason: string | null };
/** Nothing at all for a tutor who isn't checked: nobody is ever called unchecked. */
export function CheckedByUs({ of }: { of: { teacherChecked?: boolean } }) {
  const on = useSwitch('teacherCheck'); if (!on || of.teacherChecked !== true) return null;
  return <View accessible accessibilityLabel={$t('app.teacher.checked', 'Checked by us')} style={{ flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 4 }}><Seal kind="teacher" size={15} /><Text style={[T.small, { fontWeight: '700' }]}>{$t('app.teacher.checked', 'Checked by us')}</Text></View>;
}
/** The tutor's own door. Papers are added on the phone, so the website doesn't show it. */
export function TeacherDoor({ navigation }: { navigation: any }) {
  const on = useSwitch('teacherCheck') && Platform.OS !== 'web'; const [d, setD] = useState<State | null>(null);
  useFocusEffect(useCallback(() => { if (!on) return; let live = true; call<State>('GET', '/me/teacher-check').then(r => { if (live) setD(r); }).catch(() => { if (live) setD(null); }); return () => { live = false; }; }, [on]));
  if (!on || !d) return null; const ask = d.state === 'none' || d.state === 'refused';
  const sub = d.state === 'in_review' ? $t('app.teacher.waiting', 'A person on our team is looking at it') : d.state === 'checked' ? $t('app.teacher.done', 'People see “Checked by us” where you teach') : d.state === 'refused' ? (d.reason || $t('app.teacher.again', 'Not approved. You can ask again.')) : $t('app.teacher.ask_sub', 'For tutors. A person looks at your papers. It costs nothing.');
  return <Card style={{ marginTop: S.md, paddingVertical: vsp(4) }}><Row icon="shield" title={d.state === 'checked' ? $t('app.teacher.checked', 'Checked by us') : $t('app.teacher.ask', 'Ask to be checked')} sub={sub} onPress={() => (ask ? navigation.navigate('MyTrustAsk', { kind: 'teacher' }) : navigation.navigate('MyTrust'))} /></Card>;
}

// Local groups in the LoopVib look (features.loopLook, OFF; owner 27 Dec, package clubs.tsx): each group stands on its own loop print, and its page opens with the same picture. Switch OFF: what the page always drew.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { LoopPrint } from '../engines/LoopPrint';
import { t as $t, useSwitch } from '../lib/config';
import { CChip } from './ui';
import { S, vfs, vsp } from '../theme/tokens';

const GROUND = '#0A0F1E', INK = '#FFFFFF', SOFT = '#DFE7FF';
const Words = ({ name, about, line, size }: { name: string; about?: string; line?: string; size: number }) => <View style={{ backgroundColor: 'rgba(10,15,30,.8)', paddingHorizontal: 18, paddingVertical: S.md }}>
  <Text style={{ color: INK, fontSize: vfs(size), fontWeight: '700' }}>{name}</Text>{about ? <Text style={{ color: INK, fontSize: vfs(15) }} numberOfLines={3}>{about}</Text> : null}{line ? <Text style={{ color: SOFT, fontSize: vfs(14) }}>{line}</Text> : null}</View>;

/** One group in a list. `children` (join, a code, the rules) stand under the picture, so no button is inside a button. */
export function ClubCard({ name, about, line, onPress, children }: { name: string; about?: string; line: string; onPress?: () => void; children?: React.ReactNode }) {
  const look = { minHeight: vsp(178), borderRadius: 30, overflow: 'hidden' as const, justifyContent: 'flex-end' as const, backgroundColor: GROUND };
  const inside = <><LoopPrint who={name} cols={10} rows={5} /><Words name={name} about={about} line={line} size={25} /></>;
  return <View style={{ marginBottom: S.md }}>{onPress ? <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={[name, about, line].filter(Boolean).join('. ')} style={look}>{inside}</Pressable> : <View style={look}>{inside}</View>}{children}</View>;
}
/** The top of a group's own page; a photo the group chose stays below it as before. */
export function ClubTop({ name, about }: { name: string; about?: string }) {
  if (!useSwitch('loopLook')) return null;
  return <View style={{ minHeight: vsp(180), borderRadius: 34, overflow: 'hidden', justifyContent: 'flex-end', backgroundColor: GROUND, marginBottom: S.md }}><LoopPrint who={name} cols={11} rows={5} /><Words name={name} about={about} size={29} /></View>;
}

export type ClubView = 'all' | 'mine';
/** Clubs, Mine, Near me. "Near me" is the page of local groups by state and district that is there already (regionalCommunities), not a second list. */
export function ClubTabs({ view, onView, navigation }: { view: ClubView; onView: (v: ClubView) => void; navigation: any }) {
  const near = useSwitch('regionalCommunities');
  if (!useSwitch('loopLook')) return null;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
    <CChip label={$t('app.chat.ClubLook.all', 'All groups')} active={view === 'all'} onPress={() => onView('all')} />
    <CChip label={$t('app.chat.ClubLook.mine', 'My groups')} active={view === 'mine'} onPress={() => onView('mine')} />
    {near ? <CChip icon="pin" label={$t('app.chat.ClubLook.near', 'Near me')} onPress={() => navigation.navigate('RegionalHoods')} /> : null}
  </View>;
}
const ROLE: Record<string, string> = { owner: '#FFB21E', admin: '#2F6BFF', moderator: '#12A150' };
/** The colour of a role beside a name; the role is always written there too, so nobody has to know the colours. */
export function RoleDot({ role }: { role?: string | null }) {
  if (!useSwitch('loopLook') || !role || !ROLE[role]) return null;
  return <View importantForAccessibility="no-hide-descendants" accessibilityElementsHidden style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: ROLE[role] }} />;
}

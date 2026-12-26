// Watch with our own names (features.ownNames, OFF): the video's buttons as words, under its text. The list is Motion's own, so both layouts always do the same things.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { useOwnWord } from '../lib/own';
import type { Post } from '../store/useSocial';
import { R, S } from '../theme/tokens';
import { usePassOn } from './PostR72';
import { VibeMoji } from './VibeMoji';

export type WatchBtn = { i: string | null; moji?: any; n: string; on: () => void; /** its own name, the same in every language */ l: string; /** what a person sees or hears */ a?: string };
const count = (n: string) => /\d/.test(n) && n !== '0' ? ` ${n}` : '';
function Pill({ text, label, onPress, children, disabled, on }: { text: string; label: string; onPress: () => void; children?: React.ReactNode; disabled?: boolean; on?: boolean }) {
  return <Pressable accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!disabled, selected: !!on }} disabled={disabled} onPress={onPress}
    style={({ pressed }) => ({ minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: vsp(14), borderRadius: R.pill, backgroundColor: on ? 'rgba(255,255,255,0.92)' : 'rgba(0,0,0,0.5)', opacity: disabled ? 0.5 : pressed ? 0.7 : 1 })}>
    {children}<Text maxFontSizeMultiplier={1.5} style={{ color: on ? '#14142B' : '#fff', fontWeight: '700', fontSize: vfs(14) }}>{text}</Text></Pressable>;
}

export function WatchButtons({ p, list, saved, active, navigation, children }: { p: Post; list: WatchBtn[]; saved: boolean; /** in view: only then is the server asked */ active: boolean; navigation: any; children?: React.ReactNode }) {
  const word = useOwnWord(); const pass = usePassOn(p, navigation, active); const K = 'app.components.WatchButtons.';
  const cheer = word('cheer', $t(K + 'cheers', 'Cheers')), passOn = word('passOn', $t('app.components.PostR72.repost', 'Repost'));
  const name = (b: WatchBtn) => b.l === 'React' ? cheer : b.l === 'Comments' ? $t(K + 'reply', 'Reply') : b.l === 'Share' ? $t(K + 'share', 'Share') : b.l === 'Save' ? (saved ? $t(K + 'kept', 'Kept') : $t(K + 'keep', 'Keep')) : b.l === 'Reel2Talk' ? $t(K + 'talk', 'Send in a chat') : b.a ?? b.l;
  const at = list.findIndex(b => b.l === 'Share');
  const pill = (b: WatchBtn) => <Pill key={b.l} text={name(b) + (b.l === 'Save' ? '' : count(b.n))} label={name(b)} onPress={b.on} on={b.l === 'Save' ? saved : false}>{b.moji ? <VibeMoji id={b.moji} size={22} /> : null}</Pill>;
  return <View style={{ marginTop: S.md }}>
    {pass.said ? <Text accessibilityRole="alert" style={{ color: '#fff', fontWeight: '700', marginBottom: S.sm }}>{pass.said}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm }}>
      {list.slice(0, at).map(pill)}{pass.can ? <Pill text={passOn} label={passOn} disabled={pass.busy} onPress={pass.go} /> : null}{list.slice(at).map(pill)}{children}</View></View>;
}

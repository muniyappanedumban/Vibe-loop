// The Videos page where there is no video: while the first ones load, when there are none, and the last page of the list. Always with a way on.
import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { S, vfs } from '../theme/tokens';
import { Btn } from './UI';

/** Where the buttons, the name and the words of a video will be. */
export function FlickShape() {
  return <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={StyleSheet.absoluteFill}>
    <View style={s.rail}>{[0, 1, 2, 3].map(i => <View key={i} style={s.dot} />)}</View>
    <View style={s.info}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><View style={s.face} /><View style={[s.line, { width: 120 }]} /></View><View style={[s.line, { width: '82%' }]} /><View style={[s.line, { width: '56%' }]} /></View></View>;
}
/** Words in the middle of the page with at most two buttons under them. */
export function FlickSays({ words, alert, busy, acts }: { words: string; alert?: boolean; busy?: boolean; acts?: ([string, () => void] | null)[] }) {
  return <View style={s.mid}>{busy ? <ActivityIndicator size="large" color="#fff" /> : null}<Text accessibilityRole={alert ? 'alert' : undefined} style={s.words}>{words}</Text>
    {(acts ?? []).map((a, i) => a ? <Btn key={a[0]} small kind={i ? 'ghost' : 'prism'} title={a[0]} onPress={a[1]} /> : null)}</View>;
}
/** The page after the last video. */
export function FlickEnd({ h, state, head, onAgain, onTop, onForYou }: { h: number; state: 'more' | 'failed' | 'end'; head: React.ReactNode; onAgain: () => void; onTop: () => void; /** only on the other tabs */ onForYou?: () => void }) {
  return <View style={{ width: '100%', height: h }}>
    {state === 'more' ? <FlickSays busy words={$t('app.components.FlickPages.more', 'More videos are coming…')} />
      : state === 'failed' ? <FlickSays alert words={$t('app.components.FlickPages.more_failed', 'More videos could not be loaded. Check your connection.')} acts={[[$t('app.components.UI.try_again', 'Try again'), onAgain]]} />
        : <FlickSays words={$t('app.components.FlickPages.all_seen', 'You have seen all the videos here.')} acts={[[$t('app.components.FlickPages.from_start', 'Start from the first one'), onTop], onForYou ? [$t('app.components.FlickPages.for_you', 'See videos for you'), onForYou] : null]} />}
    {head}</View>;
}
/** Nothing to show in this tab: why, and what to do next. */
export function FlickNone({ tab, state, onAgain, onForYou, onMake }: { tab: string; state: 'offline' | 'failed' | 'none'; onAgain: () => void; onForYou: () => void; onMake: () => void }) {
  if (state === 'offline') return <FlickSays alert words={$t('app.components.FlickPages.offline', 'You are offline. Videos show here when the connection is back.')} acts={[[$t('app.components.UI.try_again', 'Try again'), onAgain]]} />;
  if (state === 'failed') return <FlickSays alert words={$t('app.screens.Social.videos_failed', 'Videos could not be loaded. Check your connection.')} acts={[[$t('app.components.UI.try_again', 'Try again'), onAgain]]} />;
  const make: [string, () => void] = [$t('app.components.FlickPages.make', 'Make a video'), onMake], you: [string, () => void] = [$t('app.components.FlickPages.for_you', 'See videos for you'), onForYou];
  return tab === 'circle' ? <FlickSays words={$t('app.components.FlickPages.none_following', 'Videos from people you follow show here.')} acts={[you]} />
    : tab === 'friends' ? <FlickSays words={$t('app.components.FlickPages.none_friends', 'Videos your friends like show here.')} acts={[you]} />
      : <FlickSays words={$t('app.screens.Social.no_videos', 'No videos yet. Be the first to post one.')} acts={[make]} />;
}
const GREY = 'rgba(255,255,255,0.14)';
const s = liveSheet(() => StyleSheet.create({
  rail: { position: 'absolute', right: S.lg, bottom: 200, gap: S.lg }, dot: { width: 48, height: 48, borderRadius: 24, backgroundColor: GREY },
  info: { position: 'absolute', left: S.lg, right: 90, bottom: 130, gap: S.sm }, face: { width: 38, height: 38, borderRadius: 19, backgroundColor: GREY }, line: { height: 14, borderRadius: 7, backgroundColor: GREY },
  mid: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: S.xl, gap: S.md }, words: { color: '#fff', fontWeight: '700', fontSize: vfs(15), textAlign: 'center' },
}));

import React, { useCallback } from 'react';
import { useFocusEffect } from '@react-navigation/native';
import { tabAlias } from '../lib/tabs';
import { View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { makeKinds, startOf, MakeKind } from '../lib/simpleMake';
import { useSimple } from '../lib/simple';
import { snapOn } from '../lib/snapFirst';
import { S } from '../theme/tokens';
import { Header, Row, Screen } from '../components/UI';
import type { IconName } from '../components/Icon';
import { NewPost } from './Studio';

const K = 'app.screens.MakeStart.';
/** The + button. Simple LoopVib (features.simpleMode): Post, Story, Video, Live. OFF: the Make page as it was. */
export function MakeTab(p: any) {
  const simple = useSimple();
  const snap = useConfig(c => snapOn(c.cfg.features));      // camera first: one tap on + and the camera is there (features.snapFirst, OFF)
  if (snap) return <ToCamera {...p} />;
  return simple ? <MakeStart {...p} /> : <NewPost {...p} />;
}
/** The camera needs the whole screen, without the bar at the bottom: + opens it as a page of its own, and closing it leads back to where the person was. */
function ToCamera({ navigation, route }: any) {
  useFocusEffect(useCallback(() => { const params = { ...(route?.params ?? {}) }; navigation.setParams(Object.fromEntries(Object.keys(params).map(k => [k, undefined]))); if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate(tabAlias('Home')); (navigation.getParent() ?? navigation).navigate('NewPost', params); }, [navigation]));   // eslint-disable-line react-hooks/exhaustive-deps
  return <View style={{ flex: 1, backgroundColor: '#0E0B14' }} />;
}
export function MakeStart({ navigation }: any) {
  const kinds = makeKinds(useConfig(c => c.cfg.screens) as any);
  const all: Record<MakeKind, [IconName, string, string]> = {
    post: ['image', $t(K + 'post', 'Post'), $t(K + 'post_sub', 'Photos, videos or words on your profile')], story: ['clock', $t(K + 'story', 'Story'), $t(K + 'story_sub', 'Goes away by itself')],
    video: ['film', $t(K + 'video', 'Video'), $t(K + 'video_sub', 'Pick a video from your phone')], live: ['live', $t(K + 'live', 'Live'), $t(K + 'live_sub', 'Talk to people right now')],
  };
  return <Screen><Header title={$t(K + 'title', 'Create')} />
    <View style={{ gap: S.sm }}>{kinds.map(k => { const [icon, title, sub] = all[k]; const go = startOf(k);
      return <Row key={k} icon={icon} title={title} sub={sub} onPress={() => navigation.navigate(go.screen, go.params && { ...go.params })} />; })}</View>
  </Screen>;
}

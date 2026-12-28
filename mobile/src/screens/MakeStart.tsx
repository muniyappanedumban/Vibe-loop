import React, { useCallback, useEffect, useRef } from 'react';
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
/** Two visits closer together than this are one (the tab's first picture and its focus event come together). */
export const TO_CAMERA_GAP_MS = 400;
/** The camera needs the whole screen, without the bar at the bottom: + opens it as a page of its own, and closing it leads back to where the person was. */
function ToCamera({ navigation, route }: any) {
  // Owner's phone, 29 Dec: the second tap on + (and "Use" in the lens camera) left this empty page standing. Leaving this tab and opening the camera happen in
  // one step, so the tab was never told that it lost the screen, and a focus effect then takes the next visit for the same one. So it listens to every visit
  // itself, and reads what it was handed at that moment (not what it was handed the first time).
  const handed = useRef(route?.params); handed.current = route?.params; const last = useRef(0);
  const go = useCallback(() => { if (Date.now() - last.current < TO_CAMERA_GAP_MS || !navigation.isFocused()) return; last.current = Date.now();
    const params = { ...(handed.current ?? {}) }; navigation.setParams(Object.fromEntries(Object.keys(params).map(k => [k, undefined]))); if (navigation.canGoBack()) navigation.goBack(); else navigation.navigate(tabAlias('Home')); (navigation.getParent() ?? navigation).navigate('NewPost', params); }, [navigation]);
  useEffect(() => { go(); return navigation.addListener('focus', go); }, [navigation, go]);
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

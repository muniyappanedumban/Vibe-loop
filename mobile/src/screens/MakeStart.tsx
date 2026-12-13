import React from 'react';
import { View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { makeKinds, simpleOn, startOf, MakeKind } from '../lib/simpleMake';
import { S } from '../theme/tokens';
import { Header, Row, Screen } from '../components/UI';
import type { IconName } from '../components/Icon';
import { NewPost } from './Studio';

const K = 'app.screens.MakeStart.';
/** The + button. Simple LoopVib (features.simpleMode): Post, Story, Video, Live. OFF: the Make page as it was. */
export function MakeTab(p: any) {
  const simple = useConfig(c => simpleOn(c.cfg.features as any));
  return simple ? <MakeStart {...p} /> : <NewPost {...p} />;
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

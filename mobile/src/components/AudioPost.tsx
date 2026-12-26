// Feed pieces for sound (vlq #66):
//  - AudioPost: the player shown in a feed card for an audio Drop (kind "audio", mediaUrl = uploaded audio).
//  - SoundChip: "♪ title · artist" under any post that carries a sound; tapping opens the Sound Booth library so the
//    viewer can find and "use this sound". Both hide themselves when the admin switches the feature off.
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t } from '../lib/config';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, R } from '../theme/tokens';
import { Icon } from './Icon';
import { AudioPlayer } from './AudioPlayer';
import { useFeature } from '../lib/config';

export function AudioPost({ url, text, durationSec }: { url: string; text?: string; durationSec?: number | null }) {
  const on = useFeature('audioPosts');
  if (!on) return <View style={{ margin: 12, padding: vsp(14), borderRadius: R.md, backgroundColor: C.violetSoft }}><Text style={{ color: C.inkSoft }}>{$t("app.components.AudioPost.audio_drops_are_switched_off", "Audio Drops are switched off.")}</Text></View>;
  return (
    <View style={{ marginHorizontal: 12, marginTop: 10 }} accessibilityLabel={$t("app.components.AudioPost.audio_drop", "Audio Drop")}>
      <AudioPlayer url={url} title={text ? text.slice(0, 60) : 'Audio post'} sub={$t("app.components.AudioPost.audio_drop", "Audio Drop")} durationSec={durationSec ?? undefined} dark />
    </View>
  );
}

export function SoundChip({ sound, navigation }: { sound?: string | null; navigation: any }) {
  const on = useFeature('sounds');
  if (!sound || !on) return null;
  return (
    <Pressable hitSlop={{ top: 9, bottom: 9, left: 4, right: 4 }} onPress={() => navigation.navigate('Audio')} accessibilityRole="button" accessibilityLabel={`Sound: ${sound}. Open the sound library`}
      style={{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', marginHorizontal: 12, marginTop: 8, paddingHorizontal: vsp(10), paddingVertical: vsp(5), borderRadius: 999, backgroundColor: C.violetSoft }}>
      <Icon name="music" size={13} color={C.violet} />
      <Text numberOfLines={1} style={{ color: linkInk(), fontWeight: '700', fontSize: vfs(12), maxWidth: 240 }}>{sound}</Text>
    </Pressable>
  );
}

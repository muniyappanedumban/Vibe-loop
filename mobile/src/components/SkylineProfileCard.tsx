// R190 Skyline choice 1 "cover with left avatar" for a screen that has no ProfileHero (the Hush Me tab): the cover band, the avatar
// over its lower edge, name, handle and bio, a stats card and the two buttons. Only rendered while useSkyline() returns tokens.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { Avatar } from './UI';
import { SkylineButtons } from './SkylineButtons';
import type { useSkyline } from '../theme/skylineHooks';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;

export function SkylineProfileCard({ sky, frame, name, handle, bio, avatar, hue, stats, onAvatar, primary, onPrimary, secondary, onSecondary }: {
  sky: Sky; /** M14 the person's photo frame radius at size 76 (frameRadius); none = the Skyline shape */ frame?: number | null; name: string; handle: string; bio?: string; avatar?: string | null; hue?: number; stats: { label: string; value: string | number; onPress?: () => void }[];
  onAvatar?: () => void; primary?: string; onPrimary?: () => void; secondary?: string; onSecondary?: () => void;      // no stats and no primary: a preview (EditProfile)
}) {
  const c = sky.c;
  return (
    <View style={{ marginBottom: 12 }}>
      <LinearGradient colors={c.gradient as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ height: 120, borderRadius: 20 }} />
      <View style={{ paddingHorizontal: vsp(18), marginTop: -40, gap: 10 }}>
        <Pressable onPress={onAvatar} disabled={!onAvatar} accessibilityRole={onAvatar ? 'button' : undefined} accessibilityLabel={onAvatar ? 'Change photo' : undefined}
          style={{ alignSelf: 'flex-start', borderRadius: (frame ?? 24) + 4, borderWidth: 4, borderColor: 'white', backgroundColor: 'white' }}>{/* the preview's 4 px ring: white in every mode */}
          <Avatar name={name} hue={hue ?? 260} size={76} radius={frame ?? 24} uri={avatar ?? undefined} />
        </Pressable>
        <View>
          <Text accessibilityRole="header" style={{ fontFamily: sky.font.heading, fontSize: vfs(21), lineHeight: 31, fontWeight: '800', color: c.ink }} numberOfLines={2}>{name}</Text>
          <Text style={{ fontSize: vfs(13), color: c.inkSoft }} numberOfLines={1}>{handle}</Text>
          {bio ? <Text style={{ fontSize: vfs(13), color: c.ink, marginTop: 4 }} numberOfLines={3}>{bio}</Text> : null}
        </View>
        {stats.length ? <View style={[{ flexDirection: 'row', justifyContent: 'space-around', backgroundColor: c.surface, borderRadius: 20, padding: vsp(12) }, sky.mode === 'light' ? sky.shadow.card : { borderWidth: 1, borderColor: c.line }]}>
          {stats.map(x => <Pressable hitSlop={{ top: 3, bottom: 3, left: 4, right: 4 }} key={x.label} onPress={x.onPress} disabled={!x.onPress} accessibilityRole={x.onPress ? 'button' : undefined} accessibilityLabel={`${x.label}: ${x.value}`} style={{ alignItems: 'center' }}>
            <Text style={{ fontFamily: sky.font.heading, fontSize: vfs(17), fontWeight: '800', color: c.ink }}>{x.value}</Text>
            <Text style={{ fontSize: vfs(11), color: c.inkSoft }}>{x.label}</Text>
          </Pressable>)}
        </View> : null}
        {primary && onPrimary ? <View style={{ flexDirection: 'row' }}>{/* the buttons ask for 200 along the line; in a column that was 200 high: an empty gap under them */}<SkylineButtons sky={sky} primary={primary} onPrimary={onPrimary} secondary={secondary} onSecondary={onSecondary} /></View> : null}
      </View>
    </View>
  );
}

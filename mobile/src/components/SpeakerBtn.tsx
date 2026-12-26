// The one speaker of the app (owner, 22 and 26 Dec 2026). Every video with sound has it: the same icon pair, the same round look, 44 px to press, the spoken words "Mute" and
// "Unmute", and the choice stays for the next video (lib/sound). Nobody draws a second one: test/oneSpeaker.test.ts looks for it. A microphone in a call is something else (ChatIcon micOff).
import React from 'react';
import { Pressable, StyleProp, StyleSheet, View, ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { useFlickMuted } from '../lib/sound';
import { liveSheet } from '../theme/liveSheet';

/** What a press does; the screen reader says it. */
export const speakerWord = (muted: boolean) => muted ? $t('app.components.SpeakerBtn.unmute', 'Unmute') : $t('app.components.SpeakerBtn.mute', 'Mute');

export const SpeakerIcon = ({ muted, size = 20, color = '#fff' }: { muted: boolean; size?: number; color?: string }) =>
  <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"><Path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z" />{muted ? <Path d="m16 9.5 5 5m0-5-5 5" /> : <Path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11" />}</Svg>;

type Look = { /** where it stands */ style?: StyleProp<ViewStyle>; /** in the row of buttons under a player: as large as they are */ bar?: boolean; /** another ground for the circle */ disc?: StyleProp<ViewStyle>; /** the icon, when it has to move */ children?: React.ReactNode };
/** On a picture: a dark circle of 36 in a field of 44, so it is seen on any video and easy to hit. */
export function SpeakerBtn({ muted, onPress, style, bar, disc, children }: Look & { muted: boolean; onPress: () => void }) {
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={speakerWord(muted)} style={[x.hit, style]}><View style={[x.disc, bar && x.bar, disc]}>{children ?? <SpeakerIcon muted={muted} />}</View></Pressable>;
}
/** The same button, tied to the kept choice: for a page that lays its own touch area over the video (a story), where the clip's own button can't be reached. */
export function KeptSpeaker(p: Look) { const [muted, set] = useFlickMuted(); return <SpeakerBtn {...p} muted={muted} onPress={() => set(!muted)} />; }

const x = liveSheet(() => StyleSheet.create({
  hit: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
  disc: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.55)' },
  bar: { width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(255,255,255,0.16)' },
}));

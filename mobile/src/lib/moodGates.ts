// The switches of the LoopVib mood set (chatMoodSet, chatSendFx, chatRoomMood, and chatMagicWords under chatSendFx) and the admin's gates (config.chatMoodSet), as hooks. All OFF: missing (older server) = off.
// A switch is on for a place only when its side is on too: hush (chats), glow (comments), and web as well inside the web app.
import { useMemo } from 'react';
import { Platform } from 'react-native';
import { useConfig } from './config';
import { cleanGates, type MoodGates } from './moodSet';
import { setMoodBox } from './mojiText';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';

/** The person's own switch for the mood set (Hush settings > Chats, "Mood emoji"): on unless turned off, kept on this phone. Off: the picker's
 *  mood tabs, big mood emoji and mood reactions go; what others wrote still shows as plain emoji (lib/moodBox follows the admin only). */
type MoodMine = { show: boolean; setShow: (on: boolean) => void };
export const useMoodMine = create<MoodMine>()(persist(set => ({ show: true, setShow: on => set({ show: on }) }), { name: 'vibeloop-mood-mine', storage: createJSONStorage(() => AsyncStorage) }));

// Text boxes show mood tokens as their normal emoji (never the code) only while the mood set is on (lib/moodBox through lib/mojiText).
const boxSync = (s: { cfg: unknown }) => setMoodBox((s.cfg as any)?.features?.chatMoodSet === true);
boxSync(useConfig.getState()); useConfig.subscribe(boxSync);

export type MoodSide = 'hush' | 'glow';
const sideOn = (g: MoodGates, side: MoodSide) => g.sides[side] && (Platform.OS !== 'web' || g.sides.web);
/** The admin's gates, read once per config change. */
export function useMoodGates(): MoodGates {
  const raw = useConfig(s => (s.cfg as any)?.chatMoodSet);
  return useMemo(() => cleanGates(raw), [raw]);
}
const useOn = (key: 'chatMoodSet' | 'chatSendFx' | 'chatRoomMood' | 'chatMagicWords', side: MoodSide) => {
  const on = useConfig(s => (s.cfg as any)?.features?.[key] === true); const g = useMoodGates();
  return on && sideOn(g, side);
};
/** Mood emoji drawn in text, big emoji, the picker's three tabs, mood reactions. */
export const useMoodSetOn = (side: MoodSide = 'hush') => { const on = useOn('chatMoodSet', side); const mine = useMoodMine(x => x.show); return on && mine; };
/** The send effects (37, each also switched on one by one in the gates). */
export const useSendFxOn = (side: MoodSide = 'hush') => useOn('chatSendFx', side);
/** Magic words play an effect full screen (child of chatSendFx; the server closes it with its parent, and per person). */
export const useMagicOn = (side: MoodSide = 'hush') => { const fx = useOn('chatSendFx', side); const m = useOn('chatMagicWords', side); return fx && m; };
/** A chat mood recolours the chat (my view). */
export const useRoomMoodOn = () => useOn('chatRoomMood', 'hush');

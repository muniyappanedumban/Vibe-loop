// The sound the user chose with "Use this sound" (Audio Studio / sound page). The post composer reads it and sends
// `sound: pick.id` ("snd_…") with the new post; the server links it and counts the use. Cleared after posting.
import { create } from 'zustand';
import { onLeave } from '../lib/accountScope';

export type PickedSound = { id: string; title: string; artist: string; url: string; durationSec: number };
export const useSoundPick = create<{ pick: PickedSound | null; set: (s: PickedSound | null) => void }>(set => ({
  pick: null, set: s => set({ pick: s }),
}));
onLeave(() => useSoundPick.setState({ pick: null }));

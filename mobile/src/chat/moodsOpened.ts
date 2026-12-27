// Which Moods I have opened, kept on this phone only (owner 27 Dec: New and Seen in the Moods list). The server tells it too ("seen"), but it has
// no line for a person who does not tell others what they viewed, and it is asked again only now and then: with this the row moves to Seen at once,
// also without a connection. One list for each account on the phone; a Mood that has ended is forgotten. Nothing here is sent anywhere.
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { stillOpen, type Opened } from './inbox';

export const useMoodsOpened = create<{ ids: Opened; open: (me: string | null | undefined, id: string, until: number) => void }>()(persist(set => ({ ids: {},
  open: (me, id, until) => { if (me && id) set(s => (s.ids[`${me}:${id}`] ? s : { ids: { ...stillOpen(s.ids, Date.now()), [`${me}:${id}`]: until || Date.now() + 172800000 } })); } }),
  { name: 'vibeloop-moods-opened', storage: createJSONStorage(() => AsyncStorage) }));

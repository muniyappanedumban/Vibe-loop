// Who may be put into what one makes (features.avatarUse, OFF): one answer for each place, kept for the open account and asked again after a change.
import { useEffect } from 'react';
import { create } from 'zustand';
import { onLeave, same, scope } from './accountScope';
import { call, online } from './api';
import { t as $t, useSwitch } from './config';
import type { People, Place } from './people';
type Got = { d?: People; no?: string };
const useGot = create<{ by: Partial<Record<Place, Got>> }>(() => ({ by: {} })); const busy = new Set<Place>();
export async function askPeople(place: Place): Promise<void> {
  if (busy.has(place) || !online()) return; busy.add(place); const who = scope(); let got: Got;
  try { got = { d: await call<People>('GET', `/me/avatar/people?place=${place}`) }; } catch (e: any) { got = { no: e?.message || $t('app.lib.usePeople.no', 'Not here right now. Try again.') }; } finally { busy.delete(place); }
  if (same(who)) useGot.setState(s => ({ by: { ...s.by, [place]: got.d ? got : { ...s.by[place], ...got } } }));
}
/** The own pictures were made, or the avatar was changed: every open place asks again. */
export const peopleChanged = () => { for (const p of Object.keys(useGot.getState().by) as Place[]) void askPeople(p); };
export function usePeople(place: Place, wanted = true): { on: boolean; people: People | null; no: string | null } {
  const on = useSwitch('avatarUse') && wanted, g = useGot(s => s.by[place]), waits = !!g?.d?.mine?.waiting;
  useEffect(() => { if (on) void askPeople(place); }, [on, place]);
  useEffect(() => { if (!on || !waits) return; const i = setInterval(() => void askPeople(place), 6000); return () => clearInterval(i); }, [on, waits, place]);      // the four pictures are still being checked
  return { on, people: on ? g?.d ?? null : null, no: on ? g?.no ?? null : null };
}
onLeave(() => useGot.setState({ by: {} }));

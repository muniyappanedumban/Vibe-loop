// Sharing with chosen people (owner, 13 Dec): pure rules, no imports (test/chosen.test.ts). Server: backend/app/chosen_posts.py. All switches OFF.
export type Person = { id: string; name: string; handle?: string; hue?: number };
export type Chosen = { mode: 'only' | 'except'; people: Person[] };
export const NOBODY: Chosen = { mode: 'only', people: [] };
/** May this kind be shared with chosen people? A Blink follows the Blink switch, a video its own, the rest the Drop switch. */
export const chosenOn = (f: Record<string, unknown> | null | undefined, kind: 'blink' | 'video' | 'drop') => f?.[kind === 'blink' ? 'blinkChoose' : kind === 'video' ? 'chosenFlicks' : 'chosenPosts'] === true;
/** What a Drop says: nothing unless "chosen" is what was picked. */
export const chosenBody = (audience: string, c: Chosen): { chosen?: { mode: string; ids: string[] } } => (audience === 'chosen' ? { chosen: { mode: c.mode, ids: c.people.map(p => p.id) } } : {});
/** Why it can't be sent yet, or null. It is never sent to more people instead. */
export const chosenStop = (audience: string, c: Chosen, on: boolean): string | null => (audience !== 'chosen' ? null : !on ? 'Sharing with chosen people is switched off. Choose who sees it again.' : c.people.length ? null : 'Pick at least one person');
export const toggled = (c: Chosen, p: Person): Chosen => ({ ...c, people: c.people.some(x => x.id === p.id) ? c.people.filter(x => x.id !== p.id) : [...c.people, { id: p.id, name: p.name, handle: p.handle, hue: p.hue }] });
/** A draft's list as it can be used: anything odd is nobody, never everybody. */
export function chosenFrom(v: any): Chosen {
  const people = Array.isArray(v?.people) ? v.people.filter((p: any) => p && typeof p.id === 'string' && typeof p.name === 'string') : [];
  return { mode: v?.mode === 'except' ? 'except' : 'only', people };
}
/** Digits typed instead of a name: a phone number to look up. */
export const asNumber = (q: string): string | null => (/^[+\d][\d\s()-]{8,}$/.test(q.trim()) ? q.trim() : null);

// Who can be offered on the Glow share page without a Glow chat yet. Pure, tested.
type Conv = { id: string; group: boolean; module?: string; members: { id: string }[] };
/** My friends, then people I follow, each once, minus blocked ones, minus those already listed as a Glow chat, minus anyone whose chat is locked or hidden (listing them would give it away). */
export function peopleToShare(following: string[], blocked: string[], convs: Conv[], shown: (id: string) => boolean, friends: string[] = []): string[] {
  const dm = new Map(convs.filter(c => !c.group && c.members[0]).map(c => [c.members[0].id, c]));
  return [...new Set([...friends, ...following])].filter(u => !blocked.includes(u)).filter(u => { const c = dm.get(u); return !c || (c.module !== 'glow' && shown(c.id)); });
}

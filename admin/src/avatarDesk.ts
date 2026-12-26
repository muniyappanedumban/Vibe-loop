// The Avatars card on Studio Tools (pages/AvatarDesk.tsx): its types, words and checks. Pure, so it can be tested. Server: look_checks.py, people3d.py, rights.py.
export type Check = { key: string; ok: boolean; says: string; todo?: string };
export type Person = { id: string; person: string; age: number; says: string; status: string | null; version: number | null; pictures: number; checked: string | null; fromWorkshop: boolean; rows: Check[] };
export type Part = { n: number; group: string; name: string; line: string; key: string; file: string; now: 'built' | 'program' | 'later'; page: string };
export type Board = { days: { day: string; kinds: Record<string, Record<string, [number, number]>> }[]; festivals: { all: number; looked: number; toMend: { id: string; name: string; rows: Check[] }[] } | null; people: Person[]; own: { good: number; fair: number; weak: number } | null;
  rule: string; written: boolean; enforced: boolean; records: { id: string; type: string; title: string; licence: string; note: string; files: number }[]; parts: Part[] };
export type Job = { id: string; status: string; progress: number | null; at: number; sec: number | null; files: { name: string; bytes: number }[] | null; checks: Check[] | null; look: string | null; why: string | null; by: string; error: string | null; log: string | null; do: 'test' | 'make'; person: string; as: string[]; poses: string[]; move: string };
export type Took = { what: string; n: number; min: number; failed: number };
export type Shop = { on: boolean; installed: boolean; registered: boolean; ready: boolean; test: { ok: boolean; at: number; sec?: number; device: string; why?: string } | null; rules: Record<string, number | boolean | string>; limits: Record<string, [number, number]>; diskLeftGb: number; memoryGb: number | null; room: { bytes: number; files: number; freeGb: number };
  today: number; waits: string | null; kinds: string[]; poses: string[]; moves: string[]; people: { id: string; says: string; here: boolean }[]; jobs: Job[]; took: Took[] };

export const VALUES: [string, string][] = [['people3dPerDay', 'People drawn a day, at most'], ['people3dMaxMin', 'Minutes one drawing may take'], ['people3dMemoryGb', 'Free memory it needs before it starts, GB'], ['people3dSamples', 'How fine a picture is (more takes longer)'], ['people3dSide', 'Longest side of a picture, points'], ['people3dMostMb', 'Files of one drawing, MB at most']];
export const WAITS: Record<string, string> = { stopped: 'All work of the Studio is stopped by staff.', off: 'It is switched off. What waits stays in its place.', missing: 'The program is not on this server.', space: 'Work waits: too little free space.', memory: 'Work waits: too little free memory. This server may be too small for it.', night: 'Work waits for the night, 1 to 5 in India.' };
export const RIGHTS: Record<string, [string, string]> = { APPROVED: ['Rights approved', 'mint'], PENDING_REVIEW: ['Rights wait for a reviewer', 'amber'], REJECTED: ['Rights rejected', 'red'], SUSPENDED: ['Rights suspended', 'red'], RETIRED: ['Retired', 'gray'] };
export const rightsOf = (s: string | null): [string, string] => (s ? RIGHTS[s] : undefined) ?? ['No rights record yet', 'amber'];
export const NOW: Record<Part['now'], [string, string]> = { built: ['Built', 'mint'], program: ['Needs the program', 'amber'], later: ['Not in this version', 'gray'] };
export const jobState = (j: Pick<Job, 'status' | 'look'>): [string, string] => j.status === 'done' ? (j.look === 'ok' ? ['Good', 'mint'] : j.look === 'mend' ? ['Needs mending', 'red'] : ['Needs a person’s eye', 'amber']) : j.status === 'queued' ? ['Waiting', 'amber'] : j.status === 'running' ? ['Being drawn', 'violet'] : j.status === 'cancelled' ? ['Stopped', 'gray'] : ['Did not work', 'red'];
/** What stands between here and a working workshop, in order; null: nothing. */
export const nextStep = (s: Pick<Shop, 'installed' | 'registered' | 'ready' | 'on'>): string | null => !s.registered ? 'Not installed. The owner puts the program on the server (deploy/rji-engines/README.md), then its two paths go here.' : !s.installed ? 'The two paths are saved, but the program or its list is not there.' : !s.ready ? 'Make the test picture and look at it. Before that the switch can’t go on.' : !s.on ? 'Ready. It can be switched on.' : null;
/** A typed value: the number, or what is wrong with it. */
export function valueOf(name: string, text: string, [lo, hi]: [number, number]): { v?: number; bad?: string } { const n = Number(text); return text.trim() && Number.isInteger(n) && n >= lo && n <= hi ? { v: n } : { bad: `${name}: ${lo} to ${hi}` }; }
export const size = (b: number) => b < 1048576 ? `${Math.max(b ? 1 : 0, Math.round(b / 1024))} KB` : `${(b / 1048576).toFixed(1)} MB`;
const KIND: Record<string, string> = { film: 'Films', workshop: '3D people' };
/** The days added up: for each kind and check, how often it was fine and how often somebody should look. */
export function sums(days: Board['days']): { kind: string; key: string; fine: number; look: number }[] {
  const m = new Map<string, { kind: string; key: string; fine: number; look: number }>();
  for (const d of days) for (const [k, x] of Object.entries(d.kinds)) for (const [key, [fine, look]] of Object.entries(x)) { const r = m.get(k + key) ?? { kind: KIND[k] ?? k, key, fine: 0, look: 0 }; r.fine += fine; r.look += look; m.set(k + key, r); }
  return [...m.values()].sort((a, b) => b.look - a.look || a.key.localeCompare(b.key));
}
/** The kinds of a rights record, as in rights.TYPES. */
export const KINDS: [string, string][] = [['sound', 'Sound or song'], ['preset', 'Photo or video look'], ['sticker', 'Sticker'], ['font', 'Font'], ['image', 'Picture'], ['video', 'Video'], ['model3d', '3D shape'], ['texture', 'Surface picture'], ['movement', 'Movement'], ['avatar', 'Avatar person'], ['other', 'Something else']];

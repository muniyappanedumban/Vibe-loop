// Launch control: the words and the picking, apart from the page so they can be tested.
export type LaunchState = 'on' | 'ready' | 'needs' | 'no';
export type LaunchRow = { id: string; name: string; line: string | null; module: string; state: LaunchState; why: string; proof: string | null; by?: string | null; at?: number | null; alone: boolean };
export const LAUNCH_TABS: [string, string][] = [['all', 'All'], ['ready', 'Ready'], ['needs', 'Needs something'], ['no', 'Not yet'], ['on', 'On']];
export const LAUNCH_WORD: Record<LaunchState, [string, string]> = { on: ['On', 'mint'], ready: ['Ready', 'mint'], needs: ['Needs something', 'amber'], no: ['Not yet', 'rose'] };
export const pickLaunch = (items: LaunchRow[], tab: string, find: string) => { const q = find.trim().toLowerCase();
  return items.filter(r => (tab === 'all' || r.state === tab) && (!q || `${r.name} ${r.id} ${r.line ?? ''} ${r.why}`.toLowerCase().includes(q))); };
/** What stops a proof from being saved, or null. The server checks the same. */
export const proofProblem = (state: string, words: string, reason: string) => state === 'ready' && words.trim().length < 15 ? 'Write what was tested, by whom and the result.'
  : (state === 'needs' || state === 'no') && words.trim().length < 5 ? 'Write what is missing.' : reason.trim().length < 5 ? "Write a reason (5 letters or more)." : null;

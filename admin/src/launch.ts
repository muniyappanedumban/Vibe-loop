// Launch control: the words and the picking, apart from the page so they can be tested.
export type LaunchState = 'on' | 'ready' | 'needs' | 'no';
export type LaunchMark = 'verified' | 'modified' | 'new' | 'pending';
export type LaunchRow = { id: string; name: string; line: string | null; module: string; state: LaunchState; why: string; proof: string | null; by?: string | null; at?: number | null; alone: boolean; mark: LaunchMark; built?: string | null; /** it would not work now, also when pressed: what is missing */ blocks?: string | null; /** the page where that is put right */ page?: string | null };
export const LAUNCH_TABS: [string, string][] = [['all', 'All'], ['ready', 'Ready'], ['needs', 'Needs something'], ['no', 'Not yet'], ['on', 'On']];
export const LAUNCH_WORD: Record<LaunchState, [string, string]> = { on: ['On', 'mint'], ready: ['Ready', 'mint'], needs: ['Needs something', 'amber'], no: ['Not yet', 'rose'] };
/** The completion report: a mark stands only on a recorded proof. */
export const MARKS: [LaunchMark, string][] = [['verified', 'Existing and verified'], ['modified', 'Modified and tested'], ['new', 'Newly developed and tested'], ['pending', 'Pending']];
export const pickLaunch = (items: LaunchRow[], tab: string, find: string, mark = 'all') => { const q = find.trim().toLowerCase();
  return items.filter(r => (tab === 'all' || r.state === tab) && (mark === 'all' || r.mark === mark) && (!q || `${r.name} ${r.id} ${r.line ?? ''} ${r.why}`.toLowerCase().includes(q))); };
/** What stops a proof from being saved, or null. The server checks the same. */
export const proofProblem = (state: string, words: string, reason: string) => state === 'ready' && words.trim().length < 15 ? 'Write what was tested, by whom and the result.'
  : (state === 'needs' || state === 'no') && words.trim().length < 5 ? 'Write what is missing.' : reason.trim().length < 5 ? "Write a reason (5 letters or more)." : null;
/** What stands in the box when somebody opens a row: their own words first, else what the builders can show, for the person to check and change. */
export const firstWords = (r: Pick<LaunchRow, 'proof' | 'built'>) => r.proof ?? (r.built ?? '').slice(0, 300);

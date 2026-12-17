/* Special accounts of the business's owner on the Ads Manager website (backend/app/special_accounts.py; features.specialAccounts, OFF). Reading, and a door to the app's own page: answering,
   papers and leaving are done there, where the person is signed in as themselves. */
import { api } from './api';
import { useLoad } from './ui';
type Edition = { id: string; number: string; levelName: string; state: string; start: number; end: number; brands: string[]; contact: string | null };
export const WORD: Record<string, string> = { invited: 'You are invited', asked: 'We are looking at it', proof: 'Something is missing', soon: 'Starts soon', paused: 'Paused', on: 'On' };
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' });
export function SpecialCard() {
  const r = useLoad(() => api<{ items: Edition[] }>('/me/special').catch(() => null), []); const xs = (r.data?.items ?? []).filter(x => WORD[x.state]);
  if (!xs.length) return null;
  return <div className="card" data-special><h2>Special accounts</h2>{xs.map(x => <div key={x.id}><p><b>{x.levelName}</b> · {WORD[x.state]}{x.end ? <span className="muted"> · {day(x.start)} to {day(x.end)}</span> : null}</p>
    <p className="muted small">{x.number}{x.brands.length ? ` · for ${x.brands.join(', ')}` : ''}{x.contact ? ` · your contact person: ${x.contact}` : ''}</p></div>)}
    <p className="muted small">To answer, send papers or leave: open Special accounts in the LoopVib app.</p></div>;
}

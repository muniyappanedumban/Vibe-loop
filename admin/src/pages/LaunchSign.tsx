/* One sign for every switch: may it be turned on, and if not, what is missing. The answer is Launch control's (GET /admin/launch);
   nothing is stored or decided here. If it cannot be read, no sign is drawn: never a guess. */
import { useApi } from '../api';
import { KIT } from '../App';
import { LAUNCH_WORD, type LaunchRow } from '../launch';

export type Signs = Record<string, LaunchRow>;
export function useLaunchSigns(): { signs: Signs; reload: () => void } {
  const r = useApi<{ items: LaunchRow[] }>('/admin/launch');
  return { signs: Object.fromEntries((r.data?.items ?? []).map(i => [i.id, i])), reload: r.reload };
}
/** On is already said by the switch itself, so a part that is on gets no second sign. */
export function LaunchSign({ row }: { row?: LaunchRow }) {
  if (!row || row.state === 'on') return null;
  const { Pill } = KIT; const [word, tone] = LAUNCH_WORD[row.state];
  return <span title={row.why}><Pill tone={tone as never}>{word}</Pill></span>;
}

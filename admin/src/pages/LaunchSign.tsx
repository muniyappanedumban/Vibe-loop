/* One sign, only on a switch that would not work now, with the button to what is missing. A switch that works when it is pressed has no sign (owner, 27 Dec). The answer is Launch control's (GET /admin/launch);
   nothing is stored or decided here. If it cannot be read, no sign is drawn: never a guess. */
import { useApi } from '../api';
import { KIT } from '../App';
import { LAUNCH_WORD, type LaunchRow } from '../launch';

export type Signs = Record<string, LaunchRow>;
export function useLaunchSigns(): { signs: Signs; reload: () => void } {
  const r = useApi<{ items: LaunchRow[] }>('/admin/launch');
  return { signs: Object.fromEntries((r.data?.items ?? []).map(i => [i.id, i])), reload: r.reload };
}
export function LaunchSign({ row }: { row?: LaunchRow }) {
  if (!row?.blocks) return null;
  const { Pill } = KIT; const [word, tone] = LAUNCH_WORD[row.state === 'no' ? 'no' : 'needs'];
  return <a className="link" title={row.blocks} href={`#/${row.page ?? `launch?q=${encodeURIComponent(row.id)}`}`}><Pill tone={tone as never}>{word}</Pill></a>;
}

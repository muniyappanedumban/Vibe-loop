// Only what the person picked is sent: an unpicked time or "view once" is left to the server's current admin settings, so a
// stale app default can never be refused (e.g. 10 s when the admin maximum is lower and /moments/config has not loaded).
export type Replay = 'once' | 'one' | 'many';
export function snapOptions(snapsOn: boolean, showSec: number | null, replay: Replay): { showSec?: number; replay?: Replay } {
  return snapsOn ? { ...(showSec != null ? { showSec } : {}), ...(replay !== 'once' ? { replay } : {}) } : {};
}

// The end of a list that comes with the app's own sync (/bootstrap: Loops, notifications): nothing yet, still on its way, or it could not be read (Try again).
import React, { useState } from 'react';
import { online, useSession } from '../lib/api';
import { refresh } from '../lib/sync';
import { LoadState } from './UI';

export function SyncEmpty({ empty, mark, action, onAction }: { empty: string; mark?: string; action?: string; onAction?: () => void }) {
  const at = useSession(s => s.lastSync), no = useSession(s => s.error); const [busy, setBusy] = useState(false); const on = online();
  const again = () => { setBusy(true); refresh().finally(() => setBusy(false)); }; const wait = on && (busy || (!no && !at));
  return <LoadState loading={wait} err={on && !wait ? no : null} onRetry={again} empty={on && no ? null : empty} mark={mark} action={action} onAction={onAction} />;
}

// RAJI waits while somebody is on a call (raji-now-or-later, OFF). Only what cannot wait comes through: safety, and a reminder at its time. The rest is told in one line
// when the call is over. Nothing is lost: every notice stands in the list as always.
import { t as $t } from '../../lib/config';
import { flash } from '../../lib/flash';
import { inCall, onCallsOver, openRoute } from '../../lib/guard';
import { mayWait } from '../lib/core';
import { handyOn } from '../store';

const K = 'app.handy.live.'; let held = 0, listens = false;
const over = () => { const n = held; held = 0; if (n) flash(n === 1 ? $t(K + 'waited_one', 'One thing from RAJI waited while you talked') : $t(K + 'waited', '{n} things from RAJI waited while you talked').replace('{n}', String(n)), 'ok', () => openRoute('Notifications'), $t(K + 'show', 'Show')); };
/** A notice comes while the app is open: may it stay silent for now? */
export function waitsForCall(data: any): boolean {
  if (data?.kind !== 'rji' || !inCall() || !mayWait(String(data.route ?? ''), 'On a call') || !handyOn('raji-now-or-later')) return false;
  held++; if (!listens) { listens = true; onCallsOver(over); } return true;      // one listener for the app's life
}

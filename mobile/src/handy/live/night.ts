// A hot post, late at night: it can wait a little (feed-night-hold, OFF). The person decides; waiting uses the ordinary "schedule" of a post, so it can still be changed, sent or taken away.
import { t as $t } from '../../lib/config';
import { showDialog } from '../../lib/dialog';
import { nightWait } from '../lib/core';
import { handyNum, handyOn } from '../store';

/** null = keep it here, 0 = send it now, else the time at which it goes out by itself. */
export async function nightHold(text: string, mayWait: boolean): Promise<number | null> {
  const min = nightWait(text, new Date().getHours()); if (!min || !handyOn('feed-night-hold')) return 0; const w = Math.min(min, handyNum('feed-night-hold', 30)), n = String(w);
  const a = await showDialog<string>({ title: $t('app.handy.live.night', 'Send this tonight?'), message: $t('app.handy.live.night_words', 'It is late and the words sound angry. Many people are glad when such a post waits a little.'), cancelValue: 'keep',
    buttons: [{ text: $t('app.handy.live.night_now', 'Send now'), kind: 'secondary', value: 'now' }, ...(mayWait ? [{ text: $t('app.handy.live.night_wait', 'Send in {n} minutes').replace('{n}', n), kind: 'primary' as const, value: 'wait' }] : []), { text: $t('app.handy.live.night_keep', 'Change it first'), kind: mayWait ? 'secondary' : 'primary', value: 'keep' }] });
  return a === 'now' ? 0 : a === 'wait' ? Date.now() + Math.max(2, w) * 60_000 : null;
}

// A press that failed while its screen said nothing: say it (lib/pressFault). Until 26 Dec it was swallowed in the shared buttons and the button looked dead.
// Used by Btn (components/UI.tsx) and CBtn (chat/ui.tsx).
import { t as $t } from './config';
import { notify } from './dialog';
import { pressFault } from './pressFault';

export function tellPress(e: any) {
  const f = pressFault(e, $t('app.shop.failed', 'That didn’t work. Try again.'));
  if (f.report) (require('./crash') as typeof import('./crash')).report(e);
  if (f.say) void notify(f.say);
}

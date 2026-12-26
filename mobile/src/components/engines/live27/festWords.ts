// Live engines: the festival scene. The words of its page, in this phone's language; the greeting comes from the server, checked.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.fest.';
export const festWords = (): LiveWords => ({
  label: { festivalDrawSpeed: $t(K + 'speed', 'How fast it is drawn'), festivalNameOn: $t(K + 'name', 'My name on it') },
  typed: {}, drawn: {},
});

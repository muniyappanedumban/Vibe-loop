// Puts lib/openPlain in front of every Linking.openURL of the app. Imported once from index.ts, before the app loads.
import { Linking } from 'react-native';
import { openPlain, type Kind } from './openPlain';
import { notify } from './dialog';

const say = (k: Kind): string => {
  const { t: $t } = require('./config') as typeof import('./config');      // when it is needed: the words follow the person's language
  return k === 'upi' ? $t('app.lib.openWords.upi', 'No UPI app on this phone opened. Install one, or pay another way.')
    : k === 'phone' ? $t('app.lib.openWords.phone', 'This phone could not open its calling or message app.')
    : k === 'mail' ? $t('app.lib.openWords.mail', 'No e-mail app is set up on this phone.')
    : $t('app.lib.openWords.link', 'This link could not be opened on this phone.');
};
const real = Linking.openURL.bind(Linking);
Linking.openURL = openPlain(real, say, s => { void notify(s); });

import { Linking } from 'react-native';
import { confirm } from './dialog';
import { t as $t } from './config';

/** The phone doesn't ask a second time: say where it can be turned on, with a button that goes there. */
export async function offInSettings(what: 'camera' | 'mic' | 'push'): Promise<void> {
  const yes = await confirm({ title: what === 'push' ? $t('app.lib.permission.push', 'Notifications are off for LoopVib') : what === 'camera' ? $t('app.lib.permission.camera', 'The camera is off for LoopVib') : $t('app.lib.permission.mic', 'The microphone is off for LoopVib'),
    message: $t('app.lib.permission.how', 'You can turn it on in your phone’s settings. Everything else works without it.'), ok: $t('app.lib.permission.open', 'Open settings'), cancel: $t('app.lib.comfortSync.not_now', 'Not now') });
  if (yes) Linking.openSettings().catch(() => {});
}

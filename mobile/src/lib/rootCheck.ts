// L1528 rooted / jailbroken phone check (expo-device, owner OK 12 Dec). features.rootedWarning OFF. A warning only: nothing is blocked,
// nothing is sent to the server. Once after start (warnOnce), and always in Login & security. Web and a build without the package answer "unknown" (null).
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Alert, Platform } from 'react-native';
import { t as $t } from './config';

export async function rootedNow(): Promise<boolean | null> {
  if (Platform.OS === 'web') return null;
  try { const D = require('expo-device'); return typeof D.isRootedExperimentalAsync === 'function' ? !!(await D.isRootedExperimentalAsync()) : null; }
  catch { return null; }
}

const TOLD = 'vl_rooted_told_v1';
/** One warning per install, with one button that closes it. The app goes on as before, whatever the answer. */
export async function warnOnce(): Promise<void> {
  try {
    if (Platform.OS === 'web' || (await AsyncStorage.getItem(TOLD)) || !(await rootedNow())) return;
    await AsyncStorage.setItem(TOLD, '1');
    Alert.alert($t('app.screens.Security.rooted_title', 'This phone looks rooted or jailbroken'), $t('app.lib.rootCheck.body', 'Other apps on it can read more than usual. LoopVib works as before. Keep two-factor sign-in on and avoid unknown apps.'), [{ text: $t('app.lib.rootCheck.ok', 'OK') }]);
  } catch { /* a phone that can't answer: no warning */ }
}

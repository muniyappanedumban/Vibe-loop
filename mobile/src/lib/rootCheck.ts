// L1528 rooted / jailbroken phone check (expo-device, owner OK 12 Dec). features.rootedWarning OFF. A warning only: nothing is blocked,
// nothing is sent to the server. Web and a build without the package answer "unknown" (null).
import { Platform } from 'react-native';

export async function rootedNow(): Promise<boolean | null> {
  if (Platform.OS === 'web') return null;
  try { const D = require('expo-device'); return typeof D.isRootedExperimentalAsync === 'function' ? !!(await D.isRootedExperimentalAsync()) : null; }
  catch { return null; }
}

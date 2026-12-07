import { Platform } from 'react-native';
import * as LocalAuthentication from 'expo-local-authentication';
import type { Phone } from './askPerson';
export const thisPhone: Phone = { web: Platform.OS === 'web', level: () => LocalAuthentication.getEnrolledLevelAsync(), ask: promptMessage => LocalAuthentication.authenticateAsync({ promptMessage }) };

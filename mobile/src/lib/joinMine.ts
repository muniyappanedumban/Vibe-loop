// The payment page this phone opened for the joining fee, per account: lets the app say "Welcome" once when the server has the payment.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { call, useSession } from './api';
import { joinOn, type Join } from './joinFee';
import { useConfig } from './config';
const key = () => `vl-join:${useSession.getState().activeId ?? ''}`;
export const joinMine = (): Promise<string | null> => AsyncStorage.getItem(key()).catch(() => null);
export const keepJoinMine = (orderId: string | null): Promise<void> => (orderId ? AsyncStorage.setItem(key(), orderId) : AsyncStorage.removeItem(key())).catch(() => {});
export const readJoin = () => call<Join>('GET', '/me/join');
/** After sign-up and at the start of the app: does this account have to see the step (to pay, or the welcome after a payment made before the app was closed)? */
export async function joinWaits(signedUpNow = false): Promise<boolean> {
  const mine = await joinMine(); if (!mine && !(signedUpNow && joinOn(useConfig.getState().cfg.features as any))) return false;
  const j = await readJoin().catch(() => null); if (!j) return false;
  if (j.state === 'open' && j.paid?.orderId !== mine) void keepJoinMine(null);
  return j.state === 'wait' || (j.state === 'open' && !!mine && j.paid?.orderId === mine);
}

// Is there set-up left for this person? Asked when Home opens, so the card on the profile stands there from the first picture
// instead of pushing the page down when the answer comes. In memory only, per account.
import { create } from 'zustand';
import { call, online, useSession } from './api';
import { feature } from './config';
import { leftOf, type Got, type SetupLeft } from './setupRule';

export const useSetupLeft = create<{ left: SetupLeft | null }>(() => ({ left: null }));
export async function askSetup(): Promise<void> {
  const id = useSession.getState().activeId; if (!id || !online() || feature('onboardingV2') !== true) return;
  try { const r = await call<Got>('GET', '/onboarding'); if (useSession.getState().activeId === id) useSetupLeft.setState({ left: leftOf(id, r) }); } catch { /* asked again next time */ }
}

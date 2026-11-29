import { call, useSession } from './api';
import { useSocial } from '../store/useSocial';
import { useChat } from '../chat/useChat';
import type { PrivateDeps } from './privateAccount';

/** Both screens and both local copies show the same answer: an old copy saying "on" would switch it on again with the next settings save. */
export const privateDeps: PrivateDeps = {
  call, account: () => useSession.getState().activeId,
  show: (on, profile) => { useSocial.setState(s => ({ privacy: { ...s.privacy, privateAccount: on } })); useChat.setState(s => ({ profile: s.profile ? { ...s.profile, ...profile } : profile })); },
};

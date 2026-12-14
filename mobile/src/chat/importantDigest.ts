// Curated 034: one reminder a day when unread Hush messages may need an answer. Worked out on this phone when the app is left, from messages already on it;
// the reminder says nothing about them, and nothing is sent. Admin switch features.importantDigest (OFF) and the person's own choice (off).
import { permitted } from '../lib/pushTry';
import { AppState, Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { onForgetAccount, useSession } from '../lib/api';
import { onLeave, same, scope } from '../lib/accountScope';
import { t as $t, useConfig } from '../lib/config';
import { ownToken } from '../lib/push';
import { mark } from '../lib/pushOpen';
import { shownChat } from '../lib/vaultRules';
import { useSocial } from '../store/useSocial';
import { anyImportant, brief, digestOffered, nextAt } from './catchUpRules';
import { useCatchUp } from './catchUpStore';
import { useChat } from './useChat';
import { vaultNow } from './vault';

const ID = 'vl.importantDigest';
let turn = 0;   // a reminder that is being set while the app comes back is taken away again
const cancel = async () => { turn++; if (Platform.OS !== 'web') await Notifications.cancelScheduledNotificationAsync(ID).catch(() => {}); };
async function plan() {
  const id = useSession.getState().activeId, hour = id ? useCatchUp.getState().by[id]?.digest : undefined;
  if (!id || hour === undefined || Platform.OS === 'web' || !digestOffered(useConfig.getState().cfg.features)) return;
  const st = useChat.getState(), v = vaultNow(), now = Date.now(), mine = scope(), n = turn;
  if (!anyImportant(brief(st.convs, st.msgs, c => shownChat(v, c), st.profile?.handle ?? '', useSocial.getState().blocked, now))) return;
  const token = await ownToken(); if (!same(mine) || n !== turn) return;
  await Notifications.scheduleNotificationAsync({ identifier: ID, content: { title: 'LoopVib', body: $t("app.chat.importantDigest.body", "Some messages may need an answer."), data: { route: 'HushCatchUp', ...(token ? { for: mark(token, id) } : {}) } },
    trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: nextAt(hour, now), channelId: 'messages' } as any }).catch(() => {});
  if (!same(mine) || n !== turn) await Notifications.cancelScheduledNotificationAsync(ID).catch(() => {});
}
/** Called once when the app opens. */
export function startImportantDigest(): () => void {
  cancel(); const s = AppState.addEventListener('change', x => { if (x === 'active') cancel(); else if (x === 'background') cancel().then(plan).catch(() => {}); });
  return () => s.remove();
}
onLeave(() => { cancel(); }); onForgetAccount(() => { cancel(); });
/** Before it is turned on: may this phone show reminders? */
export const mayRemind = async (): Promise<boolean> => Platform.OS !== 'web' && (await permitted(Notifications).catch(() => false));

/** Owner GO 15 Dec (features.notifyLook, OFF): Reply and Mark read from a chat notification, as people know it. The server adds categoryId 'vl_chat'
 *  only when the admin allows the part and the person turned it on (backend/app/notify_look.py). Sealed chats refuse plain text on the server. */
export const CHAT_CATEGORY = 'vl_chat';
export const REPLY = 'vl_reply', READ = 'vl_read';
export const ACTIONS = [
  { identifier: REPLY, buttonTitle: 'Reply', textInput: { submitButtonTitle: 'Send', placeholder: 'Message' }, options: { opensAppToForeground: false } },
  { identifier: READ, buttonTitle: 'Mark read', options: { opensAppToForeground: false } }];
const ID = /^[\w-]{3,64}$/;
/** What a button press asks of the server; null = not ours, or nothing to do (then the tap opens the app as before). */
export function actionCall(action: string | undefined, data: any, text?: string): { path: string; body: Record<string, unknown> } | null {
  const id = data?.params?.id;
  if (typeof id !== 'string' || !ID.test(id)) return null;
  if (action === READ) return { path: `/conv/${id}/read`, body: {} };
  const t = (text ?? '').trim().slice(0, 4000);
  if (action === REPLY && t) return { path: `/conv/${id}/messages`, body: { text: t, kind: 'text' } };
  return null;
}

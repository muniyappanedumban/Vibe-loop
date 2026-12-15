// A short message to one person from outside their chat (a call that can't be taken). It goes the way the chat itself would send it: encrypted chats stay encrypted.
import { chat, useChat } from './useChat';
import { sealBy } from './sealGate';
export async function chatWith(uid: string) { const has = () => useChat.getState().convs.find(c => !c.group && !c.self && c.members[0]?.id === uid); if (!has()) await chat.ensure(); return has() ?? chat.newConv([uid]); }
export async function sayTo(uid: string, text: string) {
  const c = await chatWith(uid), by = sealBy(c);
  if (by === 'v3') await chat.sendSealed(c.id, text); else if (by) await chat.sendEncrypted(c.id, uid, text); else await chat.send(c.id, { text });
  return c.id;
}

// The one check before anything leaves for a chat: lib/sealRule.ts decides, this reads the loaded chat and asks the person (test/real/seal.mjs, test/sealedButtons.test.ts).
import { confirm } from '../lib/dialog';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { feature, useConfig } from '../lib/config';
import { forget, forgetAll, remember, was } from '../lib/sealMemory';
import { CHAT_UNKNOWN, wayOut, type Chat, type Out } from '../lib/sealRule';
import { dropAccount, disk as keys } from './sealed/keep';
import { sealedSupported } from './sealed/supported';
import { unsealedSendBlock } from './sealed/policy';

type C = { id: string; group: boolean; e2ee?: boolean; self?: boolean; members?: unknown[] } | undefined;
/** The same conditions as `sealed` and `v3` in the chat room. `was` needs the phone's memory: mayGoPlain reads it. Encrypted now counts as true, so a damaged memory never stops an encrypted message. */
export function chatOf(c: C): Chat {
  if (!c || typeof c.e2ee !== 'boolean') return { sealed: undefined, group: undefined, was: undefined };
  const f = useConfig.getState().cfg.features as any; const on = c.e2ee === true;
  const v3 = on && f.sealed === true && (!c.group || f.sealedGroups === true) && sealedSupported();
  const sealed = v3 || (on && !c.group && feature('e2ee'));
  return { sealed, group: !!c.group && !v3, was: sealed };
}
const disk = { get: (k: string) => AsyncStorage.getItem(k), set: (k: string, v: string) => AsyncStorage.setItem(k, v), remove: (k: string) => AsyncStorage.removeItem(k) };
/** The loaded messages; set by useChat (it imports this file). */
export const loaded: { msgs: () => Record<string, { enc?: unknown }[]> } = { msgs: () => ({}) };
const hadSealed = (id: string) => (loaded.msgs()[id] ?? []).some(m => m.enc !== null && m.enc !== undefined);
const OVER = (id: string) => `-${id}`;   // the person was told this chat stopped being encrypted, and went on
/** An encrypted message was sent or opened here. now: the chat is encrypted at this moment; otherwise an old message doesn't undo the person's own "go on". */
export async function noteSealed(me: string | null, id: string, now: boolean): Promise<void> {
  if (await was(disk, me, OVER(id)) === true) { if (!now) return; await forget(disk, me, OVER(id)); }
  await remember(disk, me, id);
}
/** The account is deleted, or removed from this phone: the list of its encrypted chats goes too. A plain sign-out keeps it. */
export const forgetSealed = async (account: string | null): Promise<boolean> => { const a = await forgetAll(disk, account), b = !account || await dropAccount(keys, `@${account}:vibeloop`); return a && b; };
export const LIST_LOST = 'This phone no longer knows which chats were encrypted. This chat isn’t encrypted now. Send anyway?';
/** Was this chat encrypted before? On a new phone, encrypted messages further back than the loaded ones aren't noticed. */
async function before(me: string | null, id: string): Promise<boolean> {
  const mine = scope(); let w = await was(disk, me, id);
  if (w === 'unknown') {   // damaged: asked, then a new list from what is loaded
    if (!same(mine) || !(await asker.ask(LIST_LOST)) || !same(mine)) throw new Error('Not sent');
    await forgetAll(disk, me); for (const k of Object.keys(loaded.msgs())) if (k !== id && hadSealed(k)) await remember(disk, me, k);
    await remember(disk, me, OVER(id)); w = false;   // this chat: just answered
  } else if (!w && hadSealed(id)) w = (await was(disk, me, OVER(id))) !== true;
  if (!same(mine)) throw new Error('Not sent');
  return w;
}
/** A reply to somebody's Vibe or Blink lands in the chat with them. No such chat yet: asked as if it will be encrypted. */
export const dmWith = (convs: { id: string; group: boolean; e2ee?: boolean; members: { id: string }[] }[], uid: string): C => convs.find(c => !c.group && c.members[0]?.id === uid) ?? { id: '', group: false, e2ee: true };
/** Which encryption a chat's words use here; null = none. */
export const sealBy = (c: C): 'v3' | 'box' | null => (chatOf(c).sealed !== true ? null : (useConfig.getState().cfg.features as any).sealed === true && sealedSupported() ? 'v3' : 'box');
export const KEY_CHANGED = 'Their security code changed. It happens with a new phone, but also when someone tries to read your messages. Send anyway?';
export const OWN_NEW = 'A new device was added to your account. It could read what you send from now on. If it isn’t yours, cancel and check your devices in Settings. Send anyway?';
export const OLD_PLAIN = 'This chat is encrypted now and this message isn’t, so it wasn’t sent. Write it again in the chat.';
export const NOT_LOCKED = 'This message was written for an encrypted chat and can’t be sent that way now, so it wasn’t sent. Write it again in the chat.';
/** What chat.send() was given. Anything not known to be something else is words. */
export function outKind(b: { kind?: string; viewOnce?: boolean; poll?: unknown; attachment?: unknown }, file?: unknown): Out {
  if (b.viewOnce) return 'viewonce'; if (b.poll || b.kind === 'poll') return 'poll'; if (b.kind === 'voice') return 'voice'; if (b.kind === 'snap') return 'zap';
  if (b.kind === 'contact') return 'share'; return file || b.attachment ? 'file' : 'text';
}
/** Replaced in tests. */
export const asker = { ask: (words: string, title = 'Not encrypted', yes = 'Send'): Promise<boolean> => confirm({ title, message: words, ok: yes }) };
/** "Message yourself" has nobody to encrypt to, so with Sealed on nothing could ever be written there. Both the mark and an empty member list are asked, so a wrong mark alone never opens another chat. */
export const toMyself = (c: C): boolean => c?.self === true && c.members?.length === 0;
/** Sealed on: what isn't sealed is refused, never asked (the released app's rule). It is known BEFORE anything is picked, so the room asks here first: no camera opened, no photo edited and no voice note recorded for nothing. */
export const shutBefore = (c: C, kind: Out): string | null => (toMyself(c) ? null : unsealedSendBlock((useConfig.getState().cfg.features as any).sealed === true, kind));
/** Returns when it may go as it is; otherwise throws words for the person, and nothing was sent. `told`: they already said yes to this very message. */
export async function mayGoPlain(c: C, kind: Out, told = false): Promise<void> {
  const no = shutBefore(c, kind); if (no) throw new Error(no);   // Sealed on: refused, never asked. In "Message yourself" the line above the box says it isn't encrypted.
  const mine = scope(), me = useSession.getState().activeId, chat = chatOf(c), open = chat.sealed === false;
  if (c?.id && open) chat.was = await before(me, c.id);
  const w = wayOut(kind, chat, 'ready', told); if (w.how === 'plain') return;
  if (w.how === 'refuse') throw new Error(w.words || CHAT_UNKNOWN);
  if (w.how === 'seal') throw new Error('This chat is encrypted and this would have gone unencrypted. Nothing was sent.');
  if (!(await asker.ask(w.words)) || !same(mine)) throw new Error('Not sent');
  if (c?.id && open) { await forget(disk, me, c.id); await remember(disk, me, OVER(c.id)); if (!same(mine)) throw new Error('Not sent'); }
}

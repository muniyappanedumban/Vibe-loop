// The one check before anything leaves for a chat: lib/sealRule.ts decides, this reads the loaded chat and asks the person (test/real/seal.mjs, test/sealedButtons.test.ts).
import { Alert, Platform } from 'react-native';
import { same, scope } from '../lib/accountScope';
import { feature, useConfig } from '../lib/config';
import { CHAT_UNKNOWN, wayOut, type Chat, type Out } from '../lib/sealRule';
import { sealedSupported } from './sealed/supported';

type C = { id: string; group: boolean; e2ee?: boolean } | undefined;
/** The same conditions as `sealed` and `v3` in the chat room. `was` (sealMemory.ts) isn't kept yet, so a chat that stopped being encrypted isn't noticed here. */
export function chatOf(c: C): Chat {
  if (!c || typeof c.e2ee !== 'boolean') return { sealed: undefined, group: undefined, was: undefined };
  const f = useConfig.getState().cfg.features as any; const on = c.e2ee === true;
  const v3 = on && f.sealed === true && (!c.group || f.sealedGroups === true) && sealedSupported();
  return { sealed: v3 || (on && !c.group && feature('e2ee')), group: !!c.group && !v3, was: false };
}
/** A reply to somebody's Vibe or Blink lands in the chat with them. No such chat yet: asked as if it will be encrypted. */
export const dmWith = (convs: { id: string; group: boolean; e2ee?: boolean; members: { id: string }[] }[], uid: string): C => convs.find(c => !c.group && c.members[0]?.id === uid) ?? { id: '', group: false, e2ee: true };
/** Which encryption a chat's words use here; null = none. */
export const sealBy = (c: C): 'v3' | 'box' | null => (chatOf(c).sealed !== true ? null : (useConfig.getState().cfg.features as any).sealed === true && sealedSupported() ? 'v3' : 'box');
export const KEY_CHANGED = 'Their security code changed. It happens with a new phone, but also when someone tries to read your messages. Send anyway?';
export const OLD_PLAIN = 'This chat is encrypted now and this message isn’t, so it wasn’t sent. Write it again in the chat.';
/** What chat.send() was given. Anything not known to be something else is words. */
export function outKind(b: { kind?: string; viewOnce?: boolean; poll?: unknown; attachment?: unknown }, file?: unknown): Out {
  if (b.viewOnce) return 'viewonce'; if (b.poll || b.kind === 'poll') return 'poll'; if (b.kind === 'voice') return 'voice'; if (b.kind === 'snap') return 'zap';
  if (b.kind === 'contact') return 'share'; return file || b.attachment ? 'file' : 'text';
}
/** Replaced in tests. */
export const asker = { ask: (words: string, title = 'Not encrypted'): Promise<boolean> => Platform.OS === 'web' ? Promise.resolve(!!(globalThis as any).confirm?.(words))
  : new Promise(r => Alert.alert(title, words, [{ text: 'Cancel', style: 'cancel', onPress: () => r(false) }, { text: 'Send', onPress: () => r(true) }], { cancelable: true, onDismiss: () => r(false) })) };
/** Returns when it may go as it is; otherwise throws words for the person, and nothing was sent. `told`: they already said yes to this very message. */
export async function mayGoPlain(c: C, kind: Out, told = false): Promise<void> {
  const w = wayOut(kind, chatOf(c), 'ready', told); if (w.how === 'plain') return;
  if (w.how === 'refuse') throw new Error(w.words || CHAT_UNKNOWN);
  if (w.how === 'seal') throw new Error('This chat is encrypted and this would have gone unencrypted. Nothing was sent.');
  const mine = scope(); if (!(await asker.ask(w.words)) || !same(mine)) throw new Error('Not sent');
}

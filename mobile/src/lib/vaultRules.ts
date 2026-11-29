/** Hidden Vault rules, pure so they can be tested. The screens and the store only carry them out. */
export type Saved = { salt: string; pin: string; decoy?: string; ids: string[]; kdf?: { salt: string; rounds: number } };
export type Open = 'real' | 'decoy' | null;
/** A call must ring and be answerable without the PIN; opening the chat from it needs the PIN. */
export const NOT_GATED: ReadonlySet<string> = new Set(['Call']);
/** Skips the PIN only while there is a real call for that chat (vaultState.callIsReal). */
export const RING_SCREEN = 'GroupCall';

/** Screens that exist only for one chat: they wait for the list whatever their parameters look like. */
export const CHAT_SCREENS: ReadonlySet<string> = new Set(['ChatRoom', 'ChatMedia', 'GroupInfo', 'SnapView', 'WatchParty']);

/** Every text anywhere in a screen's parameters: whatever the parameter is called, a vault chat's id is found. */
export function texts(v: unknown, depth = 5, out: string[] = []): string[] {
  if (typeof v === 'string') { if (v) out.push(v); }
  else if (v && typeof v === 'object' && depth > 0) for (const x of Object.values(v as object)) texts(x, depth - 1, out);
  return out;
}
/** The vault chat these parameters lead to. chatOfMessage: some screens carry a message id only (SnapView). */
export function vaultChatIn(params: unknown, ids: readonly string[], chatOfMessage: (id: string) => string | undefined = () => undefined): string | null {
  if (!ids.length) return null;
  for (const t of texts(params)) { if (ids.includes(t)) return t; const c = chatOfMessage(t); if (c && ids.includes(c)) return c; }
  return null;
}
/** show · wait (list not read yet: nothing is shown) · pad (ask the PIN) · gone (decoy open: it must look like a chat that does not exist) */
export type Gate = 'show' | 'wait' | 'pad' | 'gone';
export function gateFor(o: { screen: string; params: unknown; on: boolean; ready: boolean; ids: readonly string[]; open: Open; listed?: boolean; chatOfMessage?: (id: string) => string | undefined; isChat?: (id: string) => boolean; callIsReal?: (convId: string) => boolean }): Gate {
  if (!o.on || NOT_GATED.has(o.screen)) return 'show';
  const p = (o.params ?? {}) as { convId?: unknown; msgId?: unknown };
  if (o.screen === RING_SCREEN && typeof p.convId === 'string' && o.callIsReal?.(p.convId)) return 'show';
  // Not read yet (or unreadable): only what could be a chat waits, so a phone whose secure storage fails keeps every other screen.
  if (!o.ready) return texts(o.params).some(t => /^(cv|cm)_/.test(t) || o.isChat?.(t) || o.chatOfMessage?.(t)) || CHAT_SCREENS.has(o.screen) ? 'wait' : 'show';
  // A message whose chat nobody can name: with a vault on this phone it could be one of its chats.
  if (o.screen === 'SnapView' && o.ids.length && o.open !== 'real' && typeof p.convId !== 'string' && !(typeof p.msgId === 'string' && o.chatOfMessage?.(p.msgId))) return 'gone';
  // With a vault, a chat that isn't in the list yet could be a room of a hidden group: wait for the list.
  if (!vaultChatIn(o.params, o.ids, o.chatOfMessage)) return o.listed === false && o.ids.length && o.open !== 'real' && (CHAT_SCREENS.has(o.screen) || texts(o.params).some(t => /^(cv|cm)_/.test(t))) ? 'wait' : 'show';
  return o.open === 'real' ? 'show' : o.open === 'decoy' ? 'gone' : 'pad';
}
/** May this chat be loaded or marked read right now? Not before the list is known, and not while it is locked. */
export const mayLoad = (o: { on: boolean; ready: boolean; ids: readonly string[]; open: Open }, id: string): boolean => !o.on || (o.ready && (!o.ids.includes(id) || o.open === 'real'));
/** Chats in normal lists. The vault's chats are never there, open or not; before the list is known, none are. */
export const shownChat = (o: { on: boolean; ready: boolean; ids: readonly string[] }, id: string | null | undefined): boolean => !o.on || (o.ready && !(id && o.ids.includes(id)));

/** One list per account. Before this version the phone had one list for all accounts ("old"): an account without its own list uses the old one when
 *  one of its chats is in it, or while its chats are not known yet. Nothing is deleted, so no entry is lost, whichever account it belongs to. */
export function pickSaved(own: Saved | null, old: Saved | null, chats: readonly string[] | null): Saved | null {
  if (own) return own.pin || own.ids.length ? own : null;      // an own list that was reset: do not fall back
  if (!old) return null;
  return chats === null || old.ids.some(i => chats.includes(i)) ? old : null;
}
/** Ids that stay hidden whatever list is used: an old entry is never shown because another account's list was written first. */
export const hiddenIds = (own: Saved | null, old: Saved | null): string[] => (own ? own.ids : old ? old.ids : []);
export const EMPTY: Saved = { salt: '', pin: '', ids: [] };
export const accountKey = (id: string | null): string => `vibeloop.vault.v2.${(id ?? 'none').replace(/[^\w.-]/g, '_')}`;

/** On the backup screen. Never a name or a number, and the same whether the vault holds chats or not; the decoy reads like the real PIN. */
export const backupVaultText = (o: { on: boolean; ready: boolean; open: Open }, hasPin: boolean): string | null =>
  !o.on ? null : !o.ready ? 'Your vault couldn’t be read yet, so no backup can be made.' : !hasPin ? null : o.open ? 'Your vault is open, so its chats are included.' : 'Your vault is locked, so its chats are left out. To include them, open the vault and come straight back here.';

/** A group's rooms are hidden with it. The saved list keeps only what the person moved; rooms are worked out from the conversation list. */
export const withRooms = (ids: readonly string[], convs: readonly { id: string; parent?: string | null }[]): string[] => [...new Set([...ids, ...convs.filter(c => c.parent && ids.includes(c.parent)).map(c => c.id)])];

/** Call log: no call with the person of a hidden 1:1 chat, and none of a hidden chat. Nothing before the list is known. */
export const shownCalls = <R extends { convId?: string | null; peer?: { id?: string } | null }>(o: { on: boolean; ready: boolean; ids: readonly string[]; listed?: boolean }, rows: readonly R[], convs: readonly { id: string; group: boolean; members: readonly { id: string }[] }[]): R[] => {
  if (!o.on || (o.ready && !o.ids.length)) return [...rows];
  if (!o.ready || !o.listed) return [];
  const who = new Set(convs.filter(c => !c.group && o.ids.includes(c.id)).flatMap(c => c.members.map(m => m.id)));
  return rows.filter(r => !(r.convId && o.ids.includes(r.convId)) && !(r.peer?.id && who.has(r.peer.id)));
};

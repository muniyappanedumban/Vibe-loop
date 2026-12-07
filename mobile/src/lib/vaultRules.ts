/** Hidden Vault rules, pure so they can be tested. The screens and the store only carry them out. */
export type Saved = { salt: string; pin: string; decoy?: string; ids: string[]; dec?: string[]; shared?: boolean; kdf?: { salt: string; rounds: number } };
export type Open = 'real' | 'decoy' | null;
/** A call must ring and be answerable without the PIN; opening the chat from it needs the PIN. */
export const NOT_GATED: ReadonlySet<string> = new Set(['Call']);
/** Skips the PIN only while there is a real call for that chat (vaultState.callIsReal). */
export const RING_SCREEN = 'GroupCall';

/** Hop Back must not lead to the PIN page of a locked vault (that would tell there is one), nor to a chat the decoy doesn't open. */
export const spotHidden = (v: { on: boolean; open: Open; ids: readonly string[]; dec?: readonly string[] }, spot: { screen: string; params?: unknown } | undefined, chatOfMessage?: (id: string) => string | undefined) =>
  !!spot && v.on && ((!v.open && spot.screen === 'HushVault') || !!vaultChatIn(spot.params, v.ids.filter(i => !opens(v, i)), chatOfMessage));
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
export function gateFor(o: { screen: string; params: unknown; on: boolean; ready: boolean; ids: readonly string[]; dec?: readonly string[]; open: Open; listed?: boolean; chatOfMessage?: (id: string) => string | undefined; isChat?: (id: string) => boolean; callIsReal?: (convId: string) => boolean }): Gate {
  if (!o.on || NOT_GATED.has(o.screen)) return 'show';
  const p = (o.params ?? {}) as { convId?: unknown; msgId?: unknown };
  if (o.screen === RING_SCREEN && typeof p.convId === 'string' && o.callIsReal?.(p.convId)) return 'show';
  // Not read yet (or unreadable): only what could be a chat waits, so a phone whose secure storage fails keeps every other screen.
  if (!o.ready) return texts(o.params).some(t => /^(cv|cm)_/.test(t) || o.isChat?.(t) || o.chatOfMessage?.(t)) || CHAT_SCREENS.has(o.screen) ? 'wait' : 'show';
  // A message whose chat nobody can name: with a vault on this phone it could be one of its chats.
  if (o.screen === 'SnapView' && o.ids.length && o.open !== 'real' && typeof p.convId !== 'string' && !(typeof p.msgId === 'string' && o.chatOfMessage?.(p.msgId))) return 'gone';
  // With a vault, a chat that isn't in the list yet could be a room of a hidden group: wait for the list.
  if (!vaultChatIn(o.params, o.ids, o.chatOfMessage)) return o.listed === false && o.ids.length && o.open !== 'real' && (CHAT_SCREENS.has(o.screen) || texts(o.params).some(t => /^(cv|cm)_/.test(t))) ? 'wait' : 'show';
  if (o.open !== 'decoy') return o.open === 'real' ? 'show' : 'pad';
  return vaultChatIn(o.params, o.ids.filter(i => !o.dec?.includes(i)), o.chatOfMessage) ? 'gone' : 'show';   // the decoy opens only what was moved while it was open
}
/** May this chat be loaded or marked read right now? Not before the list is known, and not while it is locked. */
export const mayLoad = (o: { on: boolean; ready: boolean; ids: readonly string[]; dec?: readonly string[]; open: Open }, id: string): boolean => !o.on || (o.ready && (!o.ids.includes(id) || opens(o, id)));
/** Does the PIN that was entered open this hidden chat? */
export const opens = (o: { dec?: readonly string[]; open: Open }, id: string): boolean => o.open === 'real' || (o.open === 'decoy' && !!o.dec?.includes(id));
/** Chats in normal lists. The vault's chats are never there, open or not; before the list is known, none are. */
export const shownChat = (o: { on: boolean; ready: boolean; ids: readonly string[] }, id: string | null | undefined): boolean => !o.on || (o.ready && !(id && o.ids.includes(id)));

/** One list per account. Before this version the phone had one list for all accounts ("old"). An account without a list of its own uses the old one, always:
 *  which chats this account has can't be trusted to say otherwise (a failed load looks like none), and a new PIN must never be offered over someone's list. */
export function pickSaved(own: Saved | null, old: Saved | null): Saved | null { const s = own ?? old; return s && (s.pin || s.ids.length || s.dec?.length) ? s : null; }
/** A new PIN only when this account's list was read and is proven empty, the old one included. */
export const maySetUp = (ready: boolean, own: Saved | null, old: Saved | null): boolean => ready && pickSaved(own, old) === null;
/** Everything hidden: the vault's chats and those moved while the decoy was open. */
export const hiddenIds = (own: Saved | null, old: Saved | null): string[] => { const s = own ?? old; return s ? [...s.ids, ...(s.dec ?? [])] : []; };
/** What the decoy shows and opens. */
export const decoyIds = (own: Saved | null, old: Saved | null): string[] => (own ?? old)?.dec ?? [];
export const MIN_ROUNDS = 2000; export const MAX_ROUNDS = 210_000;
const strs = (x: unknown): x is string[] => Array.isArray(x) && x.every(i => typeof i === 'string');
/** Anything else in the phone's storage is "can't be read": closed, never "no vault". */
export const readSaved = (v: unknown): Saved | null => {
  if (v === null || v === undefined) return null; const s = v as Saved; const k = s.kdf;
  if (typeof s !== 'object' || typeof s.salt !== 'string' || typeof s.pin !== 'string' || !strs(s.ids) || (s.dec !== undefined && !strs(s.dec)) || (s.shared !== undefined && typeof s.shared !== 'boolean') || (s.decoy !== undefined && typeof s.decoy !== 'string')
    || (k !== undefined && (!k || typeof k.salt !== 'string' || !k.salt || !Number.isInteger(k.rounds) || k.rounds < MIN_ROUNDS || k.rounds > MAX_ROUNDS)) || (s.ids.length + (s.dec?.length ?? 0) > 0 && !s.pin)) throw new Error('vault unreadable');
  return s;
};
export const EMPTY: Saved = { salt: '', pin: '', ids: [] };
export const accountKey = (id: string | null): string => `vibeloop.vault.v2.${(id ?? 'none').replace(/[^\w.-]/g, '_')}`;

/** On the backup screen. Never a name or a number, and the same whether the vault holds chats or not; the decoy reads like the real PIN. */
export const backupVaultText = (o: { on: boolean; ready: boolean; open: Open }, hasPin: boolean): string | null =>
  !o.on ? null : !o.ready ? 'Your vault couldn’t be read yet, so no backup can be made.' : !hasPin ? null : o.open ? 'Your vault is open, so its chats are included.' : 'Your vault is locked, so its chats are left out. To include them, open the vault and come straight back here.';

/** A group's rooms are hidden with it. The saved list keeps only what the person moved; rooms are worked out from the conversation list. */
export const withRooms = (ids: readonly string[], convs: readonly { id: string; parent?: string | null }[]): string[] => [...new Set([...ids, ...convs.filter(c => c.parent && ids.includes(c.parent)).map(c => c.id)])];
/** The decoy's rooms: those of its groups, except a room that was moved into the real vault itself, and never a room of a real group. */
export const decoyRooms = (own: Saved | null, old: Saved | null, convs: readonly { id: string; parent?: string | null }[]): string[] => { const real = (own ?? old)?.ids ?? []; return withRooms(decoyIds(own, old), convs).filter(i => !real.includes(i)); };

/** Call log: no call with the person of a hidden 1:1 chat, and none of a hidden chat. Nothing before the list is known. */
export const shownCalls = <R extends { convId?: string | null; peer?: { id?: string } | null }>(o: { on: boolean; ready: boolean; ids: readonly string[]; listed?: boolean }, rows: readonly R[], convs: readonly { id: string; group: boolean; members: readonly { id: string }[] }[]): R[] => {
  if (!o.on || (o.ready && !o.ids.length)) return [...rows];
  if (!o.ready || !o.listed) return [];
  const who = new Set(convs.filter(c => !c.group && o.ids.includes(c.id)).flatMap(c => c.members.map(m => m.id)));
  return rows.filter(r => !(r.convId && o.ids.includes(r.convId)) && !(r.peer?.id && who.has(r.peer.id)));
};

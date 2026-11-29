/** The one place that turns chats into a number (design C). Pure: every badge, header and label asks here.
 *  Not counted: muted, archived, vault chats and message requests that were not accepted. */
export type CountConv = { id: string; unread: number; muted?: boolean; archived?: boolean; request?: boolean };
/** ids = chats in the Hidden Vault; null = not read from the device yet, so nothing is shown that might be hidden. */
export type VaultIds = readonly string[] | null;

const countable = (c: CountConv, vault: readonly string[]) => !c.archived && !c.request && !vault.includes(c.id);
export const hushUnread = (convs: readonly CountConv[], vault: VaultIds): number =>
  vault ? convs.reduce((n, c) => n + (countable(c, vault) && !c.muted ? Math.max(0, c.unread || 0) : 0), 0) : 0;
/** "N unread chats" in the Chats header: muted ones are in that list, so they are in its line too. */
export const hushUnreadChats = (convs: readonly CountConv[], vault: VaultIds): number =>
  vault ? convs.filter(c => countable(c, vault) && c.unread > 0).length : 0;

export type Pulse = { chat?: number; detail?: { messages?: number; requests?: number; notices?: number } } | null | undefined;
/** The Hush number on the module switch and the chat bubble. Messages are counted on the phone, because only the phone knows the vault. Until the
 *  chats are loaded the server's message count is used only when the vault is known to be empty. */
export function hushBadge(o: { convs: readonly CountConv[]; loaded: boolean; vault: VaultIds; pulse: Pulse }): number {
  const d = o.pulse?.detail ?? {}; const rest = (d.requests ?? 0) + (d.notices ?? 0);
  return rest + (o.loaded ? hushUnread(o.convs, o.vault) : o.vault && !o.vault.length ? d.messages ?? 0 : 0);
}

import { noticeShown } from './sides';
/** The one place that turns chats into a number (design C). Pure: every badge, header and label asks here.
 *  Not counted: muted, archived, vault chats and message requests that were not accepted. */
export type CountConv = { id: string; unread: number; muted?: boolean; archived?: boolean; request?: boolean };
/** ids = chats in the Hidden Vault; null = not read from the device yet, so nothing is shown that might be hidden. */
export type VaultIds = readonly string[] | null;

const countable = (c: CountConv, vault: readonly string[]) => !c.archived && !c.request && !vault.includes(c.id);
/** `only`: one inbox's chats (chat/inbox.ts); left out, every chat. */
export const hushUnread = <C extends CountConv>(convs: readonly C[], vault: VaultIds, only: (c: C) => boolean = () => true): number =>
  vault ? convs.reduce((n, c) => n + (only(c) && countable(c, vault) && !c.muted ? Math.max(0, c.unread || 0) : 0), 0) : 0;
/** "N unread chats" in the Chats header: muted ones are in that list, so they are in its line too. */
export const hushUnreadChats = (convs: readonly CountConv[], vault: VaultIds): number =>
  vault ? convs.filter(c => countable(c, vault) && c.unread > 0).length : 0;

export type Pulse = { chat?: number; detail?: { messages?: number; /** of these, in Glow's own inbox */ glow?: number; requests?: number; notices?: number } } | null | undefined;
/** The Hush number on the module switch and the chat bubble. Messages are counted on the phone, because only the phone knows the vault. Until the
 *  chats are loaded the server's message count is used only when the vault is known to be empty; `glowApart`: without the messages of Glow's inbox, which has its own number
 *  (Hush said "1 new" after every start, and nothing was new there). */
export function hushBadge<C extends CountConv>(o: { convs: readonly C[]; loaded: boolean; vault: VaultIds; pulse: Pulse; only?: (c: C) => boolean; glowApart?: boolean }): number {
  const d = o.pulse?.detail ?? {}; const rest = (d.requests ?? 0) + (d.notices ?? 0);
  return rest + (o.loaded ? hushUnread(o.convs, o.vault, o.only) : o.vault && !o.vault.length ? Math.max(0, (d.messages ?? 0) - (o.glowApart ? d.glow ?? 0 : 0)) : 0);
}

export type CountNotice = { read?: boolean; module?: string; params?: unknown };
/** The chat a notice is about, if any. */
export const noticeChat = (n: { params?: unknown }): string | null => { const p = n.params as { convId?: unknown; id?: unknown } | null | undefined; const id = p?.convId ?? p?.id; return typeof id === 'string' ? id : null; };
/** Notices that may be shown: not of a side that is switched off, and outside the vault. While the vault list has not been read, every chat notice stays hidden. */
export const visibleNotices = <N extends CountNotice>(list: readonly N[], vault: VaultIds): N[] =>
  list.filter(n => { if (!noticeShown(n as any)) return false; const c = noticeChat(n); return vault ? !(c && vault.includes(c)) : !(n.module === 'chat' && c); });
/** Glow's own number: Hush notices have theirs in Hush. */
export const glowUnread = (list: readonly CountNotice[]): number => list.reduce((k, n) => k + (!n.read && n.module !== 'chat' ? 1 : 0), 0);
export const unreadNotices = (list: readonly CountNotice[], vault: VaultIds): number => visibleNotices(list, vault).reduce((k, n) => k + (n.read ? 0 : 1), 0);

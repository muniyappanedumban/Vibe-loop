// Audit-A H11 smart folders: automatic Unread and Muted folders in the Hush chat list.
// OFF by default: shown only when the admin switch features.smartFolders is on AND the person keeps "Smart folders" on in Hush → Chats.
// Work and Family stay the person's own folders (nothing on the server says who is family or work), so they are not guessed here.
export const SMART = [['s_unread', 'Unread'], ['s_muted', 'Muted']] as const;
export type SmartKey = typeof SMART[number][0];
export const isSmart = (k: string): k is SmartKey => SMART.some(([x]) => x === k);
/** Does this chat belong in the smart folder? Pure, tested. `marked` = the person's own "mark as unread". */
export function inSmart(c: { unread?: number; muted?: boolean | null }, k: SmartKey, marked: boolean): boolean {
  if (k === 's_unread') return (c.unread ?? 0) > 0 || marked;
  return !!c.muted;
}
export const smartOn = (features: Record<string, unknown> | undefined | null, userOn: boolean | undefined) => features?.smartFolders === true && userOn !== false;

// The message menu as one list (owner 27 Dec 2026; features.chatMenuList, chatAskRaji, both OFF). Plain rules, tested in test/msgMenu.test.ts.

/** The owner's order. Delete comes after a line. Whatever else the menu of a message has goes under More. */
export const MENU_ORDER = ['info', 'reply', 'copy', 'react', 'forward', 'pin', 'raji', 'star', 'edit'] as const;
const DELETE = ['deleteAll', 'delete'];
export function menuParts(keys: string[]): { main: string[]; remove: string[]; rest: string[] } {
  const main = MENU_ORDER.filter(k => keys.includes(k)) as string[], remove = DELETE.filter(k => keys.includes(k));
  return { main, remove, rest: keys.filter(k => !main.includes(k) && !remove.includes(k) && k !== 'close' && k !== 'more') };
}

/** Where the list stands: under the message, or above it, whichever has room; it scrolls inside when neither has enough. A message as tall as the screen keeps its upper part in sight. */
export function menuPlace(msg: { top: number; h: number } | null, view: { top: number; bottom: number }, want: number, gap = 8): { top: number; max: number } {
  const all = view.bottom - view.top, sheet = () => { const max = Math.min(want, Math.round(all * 0.6)); return { top: view.bottom - max, max }; };
  if (!msg) return sheet();
  const from = Math.max(view.top, Math.min(msg.top, view.bottom)), to = Math.max(view.top, Math.min(msg.top + msg.h, view.bottom));
  const under = view.bottom - to - gap, over = from - view.top - gap;
  if (under >= want) return { top: to + gap, max: want };
  if (over >= want) return { top: from - gap - want, max: want };
  const max = Math.max(under, over); if (max < Math.min(want, 230)) return sheet();
  return under >= over ? { top: to + gap, max } : { top: from - gap - max, max };
}

/** May this one message be put to RAJI? 'ask': only after the person agrees that the text leaves the encrypted chat. null: not offered. */
export function rajiMay(m: { kind: string; text?: string; plain?: string; enc?: unknown; deleted?: boolean; pending?: boolean; onPhone?: boolean; noForward?: boolean; expiresAt?: number | null },
  c: { e2ee?: boolean; locked?: boolean; fadeSec?: number | null; privateMode?: boolean; privacy?: { inForce?: boolean } | null }, hidden: boolean): 'ok' | 'ask' | null {
  if (m.kind !== 'text' || m.deleted || m.pending || m.onPhone || m.noForward || m.expiresAt || c.fadeSec || c.locked || c.privateMode || c.privacy?.inForce || hidden) return null;
  const sealed = !!m.enc || m.plain !== undefined || !!c.e2ee, words = (m.enc ? m.plain : m.plain ?? m.text)?.trim() ?? '';
  return words.length < 2 ? null : sealed ? 'ask' : 'ok';
}

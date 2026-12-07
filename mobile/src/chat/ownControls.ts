/** Words in a message that can be pressed (chat/smart RichText): a link, ||hidden words||, an @name. */
export const pressableWords = (t: string): boolean => /https?:\/\/[^\s<>"]|\|\|[^|\n]+\|\||@[a-z0-9._]{3,20}/i.test(t);
/** Messages with a button inside: play, open, vote, view. Their bubble is not a button itself. */
export const hasOwnControls = (m: { kind: string; poll?: unknown; ref?: unknown; pending?: boolean; attachment?: { url?: string | null } | null }, card: boolean): boolean =>
  !!m.poll || !!m.ref || card || ['snap', 'viewonce', 'file'].includes(m.kind) || (m.kind === 'voice' && !!m.attachment?.url && !m.pending);

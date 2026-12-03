/** Messages with a button inside: play, open, vote, view. Their bubble is not a button itself. */
export const hasOwnControls = (m: { kind: string; poll?: unknown; ref?: unknown; pending?: boolean; attachment?: { url?: string } | null }, card: boolean): boolean =>
  !!m.poll || !!m.ref || card || ['snap', 'viewonce', 'file'].includes(m.kind) || (m.kind === 'voice' && !!m.attachment?.url && !m.pending);

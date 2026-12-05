// R166 VibeMarks: one library of VibeLoop's own marks (VL_* ids). Pure helpers; the component is components/Mark.tsx.
export type MarkRow = { id: string; category: string; name: string; icon: string | null };
export type MarkArt = { light: string; dark?: string | null; active?: string | null; disabled?: string | null; alt: string };
export const indexMarks = (rows: MarkRow[]): Record<string, MarkRow> => Object.fromEntries(rows.map(r => [r.id, r]));

/** What to draw for one mark: uploaded art (only while the switch is on), else our built-in icon, else the text label. Never nothing. */
export function resolveMark(marks: Record<string, MarkRow>, id: string, art: Record<string, MarkArt> | null, opts: { on: boolean; dark?: boolean; state?: 'active' | 'disabled' }):
  { kind: 'art'; uri: string; alt: string } | { kind: 'icon'; icon: string; alt: string } | { kind: 'text'; alt: string } {
  const row = marks[id]; const alt = row?.name ?? id.replace(/^VL_[A-Z]+_/, '').replace(/_/g, ' ').toLowerCase();
  const a = opts.on ? art?.[id] : undefined;
  if (a) {
    const uri = (opts.state && a[opts.state]) || (opts.dark && a.dark) || a.light;
    if (uri) return { kind: 'art', uri, alt: a.alt || alt };
  }
  if (row?.icon) return { kind: 'icon', icon: row.icon, alt };
  return { kind: 'text', alt };
}

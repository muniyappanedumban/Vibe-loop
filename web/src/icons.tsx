// R135 §1: no emojis or symbol glyphs as icons. One stroke-icon set, same grid/weight as landing/src/components/Icon.tsx
// (24px, 1.8 stroke, currentColor), so the web and the landing site share one look. Add a path here; never paste a glyph.
const P = {
  menu: 'M4 7h16M4 12h16M4 17h16',
  check: 'M5 12.5l4.2 4.2L19 7',
  back: 'M19 12H5M11 6l-6 6 6 6',
  chevronDown: 'M6 9l6 6 6-6',
  sortUp: 'M8 14l4-4 4 4',
  sortDown: 'M8 10l4 4 4-4',
  sortBoth: 'M8 9l4-4 4 4M8 15l4 4 4-4',
} as const;
export type IconName = keyof typeof P;
export function Icon({ name, size = 16, label, className }: { name: IconName; size?: number; label?: string; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round"
      className={className ? `icon ${className}` : 'icon'} role={label ? 'img' : undefined} aria-label={label} aria-hidden={label ? undefined : true} focusable="false">
      <path d={P[name]} />
    </svg>
  );
}

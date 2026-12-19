/** R114 port (from e8454ee5f brand.tsx): the LoopVib mark (loop with echo; source scripts/brand/make_logo.py, small-size form), drawn inline (no image file). Decorative: aria-hidden. */
/** Logo 3, Sun in a ring (owner 19 Dec). */
export function Logo({ size = 26 }: { size?: number }) {
  return (
    <svg className="logo" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <rect width="64" height="64" rx="16" fill="#2f6bff" />
      <circle cx="32" cy="32" r="18" fill="none" stroke="#fff" strokeWidth="6.5" strokeLinecap="round" pathLength={100} strokeDasharray="76 24" transform="rotate(-20 32 32)" />
      <circle cx="32" cy="32" r="7.5" fill="#ffb21e" />
    </svg>
  );
}

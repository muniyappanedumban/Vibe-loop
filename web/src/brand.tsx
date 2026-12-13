/** R114 port (from e8454ee5f brand.tsx): the LoopVib mark (loop with echo; source scripts/brand/make_logo.py, small-size form), drawn inline (no image file). Decorative: aria-hidden. */
export function Logo({ size = 26 }: { size?: number }) {
  return (
    <svg className="logo" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false">
      <defs><linearGradient id="adw-logo-g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#2F6BFF" /><stop offset="1" stopColor="#7C5CFF" /></linearGradient></defs>
      <rect width="64" height="64" rx="14.4" fill="url(#adw-logo-g)" />
      <g transform="translate(32 32) scale(0.72) translate(-35 -30)" fill="none" stroke="#fff" strokeLinecap="round">
        <g transform="rotate(-24 30 36)"><rect x="10" y="24" width="40" height="24" rx="12" strokeWidth="8.5" /></g>
        <path d="M48 9q9 3 11 12" strokeWidth="6.5" />
      </g>
    </svg>
  );
}

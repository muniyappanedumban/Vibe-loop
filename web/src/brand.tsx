/** The existing VibeLoop mark (same drawing as admin/src/icons.tsx Logo) + the Adworks wordmark. Decorative: aria-hidden. */
export function Logo({ size = 28 }: { size?: number }) {
  return (
    <svg className="logo" width={size} height={size} viewBox="0 0 32 32" aria-hidden focusable="false">
      <defs><linearGradient id="vl-lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#5B4CF5" /><stop offset="1" stopColor="#3F33C9" /></linearGradient></defs>
      <circle cx="16" cy="16" r="15" fill="url(#vl-lg)" />
      <path className="logo__loop" d="M9 16a7 7 0 0 1 12-5M23 16a7 7 0 0 1-12 5" stroke="#fff" strokeWidth="2.6" fill="none" strokeLinecap="round" />
      <circle cx="16" cy="16" r="2.4" fill="#fff" />
    </svg>
  );
}
export function Brand() {
  return <span className="brand"><Logo /> <span>VibeLoop <b>Adforge</b></span></span>;
}

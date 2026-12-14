/** A drawn picture for the Travel guide: streets, a route and place pins. Decorative; it is not a capture of the app and shows no real place. */
export function MapGraphic() {
  return (
    <div className="mapg" aria-hidden="true">
      <svg viewBox="0 0 420 420" className="mapg__svg">
        <defs>
          <linearGradient id="mapg-land" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#1d1a3a" /><stop offset="1" stopColor="#0f0d1d" /></linearGradient>
          <linearGradient id="mapg-route" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stopColor="#7c6cff" /><stop offset="1" stopColor="#2bd9a8" /></linearGradient>
        </defs>
        <rect width="420" height="420" rx="36" fill="url(#mapg-land)" />
        <path d="M-10 330 C80 300 150 360 250 320 S400 300 440 250 V440 H-10z" fill="rgb(124 108 255 / 0.14)" />
        <g stroke="rgb(255 255 255 / 0.10)" strokeWidth="10" fill="none" strokeLinecap="round">
          <path d="M-10 110 H430" /><path d="M-10 230 H430" /><path d="M110 -10 V430" /><path d="M290 -10 V430" /><path d="M-10 20 L430 400" strokeWidth="6" />
        </g>
        <path className="mapg__route" d="M70 340 C110 300 110 250 110 230 S180 230 230 230 S290 190 290 150 S330 100 350 80" stroke="url(#mapg-route)" strokeWidth="6" fill="none" strokeLinecap="round" />
        <g className="mapg__pins">
          <g transform="translate(70 340)"><circle className="mapg__pulse" r="16" /><circle r="8" fill="#d4ff3f" /></g>
          <g transform="translate(230 230)"><circle className="mapg__pulse" r="16" /><circle r="8" fill="#7c6cff" /></g>
          <g transform="translate(350 80)"><circle className="mapg__pulse" r="16" /><circle r="8" fill="#2bd9a8" /></g>
        </g>
        <circle className="mapg__dot" r="6" fill="#fff" />
      </svg>
      <ul className="mapg__chips">
        <li>Area guide</li><li>Day plan</li><li>Official links</li>
      </ul>
    </div>
  );
}

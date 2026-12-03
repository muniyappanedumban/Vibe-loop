// Animated product illustrations (SVG + CSS). Decorative: each has a text label for assistive tech,
// and all motion stops under prefers-reduced-motion.
import type { Graphic } from '../content/products';
import { Icon } from './Icon';

function Node({ x, y, icon, label, tone }: { x: number; y: number; icon: string; label: string; tone: string }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle r="34" fill={tone} className="pg-pulse" />
      <circle r="26" fill={tone} />
      <foreignObject x="-12" y="-12" width="24" height="24"><div className="pg-ic"><Icon name={icon} size={24} /></div></foreignObject>
      <text y="56" textAnchor="middle" className="pg-label">{label}</text>
    </g>
  );
}

export function ProductGraphic({ kind, label }: { kind: Graphic; label: string }) {
  return (
    <div className="pg" role="img" aria-label={label}>
      <svg viewBox="0 0 360 260" aria-hidden="true">
        <defs>
          <linearGradient id="pg-line" x1="0" x2="1"><stop offset="0" stopColor="#5b4cf5" /><stop offset="1" stopColor="#2bd9a8" /></linearGradient>
        </defs>
        {kind === 'order-flow' && <>
          <path d="M60 130 C 120 40, 180 40, 180 130 S 240 220, 300 130" className="pg-path" />
          <Node x={60} y={130} icon="store" label="Restaurant" tone="#5b4cf5" />
          <Node x={180} y={130} icon="pin" label="Rider" tone="#0f5f6e" />
          <Node x={300} y={130} icon="user" label="You" tone="#2bd9a8" />
          <circle r="7" fill="#d4ff3f" className="pg-runner" style={{ offsetPath: `path('M60 130 C 120 40, 180 40, 180 130 S 240 220, 300 130')`, animationDuration: '4s' }} />
        </>}
        {kind === 'route' && <>
          <path d="M40 210 L110 210 L110 120 L220 120 L220 50 L320 50" className="pg-path" />
          <Node x={40} y={190} icon="user" label="Pickup" tone="#5b4cf5" />
          <Node x={320} y={70} icon="pin" label="Drop" tone="#2bd9a8" />
          <circle r="8" fill="#d4ff3f" className="pg-runner" style={{ offsetPath: `path('M40 210 L110 210 L110 120 L220 120 L220 50 L320 50')`, animationDuration: '5s' }} />
          <g transform="translate(150 175)"><rect x="-58" y="-18" width="116" height="36" rx="18" className="pg-chip" /><text textAnchor="middle" y="5" className="pg-chip-t">Upfront fare</text></g>
        </>}
        {kind === 'kitchen' && <>
          {['New', 'Accepted', 'Preparing', 'Ready'].map((t, i) => (
            <g key={t} transform={`translate(${45 + i * 90} 120)`} className="pg-step" style={{ animationDelay: `${i * 0.8}s` }}>
              <rect x="-38" y="-40" width="76" height="80" rx="16" className="pg-card" />
              <text textAnchor="middle" y="6" className="pg-card-t">{t}</text>
            </g>
          ))}
          <path d="M83 120 H97 M173 120 H187 M263 120 H277" className="pg-path pg-path--short" />
          <text x="180" y="215" textAnchor="middle" className="pg-label">Every order, step by step</text>
        </>}
        {kind === 'rider' && <>
          <path d="M50 200 C 110 200, 110 70, 180 70 S 250 200, 310 200" className="pg-path" />
          <Node x={50} y={185} icon="store" label="Pickup" tone="#5b4cf5" />
          <Node x={310} y={185} icon="user" label="Drop" tone="#2bd9a8" />
          <circle r="8" fill="#d4ff3f" className="pg-runner" style={{ offsetPath: `path('M50 200 C 110 200, 110 70, 180 70 S 250 200, 310 200')`, animationDuration: '4.5s' }} />
          <g transform="translate(180 30)"><rect x="-70" y="-18" width="140" height="36" rx="18" className="pg-chip" /><text textAnchor="middle" y="5" className="pg-chip-t">Paid twice a week</text></g>
        </>}
        {kind === 'driver' && <>
          <g transform="translate(180 120)">
            <circle r="80" className="pg-ring" />
            <circle r="56" className="pg-ring pg-ring--2" />
            <rect x="-90" y="-30" width="180" height="60" rx="18" className="pg-card pg-card--pop" />
            <text textAnchor="middle" y="-4" className="pg-card-t">New ride request</text>
            <text textAnchor="middle" y="16" className="pg-chip-t pg-accept">Tap to accept</text>
          </g>
          <text x="180" y="240" textAnchor="middle" className="pg-label">Real-time bookings</text>
        </>}
      </svg>
    </div>
  );
}

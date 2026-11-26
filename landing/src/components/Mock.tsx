// Purpose-built interface illustrations. They show how a screen is laid out using icons and neutral
// placeholder bars only — no invented people, messages, counts or earnings.
import { Icon } from './Icon';

export type MockKind = 'hush' | 'hoods' | 'loops' | 'personas' | 'privacy' | 'vault' | 'echo' | 'dial' | 'blinks';

const Bar = ({ w = 70, tone = 'soft' }: { w?: number; tone?: 'soft' | 'strong' | 'on' }) => <span className={`mk-bar mk-bar--${tone}`} style={{ width: `${w}%` }} />;
const Dot = ({ c }: { c: string }) => <span className="mk-dot" style={{ background: c }} />;
const Toggle = ({ on }: { on?: boolean }) => <span className={`mk-toggle ${on ? 'is-on' : ''}`} />;

function Body({ kind }: { kind: MockKind }) {
  switch (kind) {
    case 'hush':
      return (
        <>
          <div className="mk-head"><Icon name="hush" size={18} /><b>Hush</b><span className="mk-chip">Requests</span></div>
          <div className="mk-chips"><span className="mk-chip is-on">All</span><span className="mk-chip">Friends</span><span className="mk-chip">Family</span></div>
          {['#0f5f6e', '#2bd9a8', '#5b4cf5'].map((c, i) => <div key={c} className="mk-row"><Dot c={c} /><div className="mk-col"><Bar w={55 - i * 8} tone="strong" /><Bar w={80 - i * 12} /></div></div>)}
          <div className="mk-bubble mk-bubble--in"><Bar w={90} /><Bar w={60} /></div>
          <div className="mk-bubble mk-bubble--out"><Bar w={85} tone="on" /></div>
          <div className="mk-bubble mk-bubble--in mk-voice"><Icon name="echo" size={14} /><span className="mk-wave" /></div>
          <div className="mk-compose"><Bar w={60} /><span className="mk-send"><Icon name="arrow" size={14} /></span></div>
        </>
      );
    case 'hoods':
      return (
        <>
          <div className="mk-head"><Icon name="hoods" size={18} /><b>Hoods</b><span className="mk-chip">+ New</span></div>
          <div className="mk-card mk-card--notice"><Icon name="megaphone" size={16} /><div className="mk-col"><Bar w={70} tone="strong" /><Bar w={90} /></div></div>
          <div className="mk-chips"><span className="mk-chip is-on"># general</span><span className="mk-chip"># events</span><span className="mk-chip"># help</span></div>
          {[0, 1, 2].map(i => <div key={i} className="mk-row"><Dot c={['#ffc23d', '#a99bff', '#2bd9a8'][i]} /><div className="mk-col"><Bar w={45} tone="strong" /><Bar w={85 - i * 10} /></div></div>)}
          <div className="mk-card"><Icon name="shield" size={16} /><div className="mk-col"><Bar w={60} tone="strong" /><Bar w={40} /></div><Toggle on /></div>
        </>
      );
    case 'loops':
      return (
        <>
          <div className="mk-head"><Icon name="loops" size={18} /><b>Loop Lab</b></div>
          <div className="mk-chips"><span className="mk-chip is-on">Testing</span><span className="mk-chip">Released</span><span className="mk-chip">Archived</span></div>
          {[0.78, 0.62, 0.9].map((v, i) => (
            <div key={i} className="mk-card"><span className="mk-thumb" style={{ background: ['#5b4cf5', '#2bd9a8', '#0f5f6e'][i] }} /><div className="mk-col"><Bar w={70} tone="strong" /><Bar w={50} /></div><span className="mk-ring" style={{ ['--v' as string]: v }} /></div>
          ))}
        </>
      );
    case 'personas':
      return (
        <>
          <div className="mk-head"><Icon name="persona" size={18} /><b>Personas</b></div>
          {[['globe', 'Public face', true], ['wellbeing', 'Inner circle', true], ['store', 'Work face', false]].map(([ic, t, on]) => (
            <div key={String(t)} className="mk-card"><span className="mk-ic"><Icon name={String(ic)} size={16} /></span><div className="mk-col"><b className="mk-t">{String(t)}</b><Bar w={70} /></div><Toggle on={Boolean(on)} /></div>
          ))}
          <div className="mk-btn">Save Personas</div>
        </>
      );
    case 'privacy':
      return (
        <>
          <div className="mk-head"><Icon name="shield" size={18} /><b>Privacy</b></div>
          {['Private profile', 'Who can message you', 'Show last seen', 'Read receipts', 'Two-step sign-in'].map((t, i) => (
            <div key={t} className="mk-card"><div className="mk-col"><b className="mk-t">{t}</b></div><Toggle on={i % 2 === 1} /></div>
          ))}
          <div className="mk-btn mk-btn--ghost"><Icon name="download" size={14} /> Download my data</div>
        </>
      );
    case 'vault':
      return (
        <>
          <div className="mk-head"><Icon name="vault" size={18} /><b>Vault</b><Icon name="lock" size={16} /></div>
          <div className="mk-grid">{['#5b4cf5', '#2bd9a8', '#0f5f6e', '#a99bff', '#ffc23d', '#17171f'].map(c => <span key={c} style={{ background: c }} />)}</div>
          <div className="mk-card"><Icon name="lock" size={16} /><div className="mk-col"><Bar w={65} tone="strong" /><Bar w={45} /></div></div>
        </>
      );
    case 'echo':
      return (
        <>
          <div className="mk-thumb mk-thumb--hero" />
          {[0, 1, 2].map(i => <div key={i} className="mk-row"><Dot c={['#7c6cff', '#2bd9a8', '#ffc23d'][i]} /><span className="mk-wave mk-wave--long" /><small className="mk-t">0:{['08', '05', '10'][i]}</small></div>)}
          <div className="mk-btn"><Icon name="echo" size={14} /> Hold to Echo</div>
        </>
      );
    case 'dial':
      return (
        <>
          <div className="mk-head"><Icon name="dial" size={18} /><b>Feed Dial</b></div>
          {['Friends', 'Creators', 'Nearby', 'Fresh'].map((t, i) => (
            <div key={t} className="mk-card mk-card--stack"><b className="mk-t">{t}</b><span className="mk-slider"><span style={{ width: `${[80, 55, 35, 65][i]}%` }} /></span></div>
          ))}
        </>
      );
    case 'blinks':
      return (
        <>
          <div className="mk-rings">{['#5b4cf5', '#2bd9a8', '#ffc23d', '#a99bff'].map(c => <span key={c} style={{ borderColor: c }} />)}</div>
          <div className="mk-thumb mk-thumb--tall" />
          <div className="mk-compose"><Bar w={55} /><span className="mk-send"><Icon name="arrow" size={14} /></span></div>
        </>
      );
  }
}

export function Mock({ kind, label, className = '' }: { kind: MockKind; label: string; className?: string }) {
  return (
    <div className={`phone mock ${className}`} role="img" aria-label={label}>
      <div className="mk-screen" aria-hidden="true"><Body kind={kind} /></div>
    </div>
  );
}

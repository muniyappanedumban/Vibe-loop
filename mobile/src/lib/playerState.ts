// R179 in-app player (features.inAppPlayer, OFF): what the one player shows, as a pure reducer. The component (MediaPlayer) feeds
// it the expo-video events and draws from it; tapping another video sends `load`, so one player is reused, never a second one.
// Quality (HLS renditions) is lib/stream.ts's useStream/useQuality, shared with VideoClip; captions are the post's own (VideoClip's CaptionView).
export type Source = { uri: string; poster?: string | null; hasCaptions?: boolean };
export type Status = 'idle' | 'loading' | 'ready' | 'playing' | 'paused' | 'ended' | 'error';
export type State = {
  source: Source | null; status: Status; position: number; length: number; muted: boolean; speed: number;
  captions: boolean; fullscreen: boolean; pip: boolean; error: string | null; tries: number;
};
export const SPEEDS = [0.5, 0.75, 1, 1.25, 1.5, 2] as const;
export const SEEK_STEP = 10;
export const MAX_TRIES = 3;

export const initial: State = { source: null, status: 'idle', position: 0, length: 0, muted: false, speed: 1, captions: false, fullscreen: false, pip: false, error: null, tries: 0 };

export type Action =
  | { t: 'load'; source: Source; startAt?: number } | { t: 'ready'; duration: number } | { t: 'play' } | { t: 'pause' } | { t: 'toggle' }
  | { t: 'time'; position: number } | { t: 'seek'; to: number } | { t: 'skip'; by: number } | { t: 'ended' }
  | { t: 'mute'; on?: boolean } | { t: 'speed'; to: number } | { t: 'captions'; on?: boolean }
  | { t: 'fullscreen'; on?: boolean } | { t: 'pip'; on: boolean } | { t: 'error'; message: string } | { t: 'retry' } | { t: 'close' };

const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));
const end = (s: State) => (s.length > 0 ? s.length : Number.MAX_SAFE_INTEGER);

export function reduce(s: State, a: Action): State {
  switch (a.t) {
    case 'load':      // another video in the same player: everything about the old one goes, the person's sound stays; speed starts at 1x (a pick is for one video: owner bug 12 Dec, 0.5x stuck)
      return { ...initial, muted: s.muted, speed: 1, fullscreen: s.fullscreen, captions: s.captions && !!a.source.hasCaptions, source: a.source, status: 'loading', position: Math.max(0, a.startAt ?? 0) };
    case 'ready': return s.status === 'loading' ? { ...s, status: 'ready', length: Math.max(0, a.duration || 0), position: clamp(s.position, 0, Math.max(0, a.duration || 0) || s.position), error: null } : { ...s, length: Math.max(0, a.duration || 0) };
    case 'play': return s.source && s.status !== 'error' && s.status !== 'loading' ? { ...s, status: 'playing', position: s.status === 'ended' ? 0 : s.position } : s;
    case 'pause': return s.status === 'playing' ? { ...s, status: 'paused' } : s;
    case 'toggle': return reduce(s, { t: s.status === 'playing' ? 'pause' : 'play' });
    case 'time': return s.source ? { ...s, position: clamp(a.position, 0, end(s)) } : s;
    case 'seek': return s.source && s.status !== 'error' ? { ...s, position: clamp(a.to, 0, end(s)), status: s.status === 'ended' ? 'paused' : s.status } : s;
    case 'skip': return reduce(s, { t: 'seek', to: s.position + a.by });
    case 'ended': return s.source ? { ...s, status: 'ended', position: s.length || s.position } : s;
    case 'mute': return { ...s, muted: a.on ?? !s.muted };
    case 'speed': return (SPEEDS as readonly number[]).includes(a.to) ? { ...s, speed: a.to } : s;
    case 'captions': { const on = a.on ?? !s.captions; return on && !s.source?.hasCaptions ? s : { ...s, captions: on }; }
    case 'fullscreen': return { ...s, fullscreen: a.on ?? !s.fullscreen };
    case 'pip': return { ...s, pip: a.on };
    case 'error': return s.source ? { ...s, status: 'error', error: a.message || 'error', tries: s.tries + 1 } : s;
    case 'retry': return s.status === 'error' && s.tries < MAX_TRIES ? { ...s, status: 'loading', error: null } : s;
    case 'close': return { ...initial, muted: s.muted, speed: 1 };
  }
}

/** m:ss or h:mm:ss for the progress bar. */
export const clock = (sec: number) => {
  const t = Math.max(0, Math.floor(sec || 0)), h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), x = String(t % 60).padStart(2, '0');
  return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`;
};

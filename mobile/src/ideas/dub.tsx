// Another voice for a video (ideas26 #5, dubTracks, OFF). The picture stays the video's own; its sound is muted and this track follows its time.
import { useEffect } from 'react';
import { useAudioPlayer } from 'expo-audio';
import { create } from 'zustand';
import { clipSource, showUrl } from '../lib/showUrl';

/** The video's address -> the voice chosen for it. Kept until the app closes; nothing chosen = the original. */
export const useDub = create<{ by: Record<string, string> }>(() => ({ by: {} }));
export const chooseDub = (uri: string, url: string | null) => useDub.setState(s => { const by = { ...s.by }; if (url) by[uri] = url; else delete by[uri]; return { by }; });

export function DubSound({ url, video, playing, muted }: { url: string; video: any; playing: boolean; muted: boolean }) {
  const p = useAudioPlayer(clipSource(showUrl(url) ?? url));
  useEffect(() => { try { p.muted = muted; } catch {} }, [p, muted]);
  useEffect(() => {
    const step = () => { try { const at = video.currentTime ?? 0; const run = playing && video.playing !== false; if (Math.abs((p.currentTime ?? 0) - at) > 0.35) p.seekTo(at); if (run && !p.playing) p.play(); if (!run && p.playing) p.pause(); } catch {} };
    step(); const t = setInterval(step, 500); return () => { clearInterval(t); try { p.pause(); } catch {} };
  }, [p, video, playing]);
  return null;
}

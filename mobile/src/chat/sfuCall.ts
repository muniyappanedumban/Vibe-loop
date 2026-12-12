// #298 group calls above 6 people: the self-hosted media server (LiveKit SFU) instead of mesh, web build only for now.
// Uses livekit-client, already in package.json for Glow Live (#97/#288). Token comes from POST /calls/group/{id}/token, whose
// canPublishSources follow the host's permissions, so the server, not this file, decides what may be sent.
// Native apps need @livekit/react-native (a native module and a new dev build), so they get a plain notice for now.
import { Platform } from 'react-native';
import { call } from '../lib/api';

export const sfuSupported = () => Platform.OS === 'web' && typeof (globalThis as any).RTCPeerConnection === 'function';

export type CallBackground = 'none' | 'blur' | { image: string };
/** Only browsers that can process camera frames (insertable streams or OffscreenCanvas) can blur. */
export async function backgroundWorks(): Promise<boolean> { if (!sfuSupported()) return false; try { const P: any = await import('@livekit/track-processors'); return !!P.supportsBackgroundProcessors?.(); } catch { return false; } }
export type SfuPeer = { id: string; video: MediaStream | null; screen: MediaStream | null; muted: boolean };
export type SfuHandle = {
  leave: () => Promise<void>;
  setMic: (on: boolean) => Promise<void>;
  setCam: (on: boolean) => Promise<void>;
  setScreen: (on: boolean) => Promise<void>;
  /** Decision 12 (features.callBackground, OFF): blur or replace what's behind me, in this browser (@livekit/track-processors). */
  setBackground: (b: CallBackground) => Promise<void>;
};

/** Join the call's SFU room. onPeers is called with the current remote people whenever tracks come and go. */
export async function joinSfu(callId: string, media: 'audio' | 'video', onPeers: (p: SfuPeer[]) => void, onEnd: (why: string) => void): Promise<SfuHandle> {
  if (!sfuSupported()) throw new Error('Calls with more than 6 people work in the web app for now. Open VibeLoop on the web to join.');
  const t = await call<{ url: string; token: string; sources: string[] }>('POST', `/calls/group/${callId}/token`);
  const LK: any = await import('livekit-client');
  const room = new LK.Room({ adaptiveStream: true, dynacast: true });
  const audioEls = new Map<string, HTMLMediaElement>();
  const peers = new Map<string, SfuPeer>();
  const emit = () => onPeers([...peers.values()]);
  const peer = (id: string) => { let p = peers.get(id); if (!p) { p = { id, video: null, screen: null, muted: false }; peers.set(id, p); } return p; };

  room.on(LK.RoomEvent.TrackSubscribed, (track: any, pub: any, part: any) => {
    const p = peer(part.identity);
    if (track.kind === 'audio') {
      const el = track.attach(); el.style.display = 'none'; (globalThis as any).document?.body?.appendChild(el); audioEls.set(track.sid, el);
    } else if (track.kind === 'video') {
      const ms = new MediaStream([track.mediaStreamTrack]);
      if (pub.source === LK.Track.Source.ScreenShare) p.screen = ms; else p.video = ms;
    }
    emit();
  });
  room.on(LK.RoomEvent.TrackUnsubscribed, (track: any, pub: any, part: any) => {
    const p = peers.get(part.identity);
    if (track.kind === 'audio') { const el = audioEls.get(track.sid); track.detach(); el?.remove(); audioEls.delete(track.sid); }
    else if (p) { if (pub.source === LK.Track.Source.ScreenShare) p.screen = null; else p.video = null; }
    emit();
  });
  room.on(LK.RoomEvent.TrackMuted, (pub: any, part: any) => { if (pub.kind === 'audio' && part.identity) { peer(part.identity).muted = true; emit(); } });
  room.on(LK.RoomEvent.TrackUnmuted, (pub: any, part: any) => { if (pub.kind === 'audio' && part.identity) { peer(part.identity).muted = false; emit(); } });
  room.on(LK.RoomEvent.ParticipantDisconnected, (part: any) => { peers.delete(part.identity); emit(); });
  // The host removed us, or turned a permission off (server kicks so we re-join with a narrower token): say why.
  room.on(LK.RoomEvent.Disconnected, () => { audioEls.forEach(el => el.remove()); audioEls.clear(); onEnd('Disconnected from the media server'); });

  await room.connect(t.url, t.token);
  const can = (s: string) => t.sources.includes(s);
  if (can('microphone')) await room.localParticipant.setMicrophoneEnabled(true);
  if (media === 'video' && can('camera')) await room.localParticipant.setCameraEnabled(true).catch(() => {});
  return {
    leave: async () => { await room.disconnect(); },
    setMic: async on => { if (on && !can('microphone')) throw new Error('The host turned your mic off'); await room.localParticipant.setMicrophoneEnabled(on); },
    setCam: async on => { if (on && !can('camera')) throw new Error('The host turned your camera off'); await room.localParticipant.setCameraEnabled(on); },
    setScreen: async on => { if (on && !can('screen_share')) throw new Error('Ask the host to allow screen share'); await room.localParticipant.setScreenShareEnabled(on); },
    setBackground: async b => {
      const track: any = room.localParticipant.getTrackPublication?.(LK.Track.Source.Camera)?.track; if (!track) throw new Error('Turn your camera on first');
      if (b === 'none') { await track.stopProcessor?.(); return; }
      const P: any = await import('@livekit/track-processors'); if (!P.supportsBackgroundProcessors?.()) throw new Error('This browser can\'t change the background');
      await track.setProcessor(b === 'blur' ? P.BackgroundBlur(12) : P.VirtualBackground(b.image));      // frames are changed here, in this browser; nothing extra is sent
    },
  };
}

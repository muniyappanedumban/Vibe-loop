// The picture and the sound of a call. The phone app plays the sound by itself; a browser plays only what is put in an element.
import React, { useEffect, useRef } from 'react';
import { Platform, View, type StyleProp, type ViewStyle } from 'react-native';
const web = Platform.OS === 'web';
const RTCView: any = web ? null : (() => { try { return require('react-native-webrtc').RTCView; } catch { return null; } })();
export const callVideoWorks = web || !!RTCView;

function Element({ tag, stream, fit, mirror }: { tag: 'video' | 'audio'; stream: any; fit?: string; mirror?: boolean }) {
  const el = useRef<any>(null);
  useEffect(() => {
    const e = el.current; if (!e) return; e.muted = tag === 'video'; if (e.srcObject !== stream) e.srcObject = stream;
    let again: (() => void) | null = null; const play = () => Promise.resolve(e.play?.());
    play().catch(() => { again = () => { play().catch(() => {}); }; document.addEventListener('pointerdown', again, { once: true }); });   // some browsers want a tap before there is sound
    return () => { if (again) document.removeEventListener('pointerdown', again); e.srcObject = null; };
  }, [stream]);
  return React.createElement(tag, { ref: el, autoPlay: true, playsInline: true, muted: tag === 'video', 'aria-hidden': true,
    style: tag === 'video' ? { position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fit, transform: mirror ? 'scaleX(-1)' : undefined } : { display: 'none' } });
}
/** Never makes sound: the sound has its own element, so it goes on when the picture is off. */
export function CallVideo({ stream, style, fit = 'cover', mirror }: { stream: any; style?: StyleProp<ViewStyle>; fit?: 'cover' | 'contain'; mirror?: boolean }) {
  if (web) return <View style={style} pointerEvents="none"><Element tag="video" stream={stream} fit={fit} mirror={mirror} /></View>;
  return RTCView ? <RTCView streamURL={stream.toURL()} style={style} objectFit={fit} mirror={mirror} /> : null;
}
export const CallSound = ({ stream }: { stream: any }) => (web && stream ? <Element tag="audio" stream={stream} /> : null);

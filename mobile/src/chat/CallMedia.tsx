// The picture and the sound of a call. The phone app plays the sound by itself; a browser plays only what is put in an element.
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Platform, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import { t as $t } from '../lib/config';
const web = Platform.OS === 'web';
const RTCView: any = web ? null : (() => { try { return require('react-native-webrtc').RTCView; } catch { return null; } })();
export const callVideoWorks = web || !!RTCView;

function Element({ tag, stream, fit, mirror, onWait, level = 1 }: { tag: 'video' | 'audio'; stream: any; /** loudness, 0 to 1 */ level?: number; fit?: string; mirror?: boolean; onWait?: (waiting: boolean) => void }) {
  const el = useRef<any>(null);
  useEffect(() => {
    const e = el.current; if (!e) return; e.muted = tag === 'video'; if (e.srcObject !== stream) e.srcObject = stream;
    let gone = false; const TAPS = ['click', 'touchend'];   // the taps a browser counts; capture, because the app's buttons stop a click on its way up
    const stop = () => TAPS.forEach(t => document.removeEventListener(t, play, true));
    function play() {   // some browsers want a tap before there is sound: each tap tries again until it plays
      Promise.resolve(e.play?.()).then(() => { stop(); if (!gone) onWait?.(false); })
        .catch(err => { if (gone || err?.name !== 'NotAllowedError') return; TAPS.forEach(t => document.addEventListener(t, play, true)); onWait?.(true); });
    }
    play();
    return () => { gone = true; stop(); e.srcObject = null; onWait?.(false); };
  }, [stream]);
  useEffect(() => { if (el.current && tag === 'audio') el.current.volume = Math.max(0, Math.min(1, level)); }, [level, stream]);
  return React.createElement(tag, { ref: el, autoPlay: true, playsInline: true, muted: tag === 'video', 'aria-hidden': true,
    style: tag === 'video' ? { position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: fit, transform: mirror ? 'scaleX(-1)' : undefined } : { display: 'none' } });
}
/** Never makes sound: the sound has its own element, so it goes on when the picture is off. */
export function CallVideo({ stream, style, fit = 'cover', mirror }: { stream: any; style?: StyleProp<ViewStyle>; fit?: 'cover' | 'contain'; mirror?: boolean }) {
  if (web) return <View style={style} pointerEvents="none"><Element tag="video" stream={stream} fit={fit} mirror={mirror} /></View>;
  return RTCView ? <RTCView streamURL={stream.toURL()} style={style} objectFit={fit} mirror={mirror} /> : null;
}
export function CallSound({ stream, level }: { stream: any; level?: number }) {
  const [wait, setWait] = useState(false); if (!web || !stream) return null;
  return <><Element tag="audio" stream={stream} onWait={setWait} level={level} />{wait ? <View pointerEvents="none" style={{ position: 'absolute', top: 8, left: 8, right: 8, zIndex: 2, alignItems: 'center' }}>
    <Text accessibilityRole="alert" style={{ color: '#fff', backgroundColor: 'rgba(0,0,0,.7)', borderRadius: 10, paddingHorizontal: vsp(10), paddingVertical: vsp(6), overflow: 'hidden' }}>{$t("app.chat.CallMedia.tap_to_hear", "Tap anywhere to hear the call")}</Text></View> : null}</>;
}

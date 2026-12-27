/* One camera in every place (features.snapFirst, OFF; lib/snapShot.ts): stands once at the top of the app and opens over whatever is on the screen,
   also over a sheet, when a page asks for a photo or a video. Closed without taking: the page gets nothing, as when the phone's camera was closed. */
import React, { useEffect, useState } from 'react';
import { Platform, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { answerShot, shotModes, useShot } from '../lib/snapShot';
import type { SnapMode } from '../lib/snapFirst';
import { SnapCameraView } from './SnapCamera';
import { useToast } from './UI';

const FILM = Platform.OS !== 'web';
export function SnapShotHost() {
  const open = useShot(s => s.open); const { toast, show } = useToast(); const [mode, setMode] = useState<SnapMode>('photo');
  useEffect(() => { useShot.setState({ host: true }); return () => { const o = useShot.getState().open; useShot.setState({ host: false }); if (o) answerShot(o.n, null); }; }, []);
  useEffect(() => { if (open) setMode(shotModes(open.allow, FILM)[0]); }, [open?.n]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!open) return null;
  const close = () => answerShot(open.n, null);
  return <MoModal visible transparent={false} animationType="fade" statusBarTranslucent onRequestClose={close}>
    <View style={{ flex: 1, backgroundColor: '#0E0B14' }}>
      <SnapCameraView key={open.n} focused navigation={null} live={false} plain noLenses selfie={open.front} maxSec={open.maxSec} modes={shotModes(open.allow, FILM)} mode={mode} onMode={setMode} look="none" onLook={() => {}} show={show} onClose={close}
        onTaken={f => answerShot(open.n, { uri: f.uri, kind: f.kind, width: f.width, height: f.height, durationSec: f.durationSec })} />{toast}</View>
  </MoModal>;
}

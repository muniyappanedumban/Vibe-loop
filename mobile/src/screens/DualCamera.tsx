import { vsp } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Screen, Header, Card, Btn, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { T, S } from '../theme/tokens';
import { CameraReady, chooseLook, handPair, type DualLook } from '../lib/dual';
import { useEngineValues } from '../lib/socialEngines';
import { Chip } from '../components/UI';

const wait = (ms: number) => new Promise(r => setTimeout(r, ms));

/** Back camera, then front camera, with one tap. The two photos open in Create; nothing is uploaded here. */
export function DualCamera({ navigation }: any) {
  const on = useConfig(c => c.cfg.features.dualCamera === true); const ins = useSafeAreaInsets(); const { toast, show } = useToast();
  const [perm, ask] = useCameraPermissions(); const [facing, setFacing] = useState<'back' | 'front'>('back'); const [busy, setBusy] = useState(false);
  const twoWay = useConfig(c => (c.cfg.features as any).twoWayPhoto === true); const own = useEngineValues('twoWayPhoto'); const [shape, setShape] = useState<DualLook['shape']>(own.twoShape as DualLook['shape']); const cam = useRef<CameraView>(null); const ready = useRef(new CameraReady()); const alive = useRef(true); const taking = useRef(false);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const take = async () => {
    if (taking.current) return; taking.current = true; setBusy(true);
    try {
      const back = await cam.current?.takePictureAsync({ quality: 0.85 }); if (!alive.current) return;
      const turned = ready.current.wait(); setFacing('front'); await turned; await wait(350); if (!alive.current) return;   // a moment for the light to settle
      const front = await cam.current?.takePictureAsync({ quality: 0.85 }); if (!alive.current) return;
      if (!back?.uri || !front?.uri) throw new Error('no photo');
      chooseLook(twoWay ? { shape } : null); handPair([back.uri, front.uri]); navigation.navigate('NewPost', { mode: 'post', fromDual: Date.now() });
    } catch { if (alive.current) show('That didn’t work. Try again.', 'err'); }
    finally { taking.current = false; if (alive.current) { setFacing('back'); setBusy(false); } }
  };
  if (!on || !perm?.granted) return (
    <Screen>
      <Header title={$t("app.screens.DualCamera.title", "Front and back")} />
      <Card><Text style={T.body}>{on ? $t("app.screens.DualCamera.allow_why", "LoopVib needs the camera to take the two photos. You see them before anything is posted.") : $t("app.screens.DualCamera.off", "This isn’t available right now.")}</Text>
        {on ? <Btn title={$t("app.screens.DualCamera.allow", "Allow the camera")} icon="camera" style={{ marginTop: S.md }} onPress={() => { ask(); }} /> : null}</Card>
    </Screen>);
  return (
    <View style={{ flex: 1, backgroundColor: '#000' }}>
      <CameraView ref={cam} style={StyleSheet.absoluteFill} facing={facing} onCameraReady={() => ready.current.ready()} />
      <Pressable onPress={() => navigation.goBack()} accessibilityRole="button" accessibilityLabel={$t("app.screens.DualCamera.close", "Close")} style={[st.round, { position: 'absolute', top: ins.top + 10, left: 16 }]}><Icon name="close" size={22} color="#fff" /></Pressable>
      <View style={{ position: 'absolute', left: 16, right: 16, bottom: ins.bottom + 30, alignItems: 'center', gap: 14 }}>
        <Text accessibilityLiveRegion="polite" style={st.say}>{!busy ? $t("app.screens.DualCamera.hint", "Takes the back camera first, then you") : facing === 'front' ? $t("app.screens.DualCamera.now_you", "Now you: look at the phone") : $t("app.screens.DualCamera.hold", "Hold still")}</Text>
        {twoWay && !busy ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{([['rounded', $t('app.screens.DualCamera.rounded', 'Rounded')], ['circle', $t('app.screens.DualCamera.circle', 'Circle')], ['heart', $t('app.screens.DualCamera.heart', 'Heart')]] as const).map(([k, l]) => <Chip key={k} label={l} active={shape === k} onPress={() => setShape(k)} />)}</View> : null}
        <Pressable onPress={take} disabled={busy} accessibilityRole="button" accessibilityState={{ disabled: busy, busy }} accessibilityLabel={$t("app.screens.DualCamera.take", "Take both photos")} style={[st.shutter, busy && { opacity: 0.4 }]} />
      </View>
      {toast}
    </View>
  );
}
const st = liveSheet(() => StyleSheet.create({
  round: { width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(0,0,0,.5)', alignItems: 'center', justifyContent: 'center' },
  say: { color: '#fff', fontWeight: '700', textAlign: 'center', backgroundColor: 'rgba(0,0,0,.5)', paddingHorizontal: vsp(14), paddingVertical: vsp(8), borderRadius: 14, overflow: 'hidden' },
  shutter: { width: 76, height: 76, borderRadius: 38, backgroundColor: '#fff', borderWidth: 6, borderColor: 'rgba(255,255,255,.45)' },
}));

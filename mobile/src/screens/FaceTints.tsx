/* Face tints (owner 5 Dec: build with admin ON/OFF; tab vibeloop6): the front camera with drawn tints that follow your face.
   Faces are found on the phone (ML Kit through react-native-vision-camera-face-detector); nothing about a face leaves the phone.
   features.faceLenses + each tint's own switch (faceLens_<id>), strict OFF. Needs a development build: Expo Go has no camera module. */
import { useLowEdge } from '../lib/lowEdge';
import React, { useState } from 'react';
import { useShallow } from 'zustand/react/shallow';
import { StyleSheet, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { Camera, type Face as Detected } from 'react-native-vision-camera-face-detector';
import { useCameraDevice, useCameraPermission } from 'react-native-vision-camera';
import { t as $t, useConfig } from '../lib/config';
import { fromDetector, offered, type Face, type LensId } from '../lib/faceLens';
import { FaceLensLayer } from '../components/FaceLensLayer';
import { Btn, Chip, Header, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { useLens30 } from '../lib/lensList';
import { LensCamera } from './LensCamera';
import { S, T } from '../theme/tokens';

const NAMES: Record<LensId, string> = { shades: 'Shades', crown: 'Crown', catEars: 'Cat ears', bindi: 'Bindi', moustache: 'Moustache', halo: 'Halo', flowerCrown: 'Flower crown', stars: 'Stars', laceMask: 'Lace mask', sugarSkull: 'Painted face', roseCrown: 'Gold roses', tiger: 'Tiger' };

/** The one lens screen: the 30 lenses of 26 Dec when they are on, else the 12 drawn tints. */
export function FaceTints({ navigation, route }: any) { const list = useLens30(); return list.length ? <LensCamera navigation={navigation} list={list} start={route?.params?.lens} to={route?.params?.mode} /> : <DrawnTints />; }

function DrawnTints() {
  const low = useLowEdge(40);
  const have = useConfig(useShallow(s => offered(s.cfg.features))); const focused = useIsFocused();
  const perm = useCameraPermission(); const device = useCameraDevice('front'); const [lens, setLens] = useState<LensId | null>(null); const [faces, setFaces] = useState<Face[]>([]);
  if (!have.length) return <Screen><Header title={$t("app.screens.FaceTints.title", "Face tints")} /><OffNote text={$t("app.screens.FaceTints.off", "Face tints aren't available right now.")} of={['faceLenses']} /></Screen>;
  if (!perm.hasPermission) return <Screen><Header title={$t("app.screens.FaceTints.title", "Face tints")} />
    <Text style={T.body}>{$t("app.screens.FaceTints.why_camera", "Face tints use your front camera. Your face is found on this phone only and is never sent anywhere.")}</Text>
    <Btn title={$t("app.screens.FaceTints.allow", "Allow camera")} onPress={() => { perm.requestPermission().catch(() => {}); }} style={{ marginTop: S.md }} /></Screen>;
  if (!device) return <Screen><Header title={$t("app.screens.FaceTints.title", "Face tints")} /><Text style={T.small}>{$t("app.screens.FaceTints.no_camera", "No front camera found on this phone.")}</Text></Screen>;
  const cur = lens && have.includes(lens) ? lens : have[0];
  return <View style={{ flex: 1, backgroundColor: '#000' }}>
    <Camera style={StyleSheet.absoluteFill} device={device} isActive={focused} cameraFacing="front" autoMode runLandmarks performanceMode="fast"
      onFacesDetected={(fs: Detected[]) => setFaces(fs.map(f => fromDetector(f as any)))} onError={() => setFaces([])} />
    <FaceLensLayer lens={cur} faces={faces} />
    <View style={{ position: 'absolute', left: 0, right: 0, bottom: low, flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: S.sm, paddingHorizontal: S.md }}>
      {have.map(l => <Chip key={l} label={$t(`app.screens.FaceTints.${l}`, NAMES[l])} active={cur === l} onPress={() => setLens(l)} />)}
    </View>
  </View>;
}

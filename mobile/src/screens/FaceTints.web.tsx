// Web: face tints need the phone camera and on-device face detection (react-native-vision-camera), which a browser does not have. Without this file the web build imports the camera package and starts on a blank page ("__fbBatchedBridgeConfig is not set").
import React from 'react';
import { Text } from 'react-native';
import { Header, Screen } from '../components/UI';
import { t as $t } from '../lib/config';
import { T } from '../theme/tokens';
export function FaceTints() {
  return <Screen><Header title={$t("app.screens.FaceTints.title", "Face tints")} /><Text style={T.small}>{$t("app.screens.FaceTints.phone_only", "Face tints work in the phone app only.")}</Text></Screen>;
}

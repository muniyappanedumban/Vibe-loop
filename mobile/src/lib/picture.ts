import { PixelRatio } from 'react-native';
import { useSession } from './api';
import { useConfig } from './config';
import { sizedUrl } from './sized';
/** The link to show a picture `side` points wide (its shorter side). */
export const picture = (uri: string, side: number) => (useConfig.getState().cfg.features.mediaSizes === true ? sizedUrl(uri, useSession.getState().apiUrl, side, PixelRatio.get()) : uri);

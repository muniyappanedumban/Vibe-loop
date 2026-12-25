// A picture in a small place (a tile of a grid, a row, a card). It asks for the smaller copy (features.mediaSizes, lib/sized) instead of the whole
// photo, and for the whole one only when the small one doesn't come. Found 26 Dec: the Media page of a chat and the profile tiles loaded 30 whole photos.
import React, { useState } from 'react';
import { Image, type ImageProps } from 'react-native';
import { picture } from '../lib/picture';
/** `side`: how wide the picture is on the screen, in points (its shorter side). */
export function SmallPic({ uri, side, onError, ...rest }: { uri: string; side: number } & Omit<ImageProps, 'source'>) {
  const [bad, setBad] = useState<string | null>(null); const small = picture(uri, side);
  return <Image accessibilityIgnoresInvertColors {...rest} source={{ uri: bad === small ? uri : small }} onError={e => { if (small !== uri && bad !== small) setBad(small); else onError?.(e); }} />;
}

import React, { useState } from 'react';
import { Image, View } from 'react-native';
import { SvgXml } from 'react-native-svg';
import { useConfig } from '../lib/config';
import { useReduceMotion } from '../lib/motion';
import { useSession } from '../lib/api';
import { vibemojiSvg } from '../lib/vibemoji';
import { pictureFor } from '../lib/vibemojiPicture';
const Drawn = React.memo(function Drawn({ id, size }: { id: number; size: number }) {
  const uid = React.useId().replace(/[^a-zA-Z0-9]/g, '');
  return <SvgXml xml={vibemojiSvg(id, uid)} width={size} height={size} />;
});
/** Staff's own picture over the drawn one: the drawn one stays until the picture is there, and if it never comes. */
function Own({ id, size, url }: { id: number; size: number; url: string }) {
  const api = useSession(s => s.apiUrl); const [there, setThere] = useState(false);
  return <View style={{ width: size, height: size }}>{there ? null : <Drawn id={id} size={size} />}
    <Image source={{ uri: api + url }} onLoad={() => setThere(true)} onError={() => setThere(false)} resizeMode="contain" accessible={false} style={{ position: 'absolute', left: 0, top: 0, width: size, height: size, opacity: there ? 1 : 0 }} /></View>;
}
function Pictured({ id, size, pictures }: { id: number; size: number; pictures: unknown }) {
  const url = pictureFor(pictures, id, useReduceMotion());
  return url ? <Own key={url} id={id} size={size} url={url} /> : <Drawn id={id} size={size} />;
}
export const VibeMoji = React.memo(function VibeMoji({ id, size = 32 }: { id: number; size?: number }) {
  const pictures = useConfig(s => (s.cfg as any).vibemojiPictures?.[String(id)] ? (s.cfg as any).vibemojiPictures : null);
  return pictures ? <Pictured id={id} size={size} pictures={pictures} /> : <Drawn id={id} size={size} />;
});

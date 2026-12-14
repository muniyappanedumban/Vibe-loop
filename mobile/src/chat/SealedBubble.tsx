// A photo/video message encrypted on the sender's phone (features.e2eeMedia): opened here, shown with the chat's own media bubble.
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { ChatMediaBubble } from './media';
import { openSealed } from './sealMedia';
import type { SealedFile } from './sealMediaCore';

function One({ f, caption, me, onOpen }: { f: SealedFile; caption?: string; me: boolean; onOpen: (uri: string, kind: 'image' | 'video') => void }) {
  const [uri, setUri] = useState<string | null | undefined>(undefined); const kind = f.mime.startsWith('video/') ? 'video' : 'image';
  useEffect(() => { let on = true; openSealed(f).then(u => { if (on) setUri(u); }); return () => { on = false; }; }, [f.url]);
  return <ChatMediaBubble att={{ url: uri ?? null, kind, mime: f.mime, durationSec: f.dur, size: f.size }} caption={caption} me={me}
    pending={!uri} failed={uri === undefined ? 'Opening…' : 'Can’t be opened on this phone'} onOpen={() => { if (uri) onOpen(uri, kind); }} onBroken={() => setUri(null)} />;
}
export function SealedBubble({ files, caption, me, onOpen }: { files: SealedFile[]; caption?: string; me: boolean; onOpen: (uri: string, kind: 'image' | 'video') => void }) {
  return <View style={{ gap: 6 }}>{files.map((f, i) => <One key={f.url} f={f} caption={i === files.length - 1 ? caption : undefined} me={me} onOpen={onOpen} />)}</View>;
}

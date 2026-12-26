// A photo, video, voice note or paper encrypted on the sender's phone (features.e2eeMedia): opened here, shown with the chat's own media bubble.
import React, { useEffect, useState } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { asFileName, saveFile } from '../lib/savePng';
import { Icon } from '../components/Icon';
import { CC } from './theme';
import { VoicePlayer } from './VoiceNote';
import { ChatMediaBubble } from './media';
import { openSealed } from './sealMedia';
import { SEALABLE_NOTES, type SealedFile } from './sealMediaCore';

const useOpened = (f: SealedFile) => { const [uri, setUri] = useState<string | null | undefined>(undefined); useEffect(() => { let on = true; openSealed(f).then(u => { if (on) setUri(u); }); return () => { on = false; }; }, [f.url]); return uri; };
const wait = (uri: string | null | undefined) => uri === undefined ? $t('app.chat.SealedBubble.opening', 'Opening…') : $t('app.chat.SealedBubble.cant_open', 'Can’t be opened on this phone');
function Note({ f, me }: { f: SealedFile; me: boolean }) {
  const uri = useOpened(f);
  return uri ? <VoicePlayer uri={uri} me={me} durationSec={f.dur} wave={f.wave} /> : <Text style={{ color: me ? '#fff' : CC.ink }}>{wait(uri)}</Text>;
}
// The ending comes from the kind of file, never from the sender's name for it ("bill.pdf.apk" is saved as a .pdf).
const ENDS: Record<string, string> = { 'application/pdf': 'pdf', 'text/plain': 'txt', 'application/msword': 'doc', 'application/vnd.ms-excel': 'xls', 'application/vnd.ms-powerpoint': 'ppt',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx', 'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx' };
async function base64Of(uri: string): Promise<string> {
  if (Platform.OS !== 'web') { const { File } = require('expo-file-system'); return await new File(uri).base64(); }
  const b = await (await fetch(uri)).blob(); return await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] ?? ''); r.onerror = () => no(r.error); r.readAsDataURL(b); });
}
function Paper({ f, me }: { f: SealedFile; me: boolean }) {
  const uri = useOpened(f), [said, setSaid] = useState(''); const ink = me ? '#fff' : CC.ink, end = ENDS[f.mime] ?? 'txt'; const name = asFileName(f.name.replace(/\.[^.]*$/, ''), 'file');
  const save = async () => { if (!uri) return; try { await saveFile(await base64Of(uri), name, end, f.mime); setSaid(''); } catch { setSaid($t('app.chat.SealedBubble.not_saved', 'This file could not be saved. Try again.')); } };
  return <Pressable onPress={save} disabled={!uri} accessibilityRole="button" accessibilityLabel={`${$t('app.chat.SealedBubble.save', 'Save file')}: ${name}.${end}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 44 }}>
    <Icon name="archive" size={22} color={ink} /><View style={{ flexShrink: 1 }}><Text numberOfLines={2} style={{ color: ink, fontWeight: '600' }}>{name}.{end}</Text>
      <Text style={{ color: ink }}>{said || (uri ? $t('app.chat.SealedBubble.tap_to_save', 'Tap to save') : wait(uri))}</Text></View></Pressable>;
}

function One({ f, caption, me, onOpen }: { f: SealedFile; caption?: string; me: boolean; onOpen: (uri: string, kind: 'image' | 'video') => void }) {
  const [uri, setUri] = useState<string | null | undefined>(undefined); const kind = f.mime.startsWith('video/') ? 'video' : 'image';
  useEffect(() => { let on = true; openSealed(f).then(u => { if (on) setUri(u); }); return () => { on = false; }; }, [f.url]);
  return <ChatMediaBubble att={{ url: uri ?? null, kind, mime: f.mime, durationSec: f.dur, size: f.size }} caption={caption} me={me}
    pending={!uri} failed={uri === undefined ? 'Opening…' : 'Can’t be opened on this phone'} onOpen={() => { if (uri) onOpen(uri, kind); }} onBroken={() => setUri(null)} />;
}
export function SealedBubble({ files, caption, me, onOpen }: { files: SealedFile[]; caption?: string; me: boolean; onOpen: (uri: string, kind: 'image' | 'video') => void }) {
  return <View style={{ gap: 6 }}>{files.map((f, i) => SEALABLE_NOTES.includes(f.mime) ? <Note key={f.url} f={f} me={me} /> : !/^(image|video)\//.test(f.mime) ? <Paper key={f.url} f={f} me={me} /> : <One key={f.url} f={f} caption={i === files.length - 1 ? caption : undefined} me={me} onOpen={onOpen} />)}</View>;
}

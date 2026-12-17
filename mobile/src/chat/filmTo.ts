// A finished film of the video studio into a chat the person picked (ShareToChat, type 'film'). It goes the way the chat itself sends a video: an encrypted
// chat gets it encrypted on this phone, or is refused with the chat's own words; an open chat gets the file that is already kept, nothing is loaded twice.
import { Platform } from 'react-native';
import { feature } from '../lib/config';
import { mediaUri } from '../components/AudioPlayer';
import { chat, useChat } from './useChat';
import { sealBy } from './sealGate';

export type Film = { url: string; view: string; name: string; sec?: number };
export async function filmTo(convId: string, f: Film, note: string) {
  const c = useChat.getState().convs.find(x => x.id === convId); if (!c) throw new Error('Not sent');
  if (sealBy(c) !== 'box' || !feature('e2eeMedia')) { await chat.send(convId, { text: note.trim(), kind: 'file', attachment: { url: f.url, name: f.name, mime: 'video/mp4' } } as any); return; }      // an encrypted chat without encrypted files is stopped inside send (sealGate)
  let uri: string, drop = () => {};
  if (Platform.OS === 'web') { const r = await fetch(mediaUri(f.view)); if (!r.ok) throw new Error('The film could not be opened. Try again.'); uri = URL.createObjectURL(await r.blob()); drop = () => URL.revokeObjectURL(uri); }
  else { const F: any = await import('expo-file-system/legacy'); const to = `${F.cacheDirectory}film-${Date.now()}.mp4`; const r = await F.downloadAsync(mediaUri(f.view), to); if (r.status !== 200) throw new Error('The film could not be opened. Try again.'); uri = r.uri; drop = () => { F.deleteAsync(uri, { idempotent: true }).catch(() => {}); }; }
  try { await chat.sendEncryptedMedia(convId, c.members[0].id, note.trim(), [{ uri, name: f.name, mime: 'video/mp4', kind: 'video', durationSec: f.sec } as any]); } finally { drop(); }
}

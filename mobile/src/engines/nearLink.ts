// The line between two phones of the nearby chat (features.nearbyMesh): a locked data line straight over the Wi-Fi or hotspot both are in. No server of ours or of anybody else has a part in it: the two codes carry all that is needed,
// also the mark of each phone's key, so nobody in between can read along.
import { Platform } from 'react-native';
import { pack, unpack } from './nearRules';

const RTC: any = Platform.OS === 'web' ? { RTCPeerConnection: (globalThis as any).RTCPeerConnection } : (() => { try { return require('react-native-webrtc'); } catch { return null; } })();
export const canLink = (): boolean => !!RTC?.RTCPeerConnection;
export type Link = { code: string; answer: (code: string) => Promise<boolean>; send: (raw: string) => void; close: () => void };
type Tell = { open: (l: Link) => void; heard: (raw: string) => void; gone: () => void };
/** `from` is the other phone's code; without it this phone makes the first one. Throws 'code' for a wrong code and 'wifi' when this phone is in no Wi-Fi or hotspot. */
export async function makeLink(tell: Tell, from?: string): Promise<Link> {
  const other = from === undefined ? null : unpack(from); if (from !== undefined && other?.way !== 'o') throw new Error('code');
  const pc = new RTC.RTCPeerConnection({ iceServers: [] }), line = pc.createDataChannel('near', { negotiated: true, id: 0, ordered: true }); let over = false, up = false;
  const close = () => { if (over) return; over = true; try { line.close(); } catch { /* gone */ } try { pc.close(); } catch { /* gone */ } if (up) tell.gone(); };
  const link: Link = { code: '', send: raw => { if (!over && line.readyState === 'open') line.send(raw); }, close, answer: async code => { const a = unpack(code); if (a?.way !== 'a' || over) return false; await pc.setRemoteDescription({ type: 'answer', sdp: a.sdp }); return true; } };
  line.onopen = () => { if (!over && !up) { up = true; tell.open(link); } }; line.onmessage = (e: any) => { if (!over) tell.heard(e.data); }; line.onclose = close;
  // before the line is open "failed" only means that the other person has not scanned yet
  pc.onconnectionstatechange = () => { if (pc.connectionState === 'closed' || (up && pc.connectionState === 'failed')) close(); };
  try {
    if (other) await pc.setRemoteDescription({ type: 'offer', sdp: other.sdp });
    await pc.setLocalDescription(other ? await pc.createAnswer() : await pc.createOffer());
    for (let i = 0; i < 25 && pc.iceGatheringState !== 'complete'; i++) await new Promise(ok => setTimeout(ok, 120));
    const code = pack(other ? 'a' : 'o', pc.localDescription?.sdp ?? ''); if (!code) throw new Error('wifi'); link.code = code; return link;
  } catch (e) { close(); throw e; }
}

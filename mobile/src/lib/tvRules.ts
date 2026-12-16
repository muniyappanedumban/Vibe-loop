// A film on a TV with Chromecast: what may go there. Pure rules, no phone parts.
import type { Item } from './playing';
const TYPES: Record<string, string> = { mp4: 'video/mp4', m4v: 'video/mp4', mov: 'video/mp4', webm: 'video/webm', mp3: 'audio/mpeg', m4a: 'audio/mp4', aac: 'audio/aac', wav: 'audio/wav', ogg: 'audio/ogg', opus: 'audio/ogg' };
export const typeOf = (uri: string, kind: Item['kind']) => TYPES[/\.([a-z0-9]{2,4})(?:[?#]|$)/i.exec(uri)?.[1].toLowerCase() ?? ''] ?? (kind === 'audio' ? 'audio/mpeg' : 'video/mp4');
/** The TV fetches the file itself, without a sign-in. So never: a chat, a Mood or a story, a file that opens only for some people, a file on this phone. */
export const mayCast = (it: Item, full: string, narrow: boolean) => !it.hush && !it.phone && !narrow && /^https?:\/\//.test(full);
export type TvState = 'idle' | 'loading' | 'playing' | 'paused' | 'ended' | 'error';
/** Asked to play: the same film goes on, another one is sent. */
export const onPlay = (sent: string | null, state: TvState, url: string): 'play' | 'load' => sent === url && (state === 'playing' || state === 'paused' || state === 'loading') ? 'play' : 'load';

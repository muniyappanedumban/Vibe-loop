// Round D camera (owner 19 Dec, features.cameraModes, OFF): where a shot goes (post, story, clip, live) and two camera
// settings kept on the phone (open on the front camera, tools on the left or right). Pure helpers, tested.
export type Dest = 'post' | 'story' | 'clip' | 'live';
export const DESTS: Dest[] = ['post', 'story', 'clip', 'live'];
export const cameraModesOn = (f: unknown) => (f as Record<string, unknown>)?.makeCamera === true && (f as Record<string, unknown>)?.cameraModes === true;
/** Photo or video for a destination: a clip is always video; live never shoots here (it opens the live room). */
export const shotKind = (d: Dest, picked: 'photo' | 'video'): 'photo' | 'video' => (d === 'clip' ? 'video' : picked);
/** Where the shot goes: Make in its post or story mode; live opens the live room with its title and who can watch. */
export function routeFor(d: Dest): { route: string; params?: Record<string, unknown> } {
  if (d === 'live') return { route: 'LiveRoom', params: { start: true } };
  return { route: 'Main', params: { screen: 'Create', params: { mode: d === 'story' ? 'story' : 'post' } } };
}

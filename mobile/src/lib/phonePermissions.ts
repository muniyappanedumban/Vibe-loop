// Phone permissions page (features.phonePermissions, OFF; RAJI 1.0 package's user app "Phone permissions", 27 Dec, vibeloop4b).
// Pure words and order: what the app may use on the phone, why, and what the phone says about each one. The screen asks the phone.

export type PermKind = 'camera' | 'mic' | 'notifications' | 'location' | 'photos' | 'contacts';
/** What the phone answered: granted, denied (and whether it will ask again), or never asked. */
export type PermState = { status: 'granted' | 'denied' | 'undetermined'; canAskAgain?: boolean };

export const PERM_KINDS: PermKind[] = ['camera', 'mic', 'notifications', 'location', 'photos', 'contacts'];

/** Plain words for each permission: its name and what LoopVib does with it. None is needed to use the app. */
export const PERM_WORDS: Record<PermKind, { title: string; why: string; icon: string }> = {
  camera: { title: 'Camera', why: 'Photos, videos, video calls and the QR scanner. Nothing is taken without you pressing the button.', icon: 'camera' },
  mic: { title: 'Microphone', why: 'Voice notes, calls and RAJI when you speak to it. Off between uses.', icon: 'mic' },
  notifications: { title: 'Notifications', why: 'Messages, calls and the alerts you chose. You pick which ones in Notices.', icon: 'bell' },
  location: { title: 'Location', why: 'Near-me places, VibeMap and rides. Only while you use those pages.', icon: 'pin' },
  photos: { title: 'Photos and videos', why: 'Picking a picture to post or send, and saving what you download.', icon: 'image' },
  contacts: { title: 'Contacts', why: 'Finding people you know and inviting them. Names stay on your phone unless you share them.', icon: 'users' },
};

/** One line for the state the phone reported. `null` means the app could not ask this phone (web, or the part is missing). */
export function permLine(p: PermState | null): { words: string; tone: 'ok' | 'off' | 'ask' | 'none' } {
  if (!p) return { words: 'Not on this device', tone: 'none' };
  if (p.status === 'granted') return { words: 'Allowed', tone: 'ok' };
  if (p.status === 'undetermined') return { words: 'Not asked yet. LoopVib asks when you first use it.', tone: 'ask' };
  return { words: p.canAskAgain === false ? 'Off. Turn it on in your phone’s settings.' : 'Off. LoopVib asks again when you use it.', tone: 'off' };
}

/** Denied ones first (they need a hand), then unasked, then allowed, then the ones this device lacks; same kind order inside each group. */
export function orderPerms(states: Partial<Record<PermKind, PermState | null>>): PermKind[] {
  const rank = (k: PermKind) => { const t = permLine(states[k] ?? null).tone; return t === 'off' ? 0 : t === 'ask' ? 1 : t === 'ok' ? 2 : 3; };
  return [...PERM_KINDS].sort((a, b) => rank(a) - rank(b) || PERM_KINDS.indexOf(a) - PERM_KINDS.indexOf(b));
}

/** True when the phone will not ask again, so the only way is the phone's settings page. */
export function needsSettings(p: PermState | null): boolean { return !!p && p.status === 'denied' && p.canAskAgain === false; }

import type { Target } from './incoming';
/** A call link or a group's code link that somebody pastes themselves, also inside a whole message. Links tapped outside the app never open these
 *  screens (incoming.ts): other apps could send people there. Both screens only show something first. Pure, so it can be tested. */
export function pastedLink(text: string): Target | null {
  const call = /(?:loopvib|vibeloop):\/\/open\/CallLinkOpen\?t=([A-Za-z0-9_-]{10,64})(?![A-Za-z0-9_-])/.exec(text); if (call) return { route: 'CallLinkOpen', params: { t: call[1] } };
  const group = /(?:loopvib|vibeloop):\/\/open\/JoinCode\?group=([A-Za-z0-9_-]{1,64})(?![A-Za-z0-9_-])/.exec(text); return group ? { route: 'JoinCode', params: { group: group[1] } } : null;
}

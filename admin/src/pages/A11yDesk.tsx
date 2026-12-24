/* Accessibility (owner audit 20 Dec): every switch that helps people read, hear, see or move through the app, on one page.
   Owner 24 Dec: each is turned on and off here; the change goes through the same server route as the Switch desk, so the history is the same. */
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';

export const ACCESS_KEYS: [string, string][] = [
  ['plainMode', 'Plain mode: bigger, simpler screens'], ['fontChoice', 'Text size and font choice'], ['readAloud', 'Read aloud'],
  ['autoCaptions', 'Captions made for videos'], ['playerCaptions', 'Captions in the player'], ['captionTracks', 'Caption tracks'], ['exploreCaptions', 'Captions in Explore'],
  ['callCaptions', 'Captions in calls'], ['voiceCaption', 'Captions for voice notes'], ['voiceSearch', 'Search by voice'], ['hapticControls', 'Vibration on or off'],
  ['comfortSync', 'Accessibility choices follow the person to a new phone'], ['permissionExplain', 'Plain reasons before a permission'], ['motionPreview', 'Motion preview (calmer motion)'],
];

export function A11yDesk() {
  const { Card } = KIT;
  return <Card title="Accessibility switches">
    <p className="note">A person's own accessibility setting is always kept. A switch here decides whether people are offered the help at all.</p>
    <SwitchHere k={ACCESS_KEYS.map(([k]) => k)} />
  </Card>;
}

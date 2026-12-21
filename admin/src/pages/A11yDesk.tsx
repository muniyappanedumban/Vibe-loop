/* Accessibility (owner audit 20 Dec): every switch that helps people read, hear, see or move through the app, on one page.
   Each switch is still changed in one place only, the Switch desk (its reason, audit and history); this page shows the state and opens it. */
import { KIT } from '../App';
import { useApi } from '../api';

export const ACCESS_KEYS: [string, string][] = [
  ['plainMode', 'Plain mode: bigger, simpler screens'], ['fontChoice', 'Text size and font choice'], ['readAloud', 'Read aloud'],
  ['autoCaptions', 'Captions made for videos'], ['playerCaptions', 'Captions in the player'], ['captionTracks', 'Caption tracks'], ['exploreCaptions', 'Captions in Explore'],
  ['callCaptions', 'Captions in calls'], ['voiceCaption', 'Captions for voice notes'], ['voiceSearch', 'Search by voice'], ['hapticControls', 'Vibration on or off'],
  ['comfortSync', 'Accessibility choices follow the person to a new phone'], ['permissionExplain', 'Plain reasons before a permission'], ['motionPreview', 'Motion preview (calmer motion)'],
];

export function A11yDesk() {
  const { Card, Pill, ApiErr } = KIT;
  const r = useApi<{ layers: Record<string, { features?: Record<string, unknown> }> }>('/admin/config/layers');
  const f = r.data?.layers.base?.features ?? {};
  return <Card title="Accessibility switches">
    <p className="note">A person's own accessibility setting is always kept. Change a switch on the Switch desk: it asks for a reason and keeps the history.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : null}
    <div className="mlist">{ACCESS_KEYS.map(([k, l]) => <a key={k} className="sres" href={'#/switchdesk?q=' + k}>
      <div className="grow"><b>{l}</b><small><code>{k}</code></small></div>
      {!r.data ? null : k in f ? <Pill tone={f[k] === true ? 'mint' : 'gray'}>{f[k] === true ? 'on' : 'off'}</Pill> : <Pill tone="red">not on this server</Pill>}</a>)}</div>
  </Card>;
}

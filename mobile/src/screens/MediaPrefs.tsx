// CAT10K M098.A06 autoplay · M098.A10 preference export · M100.A09 reset notifications (vibeloop4).
import React, { useEffect, useState } from 'react';
import { Text, Share } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Segmented, Btn, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useMediaPrefs, loadMediaPrefs, setAutoplay } from '../lib/mediaPrefs';
import { useCatalogOn, itemId } from '../lib/catalog10k';

export function MediaPrefs() {
  const { toast, show } = useToast(); const autoplay = useMediaPrefs(s => s.autoplay); const [busy, setBusy] = useState(false);
  useEffect(loadMediaPrefs, []);
  const apOn = useCatalogOn(itemId(98, 6, 2), 'glow'); const exOn = useCatalogOn(itemId(98, 10, 1), 'glow'); const rsOn = useCatalogOn(itemId(100, 9, 1), 'glow');
  return <Screen>
    <Header title="Media & preferences" />
    {apOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Autoplay videos</Text><Text style={T.small}>When off, tap a video to play it — saves data.</Text>
      <Segmented options={[{ key: 'always', label: 'Always' }, { key: 'wifi', label: 'Wi-Fi only' }, { key: 'never', label: 'Never' }]} value={autoplay} onChange={(v: any) => setAutoplay(v).then(() => show('Saved')).catch(e => show(e.message, 'err'))} /></Card> : null}
    {exOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Export my preferences</Text><Text style={T.small}>Notifications, privacy, wellbeing, content preferences and consents in one file.</Text>
      <Btn small title="Export" disabled={busy} onPress={() => { setBusy(true); call<any>('GET', '/me/preferences/export').then(r => Share.share({ message: JSON.stringify(r, null, 2) })).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); }} /></Card> : null}
    {rsOn ? <Card><Text style={T.h3}>Reset notifications</Text><Text style={T.small}>Turns every notification type back on and clears quiet hours.</Text>
      <Btn small kind="ghost" title="Reset to defaults" onPress={() => call('POST', '/me/notifications/reset', {}).then(() => show('Notifications reset')).catch(e => show(e.message, 'err'))} /></Card> : null}
    {toast}
  </Screen>;
}

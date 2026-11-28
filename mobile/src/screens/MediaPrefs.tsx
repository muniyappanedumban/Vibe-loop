// CAT10K M098.A06 autoplay · M098.A10 preference export · M100.A09 reset notifications (vibeloop4).
import React, { useEffect, useState } from 'react';
import { Text, Share, View } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Segmented, Btn, Chip, Toggle, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useMediaPrefs, loadMediaPrefs, setAutoplay, setDensity } from '../lib/mediaPrefs';
import { useCatalogOn, itemId } from '../lib/catalog10k';
import { formatPrefs, saveFormatPrefs, loadFormatPrefs } from '../lib/formatPrefs';
import { useA11yPrefs, saveA11yPrefs, loadA11yPrefs } from '../lib/a11yPrefs';

export function MediaPrefs() {
  const { toast, show } = useToast(); const autoplay = useMediaPrefs(s => s.autoplay); const density = useMediaPrefs(s => s.density); const dnOn = useCatalogOn(itemId(98, 7, 2), 'glow'); const [busy, setBusy] = useState(false);
  useEffect(loadMediaPrefs, []);
  const [fp, setFp] = useState(formatPrefs()); useEffect(() => { loadFormatPrefs(); const t = setTimeout(() => setFp(formatPrefs()), 800); return () => clearTimeout(t); }, []);
  const a11y = useA11yPrefs(); useEffect(() => { loadA11yPrefs(); }, []);
  const cfOn = useCatalogOn(itemId(87, 3, 1), 'glow'); const brOn = useCatalogOn(itemId(95, 8, 1), 'glow'); const [br, setBr] = useState<string>('off');
  useEffect(() => { if (brOn) call<any>('GET', '/me/backup-reminder').then(r => setBr(r.every)).catch(() => {}); }, [brOn]);
  const vrOn = useCatalogOn(itemId(93, 7, 2), 'hush'); const cbgOn = useCatalogOn(itemId(93, 6, 2), 'glow');
  const setA = (b: any) => saveA11yPrefs(b).then(() => show('Saved')).catch((e: any) => show(e.message, 'err'));
  const [dg, setDg] = useState<any>(null); const dgOn = useCatalogOn(itemId(100, 1, 2), 'glow'); useEffect(() => { if (dgOn) call<any>('GET', '/me/digest/preview').then(setDg).catch(() => {}); }, [dgOn]);
  const meOn = useCatalogOn(itemId(95, 4, 1), 'glow'); const [kinds, setKinds] = useState<string[]>(['image', 'video']); const [mx, setMx] = useState<any>(null);
  const loadMx = (k = kinds) => { if (!k.length) { setMx(null); return; } call<any>('GET', `/me/export/media?kinds=${k.join(',')}`).then(setMx).catch((e: any) => show(e.message, 'err')); };
  useEffect(() => { if (meOn) loadMx(); }, [meOn]);
  const flipKind = (k: string) => { const n = kinds.includes(k) ? kinds.filter(x => x !== k) : [...kinds, k]; setKinds(n); loadMx(n); };
  const tfOn = useCatalogOn(itemId(97, 5, 2), 'glow'); const cbOn = useCatalogOn(itemId(97, 9, 2), 'glow');
  const setF = (b: any) => { setFp({ ...fp, ...b }); saveFormatPrefs(b).then(() => show('Saved')).catch((e: any) => show(e.message, 'err')); };
  const apOn = useCatalogOn(itemId(98, 6, 2), 'glow'); const exOn = useCatalogOn(itemId(98, 10, 1), 'glow'); const rsOn = useCatalogOn(itemId(100, 9, 1), 'glow');
  return <Screen>
    <Header title="Media & preferences" />
    {apOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Autoplay videos</Text><Text style={T.small}>When off, tap a video to play it — saves data.</Text>
      <Segmented options={[{ key: 'always', label: 'Always' }, { key: 'wifi', label: 'Wi-Fi only' }, { key: 'never', label: 'Never' }]} value={autoplay} onChange={(v: any) => setAutoplay(v).then(() => show('Saved')).catch(e => show(e.message, 'err'))} /></Card> : null}
    {tfOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Time format</Text><Text style={T.small}>Now: {new Date().toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}</Text>
      <Segmented options={[{ key: 'auto', label: 'Automatic' }, { key: '12h', label: '12-hour' }, { key: '24h', label: '24-hour' }]} value={fp.timeFormat} onChange={(v: any) => setF({ timeFormat: v })} /></Card> : null}
    {cbOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Clear copied codes</Text><Text style={T.small}>Recovery codes and UPI ids you copy are cleared from the clipboard after:</Text>
      <Segmented options={[{ key: '0', label: 'Never' }, { key: '30', label: '30 s' }, { key: '60', label: '1 min' }, { key: '120', label: '2 min' }]} value={String(fp.clipboardClearSec)} onChange={(v: any) => setF({ clipboardClearSec: Number(v) })} /></Card> : null}
    {brOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Back-up reminder</Text><Text style={T.small}>We'll remind you to download a copy of your data.</Text>
      <Segmented options={[{ key: 'off', label: 'Off' }, { key: 'monthly', label: 'Monthly' }, { key: 'quarterly', label: 'Every 3 months' }]} value={br} onChange={(v: any) => call('PUT', '/me/backup-reminder', { every: v }).then(() => { setBr(v); show('Saved'); }).catch((e: any) => show(e.message, 'err'))} /></Card> : null}
    {cfOn ? <Card style={{ marginBottom: 10 }}><Toggle label="Confetti for milestones" value={a11y.confetti} onChange={v => setA({ confetti: v })} /><Text style={T.small}>Never shown when Reduce Motion is on.</Text></Card> : null}
    {vrOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Read-aloud speed</Text>
      <Segmented options={[{ key: '0.75', label: 'Slow' }, { key: '1', label: 'Normal' }, { key: '1.25', label: 'Fast' }, { key: '1.5', label: 'Faster' }]} value={String(a11y.voiceRate)} onChange={(v: any) => setA({ voiceRate: Number(v) })} /></Card> : null}
    {cbgOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Caption background</Text><Text style={T.small}>Make video captions easier to read.</Text>
      <Segmented options={[{ key: 'style', label: 'As posted' }, { key: 'solid', label: 'Solid' }, { key: 'translucent', label: 'See-through' }, { key: 'none', label: 'None' }]} value={a11y.captionBg} onChange={(v: any) => setA({ captionBg: v })} /></Card> : null}
    {dg ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Daily digest</Text>
      <Text style={T.small}>{dg.on ? `One summary at ${dg.hourLocal}:00 of what you haven't seen. Tonight: ${dg.text}` : 'Turn on "Daily digest" in Wellbeing to get one evening summary instead of many pings.'}</Text></Card> : null}
    {meOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Download my media</Text><Text style={T.small}>Choose what to include. Snaps are never included.</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{[['image', 'Photos'], ['video', 'Videos'], ['audio', 'Voice & audio'], ['file', 'Files']].map(([k, l]) =>
        <Chip key={k} label={l} active={kinds.includes(k)} onPress={() => flipKind(k)} />)}</View>
      {mx ? <Text style={T.small}>{mx.count} files · {(mx.totalBytes / 1048576).toFixed(1)} MB</Text> : null}
      <Btn small title="Share download list" disabled={!mx?.count} onPress={() => Share.share({ message: mx.items.map((i: any) => useSession.getState().apiUrl + i.url).join('\n') })} style={{ marginTop: 6 }} /></Card> : null}
    {dnOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Feed density</Text><Text style={T.small}>Compact fits more Drops on screen.</Text>
      <Segmented options={[{ key: 'comfortable', label: 'Comfortable' }, { key: 'compact', label: 'Compact' }]} value={density} onChange={(v: any) => setDensity(v).then(() => show('Saved')).catch((e: any) => show(e.message, 'err'))} /></Card> : null}
    {exOn ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Export my preferences</Text><Text style={T.small}>Notifications, privacy, wellbeing, content preferences and consents in one file.</Text>
      <Btn small title="Export" disabled={busy} onPress={() => { setBusy(true); call<any>('GET', '/me/preferences/export').then(r => Share.share({ message: JSON.stringify(r, null, 2) })).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); }} /></Card> : null}
    {rsOn ? <Card><Text style={T.h3}>Reset notifications</Text><Text style={T.small}>Turns every notification type back on and clears quiet hours.</Text>
      <Btn small kind="ghost" title="Reset to defaults" onPress={() => call('POST', '/me/notifications/reset', {}).then(() => show('Notifications reset')).catch(e => show(e.message, 'err'))} /></Card> : null}
    {toast}
  </Screen>;
}

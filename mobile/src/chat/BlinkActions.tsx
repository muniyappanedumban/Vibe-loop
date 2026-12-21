// R187 section 21: the Blink viewer's Save and Repost (each behind its own switch, all OFF by default).
// Save: the author's own Blink, through GET /sparks/{id}/download (bg vibeloop4; features.mediaDownloads AND storiesDownloads).
// Repost: someone else's PUBLIC Blink (features.blinkReposts); the server decides (repost-info) and credits the original.
// A repost shows "Reposted from @handle". The author can stop reposts of their Blinks (account-wide), from their own Blink.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Platform, Linking } from 'react-native';
import { call, useSession, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';

const chip = { paddingVertical: vsp(6), paddingHorizontal: vsp(12), borderRadius: 999, backgroundColor: 'rgba(0,0,0,.55)' } as const;
const label = { color: '#fff', fontWeight: '700' as const };

export function BlinkActions({ id, mine }: { id: string; mine: boolean }) {
  const media = useSwitch('mediaDownloads'), stories = useSwitch('storiesDownloads'); const dlOn = media && stories;   // both hooks every render
  const repostOn = useSwitch('blinkReposts');
  const [can, setCan] = useState(false); const [named, setNamed] = useState(false); const [of, setOf] = useState<string | null>(null);
  const [allow, setAllow] = useState<boolean | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  useEffect(() => {
    setCan(false); setNamed(false); setOf(null); setMsg('');
    if (!repostOn || !online()) return;
    call<any>('GET', `/sparks/${id}/repost-of`).then(r => setOf(r?.author?.handle ?? null)).catch(() => setOf(null));   // credit the original
    if (mine) call<{ allow: boolean }>('GET', '/me/blink-reposts').then(r => setAllow(r.allow)).catch(() => setAllow(null));
    else call<{ canRepost: boolean; mentioned?: boolean }>('GET', `/sparks/${id}/repost-info`).then(r => { setCan(r.canRepost === true); setNamed(r.mentioned === true); }).catch(() => setCan(false));
  }, [id, mine, repostOn]);
  const run = (f: () => Promise<string>) => { if (busy) return; setBusy(true); f().then(setMsg).catch((e: any) => setMsg(e?.message ?? $t('app.chat.BlinkActions.failed', 'That didn’t work'))).finally(() => setBusy(false)); };
  const save = () => run(async () => {
    const r = await call<{ url: string }>('GET', `/sparks/${id}/download`);
    const url = useSession.getState().apiUrl + r.url;
    if (Platform.OS === 'web') { await Linking.openURL(url); return $t('app.chat.BlinkActions.opened', 'Opened to save'); }
    const fs: any = await import('expo-file-system/legacy'); const dir = fs.documentDirectory + 'downloads/';
    await fs.makeDirectoryAsync(dir, { intermediates: true }).catch(() => {});
    const out = await fs.downloadAsync(url, `${dir}blink-${id}`);
    if (out?.status && out.status >= 400) throw new Error($t('app.chat.BlinkActions.save_failed', 'The download didn’t finish'));
    return $t('app.chat.BlinkActions.saved', 'Saved to your downloads');
  });
  const repost = () => run(async () => { await call('POST', `/sparks/${id}/repost`, { text: '' }); setCan(false); return $t('app.chat.BlinkActions.reposted', 'Reposted'); });
  const flip = () => run(async () => { const r = await call<{ allow: boolean }>('PUT', '/me/blink-reposts', { allow: !allow }); setAllow(r.allow);
    return r.allow ? $t('app.chat.BlinkActions.reposts_on', 'Others can repost your public Blinks') : $t('app.chat.BlinkActions.reposts_off', 'Reposts of your Blinks are off'); });
  const showSave = mine && dlOn, showRepost = !mine && repostOn && can, showFlip = mine && repostOn && allow !== null;
  if (!of && !showSave && !showRepost && !showFlip && !msg) return null;
  return (
    <View style={{ gap: 8 }}>
      {of ? <Text style={label} accessibilityRole="text">{$t('app.chat.BlinkActions.reposted_from', 'Reposted from {who}').replace('{who}', of)}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {showSave ? <Pressable accessibilityRole="button" disabled={busy} onPress={save} style={chip}><Text style={label}>{$t('app.chat.BlinkActions.save', 'Save')}</Text></Pressable> : null}
        {showRepost ? <Pressable accessibilityRole="button" disabled={busy} onPress={repost} style={chip}><Text style={label}>{named ? $t('app.chat.BlinkActions.add_mine', 'You are mentioned. Add to my story') : $t('app.chat.BlinkActions.repost', 'Repost')}</Text></Pressable> : null}
        {showFlip ? <Pressable accessibilityRole="button" disabled={busy} onPress={flip} style={chip}><Text style={label}>{allow ? $t('app.chat.BlinkActions.stop_reposts', 'Stop reposts of my Blinks') : $t('app.chat.BlinkActions.allow_reposts', 'Allow reposts of my Blinks')}</Text></Pressable> : null}
      </View>
      {msg ? <Text style={label} accessibilityRole="alert">{msg}</Text> : null}
    </View>
  );
}

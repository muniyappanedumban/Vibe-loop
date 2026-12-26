import { t as $t } from '../lib/config';
import { patchHush } from '../chat/hushPrefs';
import { forgetScreenProtection } from '../lib/useScreenGuard';
// R44 #3: screenshot protection settings for Hush chats and Glow private posts. Honest: says what each phone can and can't do.
import React, { useEffect, useState } from 'react';
import { Text, Platform } from 'react-native';
import { Screen, Header, Card, LoadState, Row, Toggle } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { canToggle, nativeBlockAvailable, NOT_IN_BUILD, type Protection } from '../lib/screenProtection';

export function ScreenProtection() {
  const [p, setP] = useState<Protection | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { setErr(null); return call<Protection>('GET', '/me/screen-protection').then(x => { setP(x); setErr(null); }).catch(e => setErr(e?.message ?? 'Not available right now')); };
  useEffect(() => { load(); }, []);
  const set = (side: 'hush' | 'glow', on: boolean) => { setBusy(true);
    (side === 'hush' ? patchHush({ blockScreenshots: on }) : call('PUT', '/me/screen-protection', { glow: on }))
      .then(() => { forgetScreenProtection(); return load(); }).catch(e => setErr(e?.message ?? 'Not changed')).finally(() => setBusy(false)); };
  // Owner spec 21:20: the person's switch shows only when the admin allows a choice; otherwise a clear state set by LoopVib.
  const row = (side: 'hush' | 'glow', title: string, sub: string) => !p ? null : <Row icon="lock" title={title}
    sub={p[side].offered ? sub : 'Turned off by LoopVib'}
    right={p[side].offered ? <Toggle label={title} value={p[side].mine} onChange={v => { if (!busy && canToggle(p[side], v)) set(side, v); }} /> : undefined} />;
  return <Screen><Header title={$t("app.screens.ScreenProtection.screenshot_protection", "Screenshot protection")} sub={$t("app.screens.ScreenProtection.stop_screenshots_and_screen_recording_wh", "Stop screenshots and screen recording where your phone allows it")} />
    {!p ? <LoadState loading={!err} err={err} onRetry={load} /> : err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]} accessibilityRole="alert">{err}</Text> : null}
    {!p ? null : <Card>{row('hush', 'Hush chats', 'Your private chats')}{row('glow', 'Glow private posts and stories', 'Posts only your circle sees')}</Card>}
    {p ? <Card style={{ marginTop: 12 }}>
      {p.limits.android ? <Text style={T.small}>{p.limits.android}</Text> : null}
      {p.limits.ios ? <Text style={[T.small, { marginTop: 6 }]}>{p.limits.ios}</Text> : null}
      {Platform.OS === 'android' && !nativeBlockAvailable(Platform.OS) ? <Text style={[T.small, { marginTop: 6, fontWeight: '700' }]}>{NOT_IN_BUILD}</Text> : null}
    </Card> : null}
  </Screen>;
}

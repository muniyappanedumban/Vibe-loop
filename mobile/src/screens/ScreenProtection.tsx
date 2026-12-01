import { forgetScreenProtection } from '../lib/useScreenGuard';
// R44 #3: screenshot protection settings for Hush chats and Glow private posts. Honest: says what each phone can and can't do.
import React, { useEffect, useState } from 'react';
import { Text, Platform } from 'react-native';
import { Screen, Header, Card, Row, Toggle } from '../components/UI';
import { C, T } from '../theme/tokens';
import { call } from '../lib/api';
import { canToggle, nativeBlockAvailable, NOT_IN_BUILD, type Protection } from '../lib/screenProtection';

export function ScreenProtection() {
  const [p, setP] = useState<Protection | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<Protection>('GET', '/me/screen-protection').then(x => { setP(x); setErr(null); }).catch(e => setErr(e?.message ?? 'Not available right now'));
  useEffect(() => { load(); }, []);
  const set = (side: 'hush' | 'glow', on: boolean) => { setBusy(true);
    (side === 'hush' ? call('PATCH', '/me/hush-settings', { blockScreenshots: on }) : call('PUT', '/me/screen-protection', { glow: on }))
      .then(() => { forgetScreenProtection(); return load(); }).catch(e => setErr(e?.message ?? 'Not changed')).finally(() => setBusy(false)); };
  // Owner spec 21:20: the person's switch shows only when the admin allows a choice; otherwise a clear state set by VibeLoop.
  const row = (side: 'hush' | 'glow', title: string, sub: string) => !p ? null : <Row icon="lock" title={title}
    sub={p.modes[side] === 'always' ? 'Always on · set by VibeLoop' : p.modes[side] === 'off' ? 'Turned off by VibeLoop' : sub}
    right={p.modes[side] === 'optional' ? <Toggle label={title} value={p[side]} onChange={v => { if (!busy) set(side, v); }} /> : undefined} />;
  return <Screen><Header title="Screenshot protection" sub="Stop screenshots and screen recording where your phone allows it" />
    {err ? <Text style={[T.small, { color: C.danger, marginBottom: 8 }]} accessibilityRole="alert">{err}</Text> : null}
    <Card>{row('hush', 'Hush chats', 'Your private chats')}{row('glow', 'Glow private posts and Blinks', 'Posts only your circle sees')}</Card>
    {p ? <Card style={{ marginTop: 12 }}>
      {p.limits.android ? <Text style={T.small}>{p.limits.android}</Text> : null}
      {p.limits.ios ? <Text style={[T.small, { marginTop: 6 }]}>{p.limits.ios}</Text> : null}
      {p.limits.always ? <Text style={[T.small, { marginTop: 6 }]}>{p.limits.always}</Text> : null}
      {Platform.OS === 'android' && !nativeBlockAvailable(Platform.OS) ? <Text style={[T.small, { marginTop: 6, fontWeight: '700' }]}>{NOT_IN_BUILD}</Text> : null}
    </Card> : null}
  </Screen>;
}

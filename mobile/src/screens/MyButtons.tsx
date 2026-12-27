// My buttons (owner 20 Dec, switch myButtons OFF): hide buttons you never use. Must-have buttons (safety, money, sign-in, the way back)
// never show here and never go off. Only the way in is hidden; GET/PUT /me/buttons (backend/app/button_rules.py).
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { Card, Field, Header, Screen, ToggleRow } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';

type Off = Record<string, Record<string, boolean>>; type Found = { screen: string; part: string; words: string };
const K = 'app.screens.MyButtons.';
export function MyButtons() {
  const on = useSwitch('myButtons'); const [got, setGot] = useState(false); const [off, setOff] = useState<Off>({}); const [q, setQ] = useState(''); const [found, setFound] = useState<Found[]>([]); const [err, setErr] = useState('');
  const ask = useNewest(); useEffect(() => { if (!on) return; const go = setTimeout(() => ask(call<{ off: Off; found: Found[] }>('GET', `/me/buttons?q=${encodeURIComponent(q.trim())}`), r => { setOff(r.off); setFound(r.found); setGot(true); setErr(''); }, e => setErr(e?.message ?? 'Not loaded')), q ? 300 : 0); return () => clearTimeout(go); }, [on, q]);
  const flip = (screen: string, words: string, show: boolean) => call<{ off: Off }>('PUT', '/me/buttons', { screen, words, on: show }).then(r => setOff(r.off)).catch(e => setErr(e?.message ?? 'Not saved'));
  const hidden = Object.entries(off).flatMap(([s, v]) => Object.keys(v).map(w => ({ screen: s, words: w })));
  if (!on) return <Screen><Header title={$t(K + 'title', 'My buttons')} /><OffNote text={$t(K + 'off', 'This is not available right now.')} of={['myButtons']} /></Screen>;
  return <Screen><Header title={$t(K + 'title', 'My buttons')} sub={$t(K + 'sub', 'Hide buttons you never use. Safety, money and sign-in buttons always stay.')} />
    <Field placeholder={$t(K + 'search', 'Find a button: share, music, gift')} value={q} onChangeText={setQ} maxLength={40} />
    {err ? <Text style={[T.small, { marginTop: S.sm }]}>{err}</Text> : null}
    {found.length ? <Card style={{ marginTop: S.md }}>{found.map(f => <ToggleRow key={f.screen + f.words} label={`${f.words} · ${f.part}`} value={off[f.screen]?.[f.words] !== false} onChange={v => flip(f.screen, f.words, v)} />)}</Card> : null}
    <Text style={[T.small, { marginTop: S.lg }]}>{hidden.length ? $t(K + 'hidden', 'Hidden now') : got ? $t(K + 'none', 'Nothing hidden.') : ''}</Text>
    {hidden.length ? <Card style={{ marginTop: S.sm }}>{hidden.map(h => <ToggleRow key={h.screen + h.words} label={h.words} value={false} onChange={() => flip(h.screen, h.words, true)} />)}</Card> : null}
  </Screen>;
}

// Every choir that has my voice, with "take it back" beside it (backend engine_chat.py GET /me/choir). It asks for no switch and no membership: a voice somebody gave can always be
// taken back, also when the part was switched off, the chat is encrypted or they left it. So it also stands in Consents. Nothing is shown when there is none.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { useChat } from '../chat/useChat';
import { useVaultView } from '../chat/vault';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';
import { shownChat } from '../lib/vaultRules';
import { S, T } from '../theme/tokens';
import { Btn, Row } from './UI';
const K = 'app.components.MyVoices.';
type Mine = { convId: string; title: string | null; locked: boolean };
export const askBack = () => confirm({ title: $t(K + 'q', 'Take your voice back?'), message: $t(K + 'w', 'The recording is deleted for everybody.'), ok: $t(K + 'back', 'Take it back'), destructive: true });
export function MyVoices({ onGone }: { onGone?: () => void }) {
  const convs = useChat(s => s.convs), vault = useVaultView(), [l, setL] = useState<Mine[] | null>(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false), here = useRef(true);
  const load = useCallback(() => call<{ items: Mine[] }>('GET', '/me/choir').then(r => { if (here.current) { setL(r.items ?? []); setErr(''); } }).catch(() => { if (here.current) setErr($t(K + 'no_load', 'Your voices in choirs could not be loaded.')); }), []);
  useEffect(() => { here.current = true; void load(); return () => { here.current = false; }; }, [load]);
  const name = (m: Mine) => { const c = convs.find(x => x.id === m.convId); return m.locked || (c && !shownChat(vault, c.id)) ? $t(K + 'locked', 'A locked chat') : c?.title || m.title || $t(K + 'left', 'A chat you are not in any more'); };
  const back = async (m: Mine) => { if (busy || !(await askBack())) return; setBusy(true); try { await call('DELETE', `/conv/${encodeURIComponent(m.convId)}/choir/me`); if (here.current) setErr(''); await load(); onGone?.(); } catch { if (here.current) setErr($t(K + 'failed', 'That did not work. Your voice is still there. Try again.')); } finally { if (here.current) setBusy(false); } };
  if (!l?.length && !err) return null;
  return <View style={{ gap: S.sm }}>{l?.length ? <Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'Your voice in choirs')}</Text> : null}
    {(l ?? []).map(m => <Row key={m.convId} icon="mic" title={name(m)} right={<Btn small kind="ghost" title={$t(K + 'back', 'Take it back')} disabled={busy} onPress={() => void back(m)} />} />)}
    {err ? <><Text style={T.small} accessibilityLiveRegion="polite">{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => void load()} /></> : null}</View>;
}

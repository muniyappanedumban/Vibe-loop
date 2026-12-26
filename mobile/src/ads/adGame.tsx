// Playable ad in the Ads Manager app (features.playableAd, OFF; server: backend/app/playable_ad.py): the same choice as on the website. A new game is read by staff with the rest of the ad.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Chip } from '../components/UI';
import { moduleCall } from '../lib/api';
import { t as $t } from '../lib/config';
import { C, S, T } from '../theme/tokens';

const call = moduleCall('ads'), K = 'app.ads.game.'; type Game = 'cold' | 'wipe' | null; type Now = { game: Game; status: string; fits: boolean };
export function AdGamePick({ id, status, done }: { id: string; status: string; done: () => void }) {
  const at = `/business/creatives/${encodeURIComponent(id)}/game`, [g, setG] = useState<Now | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState('');
  useEffect(() => { let on = true; call<Now>('GET', at).then(r => { if (on) setG(r); }, () => { if (on) setG(null); }); return () => { on = false; }; }, [at, status]);
  if (!g || !(g.fits || g.game)) return null; const wait = status === 'pending';
  const save = async (game: Game) => { if (busy || wait || game === g.game) return; setBusy(true); setErr(''); try { const r = await call<Now>('PUT', at, { game }); setG(r); if (r.status !== status) done(); } catch (e: any) { setErr(e?.message || $t(K + 'net', 'That didn’t go through. Check your connection and try again.')); } finally { setBusy(false); } };
  const all: [Game, string][] = [[null, $t(K + 'none', 'No game')], ['cold', $t(K + 'cold', 'Rub it until it is ice cold')], ['wipe', $t(K + 'wipe', 'Wipe the frost away')]];
  return <View style={{ marginTop: S.sm, gap: S.xs }}><Text style={T.small}>{$t(K + 'title', 'Small game on the picture')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{all.map(([k, l]) => <Chip key={k ?? ''} label={l} active={g.game === k} onPress={() => save(k)} />)}</View>
    <Text style={[T.small, { color: C.inkSoft }]}>{wait ? $t(K + 'wait', 'Our staff is looking at this ad now. You can change the game after their answer.') : $t(K + 'say', 'It always says that it is an ad, and it gives no reward. Only people known to be 18 see it.')}{status === 'approved' ? ` ${$t(K + 'again', 'With a new game this ad stops until our staff has looked at it again.')}` : ''}</Text>
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}</View>;
}

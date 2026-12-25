// R135 §2: wraps every game screen once (screens/extras/index.ts). Off by the person = says so and offers to turn it on; the admin's switch stays in the game itself.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Header, Screen } from './UI';
import { OrderOnTop } from '../shop/WaitingOrder';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { gamesOn } from '../lib/games';
import { routeOff, tookOne, tookRegistry, useMyGames } from '../lib/myGames';

export function withMyGame(route: string, routes: Record<string, string>, Game: React.ComponentType<any>) {
  const Gated = (props: any) => {
    const games = useConfig(x => gamesOn(x.cfg.features)); const account = useSession(s => s.activeId); const loaded = useMyGames(s => s.loaded); const mine = useMyGames(s => s.mine);
    const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
    useEffect(() => { if (!games || loaded || !account || !online()) return; let live = true;
      call<any>('GET', '/games/registry').then(r => { if (live && useSession.getState().activeId === account) tookRegistry(Array.isArray(r) ? r : r?.items ?? []); }).catch(() => {}); return () => { live = false; }; }, [games, loaded, account]);
    const off = routeOff(route, routes, mine);
    if (!games || !off.length) return <OrderOnTop><Game {...props} /></OrderOnTop>;
    const on = async () => { if (busy) return; setBusy(true); setErr(null); const who = account;
      try { for (const id of off) { await call('PUT', `/me/games/${id}`, { on: true }); if (useSession.getState().activeId !== who) return; tookOne(id, true); } } catch (e: any) { setErr(e?.message ?? 'Not changed'); } finally { setBusy(false); } };
    return <Screen><Header title={$t("app.components.MyGameGate.game", "Game")} /><Text style={T.body}>{$t("app.components.MyGameGate.you_turned_this_game_off", "You turned this game off.")}</Text>
      {err ? <Text style={[T.small, { color: C.danger }]} accessibilityRole="alert">{err}</Text> : null}
      <Btn title={busy ? 'Turning on…' : 'Turn it on'} disabled={busy} onPress={on} style={{ marginTop: S.sm }} /></Screen>;
  };
  Gated.displayName = `MyGame(${route})`; return Gated;
}

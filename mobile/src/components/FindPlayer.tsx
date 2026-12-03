// R78: play somebody new. The server pairs people (POST /games/match): never across a block, and adults only with adults.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn } from './UI';
import { T } from '../theme/tokens';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { onEvent } from '../lib/realtime';
import { t as $t } from '../lib/config';

const EVERY = 20_000, GIVE_UP = 115_000;   // the server forgets a wait after 2 minutes
export function FindPlayer({ game, onFound }: { game: string; onFound: (gameId: string) => void }) {
  const [on, setOn] = useState(false); const [msg, setMsg] = useState<string | null>(null); const found = useRef(onFound); found.current = onFound;
  useEffect(() => {
    if (!on) return; const who = scope(); let live = true, asking = false;
    const stop = (m: string | null) => { if (live) { setOn(false); setMsg(m); } };
    const ask = async () => {
      if (asking || !live) return; asking = true;
      try { const r = await call<{ status: string; game?: { id: string } }>('POST', '/games/match', { game }); if (live && same(who) && r.game) { stop(null); found.current(r.game.id); } }
      catch (e: any) { if (e?.status !== 409) stop(e?.message ?? 'Could not look for a player'); }   // 409: being paired right now
      finally { asking = false; }
    };
    ask(); const off = onEvent('game.updated', ev => { if (!ev?.convId) ask(); });
    const every = setInterval(ask, EVERY), end = setTimeout(() => stop($t("app.components.FindPlayer.nobody", "Nobody is free to play right now. Try again later.")), GIVE_UP);
    return () => { live = false; off(); clearInterval(every); clearTimeout(end); call('DELETE', `/games/match/${game}`).catch(() => {}); };
  }, [on, game]);
  return <View><Btn small kind="ghost" title={on ? $t("app.components.FindPlayer.stop", "Looking for a player… Stop") : $t("app.components.FindPlayer.find", "Find a player")} onPress={() => { setMsg(null); setOn(!on); }} />
    {msg ? <Text style={T.small} accessibilityLiveRegion="polite">{msg}</Text> : null}</View>;
}

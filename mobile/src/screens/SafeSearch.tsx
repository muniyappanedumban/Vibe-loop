import { OffNote } from '../components/OffNote';
// Safe search (EM-13-098): leave sensitive-labelled posts and people out of Glow search. Always on for teen accounts.
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, ToggleRow, LoadError, useToast } from '../components/UI';
import { call } from '../lib/api';

export function SafeSearch() {
  const [s, setS] = useState<{ available: boolean; on: boolean; locked: boolean } | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<any>('GET', '/me/safe-search').then(setS).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.SafeSearch.safe_search", "Safe search")} sub={$t("app.screens.SafeSearch.keep_sensitive_posts_and_profiles_out_of", "Keep sensitive posts and profiles out of your search results")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !s ? null : !s.available ? <OffNote text={$t("app.screens.SafeSearch.safe_search_isn_t_switched_on_yet", "Safe search isn't switched on yet.")} /> :
        <Card>
          <ToggleRow label={$t("app.screens.SafeSearch.safe_search", "Safe search")} value={s.on} onChange={v => { if (s.locked) return show('Safe search stays on for teen accounts', 'err'); call<any>('PUT', '/me/safe-search', { on: v }).then(setS).catch(e => show(e.message, 'err')); }} />
          <Text style={[T.small, { marginTop: 8 }]}>{s.locked ? 'Always on for teen accounts.' : 'Moderators label sensitive content; with this on, it stays out of search. Your own posts always show to you.'}</Text>
        </Card>}
    </Screen>{toast}</View>
  );
}

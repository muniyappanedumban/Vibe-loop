// Recall (EM-14-009): Drops you viewed recently, newest first. Only you see this list; clearing it doesn't change
// anyone's view counts. Posts that were removed, archived or made private disappear on their own.
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, useToast, LoadState } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { ago } from '../lib/util';

export function Recall({ navigation }: any) {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return setErr('Sign in to see what you viewed.'); setErr(null); call<any[]>('GET', '/me/recently-viewed').then(setRows).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  const clear = () => call('DELETE', '/me/recently-viewed').then(() => { setRows([]); show($t('app.screens.Recall.cleared', 'Cleared')); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Recall.recall", "Recall")} sub={$t("app.screens.Recall.drops_you_viewed_recently_only_you_see_t", "Drops you viewed recently · only you see this")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={$t("app.screens.Recall.nothing_yet_drops_you_open_show_up_here", "Nothing yet. Drops you open show up here.")} {...nextStep({ route: 'Home', title: $t('app.next.feed', 'See posts') })} /> : <>
        {rows.map(p => <Card key={p.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('PostDetail', { id: p.id })}>
          <Text style={T.body} numberOfLines={3}>{p.text}</Text>
          <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{p.viewedAt ? `Viewed ${ago(p.viewedAt)}` : ''}</Text>
        </Card>)}
        <Btn kind="ghost" title={$t("app.screens.Recall.clear_recall", "Clear Recall")} onPress={clear} />
      </>}
    </Screen>{toast}</View>
  );
}

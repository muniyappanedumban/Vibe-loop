// Archived Drops (EM-13-022): your posts hidden from everyone else. Bring one back and it returns with its original date.
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, useToast, LoadState } from '../components/UI';
import { DeletedRow } from './MoreParts'; import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';
import { date } from '../lib/locale';

export function PostArchive({ navigation }: any) {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return setErr('Sign in to see your archive.'); setErr(null); call<any[]>('GET', '/me/archive').then(setRows).catch(e => setErr(e.message)); };
  usePulled(() => load());
  useEffect(load, []);
  const back = (id: string) => call('POST', `/posts/${id}/unarchive`).then(() => { setRows(r => (r ?? []).filter(x => x.id !== id)); show('Back on your profile'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.PostArchive.archived_drops', 'Archived drops')} sub={$t("app.screens.PostArchive.drops_only_you_can_see", "Drops only you can see")} />
      <DeletedRow navigation={navigation} />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={$t("app.screens.PostArchive.nothing_archived_use_archive_in_a_drop_s", "Nothing archived. Use “Archive” in a Drop's menu to hide it without deleting.")} /> :
        rows.map(p => <Card key={p.id} style={{ marginBottom: 8 }}>
          <Text style={T.body} numberOfLines={3}>{p.text}</Text>
          <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{date(new Date(p.at), { timeZone: 'Asia/Kolkata' })} · {p.kind}</Text>
          <Btn small kind="ghost" title={$t("app.screens.PostArchive.show_on_profile_again", "Show on profile again")} style={{ marginTop: 8 }} onPress={() => back(p.id)} />
        </Card>)}
    </Screen>{toast}</View>
  );
}

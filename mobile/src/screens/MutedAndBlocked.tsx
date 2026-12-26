import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { date } from '../lib/locale';
// EM-17-039/040: one place to see and undo what you've muted, hidden, blocked or restricted (GET /me/content-prefs).
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, Segmented, Btn, LoadState, useToast, Section } from '../components/UI';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { block, restrict } from '../lib/blocked';

const LABEL: Record<string, string> = { author: 'Account', keyword: 'Word', hashtag: 'Hashtag', topic: 'Topic', post: 'Post', profile: 'Account' };
/** The one page for blocked, muted, hidden and restricted people. params.module opens it on that side (Hush's doors do). */
export function MutedAndBlocked({ route }: any = {}) {
  const [mod, setMod] = useState<'glow' | 'hush'>(route?.params?.module === 'hush' ? 'hush' : 'glow'); const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const ask = useNewest(); const load = () => { setErr(null); ask(call<any>('GET', `/me/content-prefs?module=${mod}`), setD, e => setErr(e.message)); };
  usePulled(load);
  useEffect(() => { setD(null); load(); }, [mod]);
  const undo = (id: number) => call('DELETE', `/me/content-prefs/${id}`).then(() => { show('Undone'); load(); }).catch(e => show(e.message, 'err'));
  const unedge = (kind: 'block' | 'restrict', uid: string) => (kind === 'block' ? block : restrict)(uid, false).then(() => { show(kind === 'block' ? 'Unblocked' : 'Unrestricted'); load(); }).catch(e => show(e.message, 'err'));
  const name = (r: any) => (r.user ? `${r.user.name} (@${String(r.user.handle).replace(/^@/, '')})` : r.target);
  const mutes = (d?.items ?? []).filter((r: any) => r.kind === 'mute'); const hidden = (d?.items ?? []).filter((r: any) => r.kind === 'hide' || r.kind === 'ni');
  return (
    <Screen>
      <Header title={$t("app.screens.MutedAndBlocked.muted_blocked", "Muted & blocked")} sub={$t("app.screens.MutedAndBlocked.undo_anything_here", "Undo anything here")} />
      <Segmented options={[{ key: 'glow', label: 'Glow' }, { key: 'hush', label: 'Hush' }]} value={mod} onChange={setMod} style={{ marginBottom: 10 }} />
      {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
        <Section title={`Muted · ${mutes.length}`}><Card>{mutes.length ? mutes.map((r: any) => <Row key={r.id} icon="eye" title={name(r)} sub={`${LABEL[r.targetType] ?? r.targetType}${r.until ? ` · until ${date(r.until)}` : ''}`} right={<Btn small kind="ghost" title={$t("app.screens.MutedAndBlocked.unmute", "Unmute")} onPress={() => undo(r.id)} />} />) : <Text style={T.small}>{$t("app.screens.MutedAndBlocked.nothing_muted", "Nothing muted.")}</Text>}</Card></Section>
        <Section title={`Hidden & not interested · ${hidden.length}`}><Card>{hidden.length ? hidden.map((r: any) => <Row key={r.id} icon="close" title={name(r)} sub={`${LABEL[r.targetType] ?? r.targetType} · ${r.kind === 'ni' ? 'Not interested' : 'Hidden'}`} right={<Btn small kind="ghost" title={$t("app.screens.MutedAndBlocked.undo", "Undo")} onPress={() => undo(r.id)} />} />) : <Text style={T.small}>{$t("app.screens.MutedAndBlocked.nothing_hidden", "Nothing hidden.")}</Text>}</Card></Section>
        <Section title={`Restricted · ${d.restricted.length}`}><Card>{d.restricted.length ? d.restricted.map((r: any) => <Row key={r.user.id} icon="eye" title={name(r)} sub={$t("app.screens.MutedAndBlocked.their_comments_only_show_to_them", "Their comments only show to them")} right={<Btn small kind="ghost" title={$t("app.screens.MutedAndBlocked.unrestrict", "Unrestrict")} onPress={() => unedge('restrict', r.user.id)} />} />) : <Text style={T.small}>{$t("app.screens.MutedAndBlocked.nobody_restricted", "Nobody restricted.")}</Text>}</Card></Section>
        <Section title={`Blocked · ${d.blocked.length}`}><Card>{mod === 'hush' ? <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.chat.screens.HushSettings.they_can_t_message_call_or_find_you", "They can't message, call or find you")}</Text> : null}{d.blocked.length ? d.blocked.map((r: any) => <Row key={r.user.id} icon="shield" title={name(r)} right={<Btn small kind="ghost" title={$t("app.screens.MutedAndBlocked.unblock", "Unblock")} onPress={() => unedge('block', r.user.id)} />} />) : <Text style={T.small}>{$t("app.screens.MutedAndBlocked.nobody_blocked", "Nobody blocked.")}</Text>}</Card></Section>
      </>}
      {toast}
    </Screen>
  );
}

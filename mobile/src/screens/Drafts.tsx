// Draftbox list: drafts saved from the composer on any of your devices. Tap to keep writing; delete what you don't need.
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Tag, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { Mo } from '../lib/motionKit';
import { listDrafts, deleteDraft, Draft } from '../lib/drafts';
import { online } from '../lib/api';
import { useFeature } from '../lib/config';
import { ago } from '../lib/util';

const KIND: Record<string, string> = { post: 'Drop', thought: 'Thought', story: 'Blink' };

export function Drafts({ navigation }: any) {
  const on = useFeature('drafts'); const [d, setD] = useState<{ items: Draft[]; max: number } | null>(null); const [err, setErr] = useState(''); const { toast, show } = useToast(); const [opened, setOpened] = useState('');
  const load = () => listDrafts().then(setD).catch(e => setErr(e.message));
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on && online()) { const unsub = navigation.addListener?.('focus', load); load(); return unsub; } }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.Drafts.drafts", "Drafts")} /><Text style={T.small}>{$t("app.screens.Drafts.draft_sync_is_switched_off", "Draft sync is switched off.")}</Text></Screen>;
  if (!online()) return <Screen><Header title={$t("app.screens.Drafts.drafts", "Drafts")} /><Text style={T.small}>{$t("app.screens.Drafts.go_online_to_see_drafts_from_all_your_de", "Go online to see drafts from all your devices.")}</Text></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Drafts.drafts", "Drafts")} sub={d ? `${d.items.length} of ${d.max} · synced across your devices` : 'Loading…'} />
      {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      {/* R72: useLeave('glow.r72_create_make_draft_delete_fold') (vl4-r72) when joined: the fold goes on the row that leaves, not the list */}{d?.items.map(x => (
        <Mo key={x.id} motionKey="glow.r72_create_make_draft_resume_zoom" trigger={opened === x.id}><Card holds onPress={() => { setOpened(x.id); navigation.navigate('NewPost', { draftId: x.id, mode: x.kind }); }} style={{ marginBottom: S.md, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={{ flex: 1 }}>
            <View style={{ flexDirection: 'row', gap: 6, marginBottom: 6 }}><Tag label={KIND[x.kind] ?? x.kind} />{x.body?.pollQ ? <Tag label={$t("app.screens.Drafts.poll", "POLL")} color={C.ink} bg={C.line} /> : null}</View>
            <Text style={T.h3} numberOfLines={2}>{x.title || x.body?.pollQ || 'Untitled draft'}</Text>
            <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Drafts.edited", "Edited")} {ago(x.updatedAt)}{x.device ? ` · on ${x.device}` : ''}</Text>
          </View>
          <Pressable onPress={() => deleteDraft(x.id).then(() => { show('Draft deleted'); load(); }).catch(e => show(e.message, 'err'))} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.screens.Drafts.delete_draft", "Delete draft")}><Icon name="trash" size={20} color={C.inkSoft} /></Pressable>
        </Card></Mo>))}
      {d && !d.items.length ? <Card style={{ alignItems: 'center', gap: 8 }}><Icon name="archive" size={28} color={C.inkSoft} /><Text style={T.h3}>{$t("app.screens.Drafts.no_drafts", "No drafts")}</Text><Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Drafts.start_writing_in_make_it_saves_here_auto", "Start writing in Make — it saves here automatically.")}</Text></Card> : null}
    </Screen>{toast}</View>
  );
}

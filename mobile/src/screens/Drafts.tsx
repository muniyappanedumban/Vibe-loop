// Draftbox list: drafts saved from the composer on any of your devices. Tap to keep writing; delete what you don't need.
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Row, Screen, Header, Card, Tag, Btn, Field, useToast, LoadState } from '../components/UI';
import { confirm } from '../lib/dialog';
import { Icon } from '../components/Icon';
import { Mo } from '../lib/motionKit';
import { listDrafts, deleteDraft, renameDraft, copyDraft, Draft } from '../lib/drafts';
import { online } from '../lib/api';
import { useSectionOn } from '../lib/useSection';
import { absUrl } from '../chat/media';
import { QuietHead, QuietThumb } from '../engines/QuietLook';
import { useFeature, useConfig } from '../lib/config';
import { ago } from '../lib/util';

const KIND: Record<string, string> = { post: 'Post', thought: 'Text post', story: 'Story' };

/** The first photo of a draft; a video has no still picture here. */
const photoOf = (d: Draft): string | null => { const b = d.body ?? {}, m = (Array.isArray(b.media) && b.media.length ? b.media : typeof b.mediaUrl === 'string' ? [{ url: b.mediaUrl, kind: b.mediaKind }] : []).find((x: any) => x?.url && x.kind !== 'video'); return m ? absUrl(d.view?.[m.url] ?? m.url) : null; };

/** What is in the draft, without opening the composer: its words, its photos (videos by name) and its poll. */
function Preview({ d }: { d: Draft }) {
  const b = d.body ?? {}; const media: { url: string; kind?: string }[] = Array.isArray(b.media) && b.media.length ? b.media : typeof b.mediaUrl === 'string' ? [{ url: b.mediaUrl, kind: b.mediaKind }] : [];
  const words = String(b.text || b.caption || ''); const photos = media.filter(m => m.kind !== 'video'), videos = media.length - photos.length;
  return <Card style={{ marginBottom: S.md }}>
    {words ? <Text style={T.body}>{words}</Text> : null}
    {photos.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{photos.map((m, i) => <Image key={m.url + i} source={{ uri: absUrl(d.view?.[m.url] ?? m.url) }} style={{ width: 88, height: 110, borderRadius: 10, backgroundColor: C.line }} accessibilityLabel={$t("app.screens.Drafts.photo", "Photo in this draft")} />)}</View> : null}
    {videos ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Drafts.videos", "Videos in this draft: {n}").replace('{n}', String(videos))}</Text> : null}
    {b.pollQ ? <Text style={[T.small, { marginTop: S.sm }]}>{String(b.pollQ)}</Text> : null}
    {!words && !media.length && !b.pollQ ? <Text style={T.small}>{$t("app.screens.Drafts.empty", "Nothing to show yet. Open the draft to continue.")}</Text> : null}
  </Card>;
}

/** S20.7: one place for everything that isn't out yet. The two other lists stay pages of their own. */
export function NotOutYet({ navigation }: any) {
  const planned = useSectionOn('Scheduled'), waiting = useFeature('outbox');
  return planned || waiting ? <Card style={{ marginBottom: S.md }}>
    {planned ? <Row icon="calendar" title={$t("app.screens.Drafts.scheduled", "Scheduled")} sub={$t("app.screens.Drafts.scheduled_sub", "Posts that go out later")} onPress={() => navigation.navigate('Scheduled')} /> : null}
    {waiting ? <Row icon="clock" title={$t("app.screens.Drafts.waiting", "Waiting to send")} sub={$t("app.screens.Drafts.waiting_sub", "Posts and messages that go when you're online")} onPress={() => navigation.navigate('Outbox')} /> : null}
  </Card> : null;
}

export function Drafts({ navigation }: any) {
  const on = useFeature('drafts'); const [d, setD] = useState<{ items: Draft[]; max: number } | null>(null); const [err, setErr] = useState(''); const { toast, show } = useToast(); const [opened, setOpened] = useState('');
  const manage = useConfig(s => (s.cfg.features as any).draftsManage === true); const [look, setLook] = useState(''); const [name, setName] = useState(''); const [busy, setBusy] = useState(false);   // R187 §17 (OFF): preview, name, copy
  const act = (p: Promise<unknown>, done: string) => { setBusy(true); p.then(() => { show(done); return load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const load = () => listDrafts().then(r => { setD(r); setErr(''); }).catch(e => setErr(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again.")));
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on && online()) { const unsub = navigation.addListener?.('focus', load); load(); return unsub; } }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.Drafts.drafts", "Drafts")} /><Text style={T.small}>{$t("app.screens.Drafts.draft_sync_is_switched_off", "Draft sync is switched off.")}</Text><View style={{ height: S.md }} /><NotOutYet navigation={navigation} /></Screen>;
  if (!online()) return <Screen><Header title={$t("app.screens.Drafts.drafts", "Drafts")} /><Text style={T.small}>{$t("app.screens.Drafts.go_online_to_see_drafts_from_all_your_de", "Go online to see drafts from all your devices.")}</Text><View style={{ height: S.md }} /><NotOutYet navigation={navigation} /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.Drafts.drafts", "Drafts")} sub={d ? `${d.items.length} of ${d.max} · synced across your devices` : 'Loading…'} />
      {d?.items.length ? <QuietHead who="drafts" line={$t("app.engines.QuietLook.half", "Half made, still yours")} small={$t("app.engines.QuietLook.half_small", "Tap one to go on with it.")} /> : null}
      <NotOutYet navigation={navigation} />
      {err || !d ? <LoadState loading={!d && !err} err={err || null} onRetry={() => { setErr(''); load(); }} /> : null}
      {/* R72: useLeave('glow.r72_create_make_draft_delete_fold') (vl4-r72) when joined: the fold goes on the row that leaves, not the list */}{d?.items.map(x => (
        <Mo key={x.id} motionKey="glow.r72_create_make_draft_resume_zoom" trigger={opened === x.id}><Card holds onPress={() => { setOpened(x.id); navigation.navigate('NewPost', { draftId: x.id, mode: x.kind }); }} style={{ marginBottom: S.md, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <QuietThumb who={x.title || x.id} uri={photoOf(x)} />
          <View style={{ flex: 1 }}>
            <View style={{ flexDirection: 'row', gap: 6, marginBottom: 6 }}><Tag label={KIND[x.kind] ?? x.kind} />{x.body?.pollQ ? <Tag label={$t("app.screens.Drafts.poll", "POLL")} color={C.ink} bg={C.line} /> : null}</View>
            <Text style={T.h3} numberOfLines={2}>{x.title || x.body?.pollQ || 'Untitled draft'}</Text>
            <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Drafts.edited", "Edited")} {ago(x.updatedAt)}{x.device ? ` · on ${x.device}` : ''}</Text>
          </View>
          {manage ? <Pressable onPress={() => { setLook(look === x.id ? '' : x.id); setName(x.body?.draftName ?? ''); }} hitSlop={10} accessibilityRole="button" accessibilityState={{ expanded: look === x.id }} accessibilityLabel={$t("app.screens.Drafts.preview", "Preview, name or copy this draft")}><Icon name="eye" size={20} color={C.inkSoft} /></Pressable> : null}
          <Pressable onPress={async () => { if (!(await confirm({ title: $t("app.ux6.delete_draft_q", "Delete this draft?"), message: $t("app.ux6.delete_draft_m", "It goes from all your devices."), ok: $t("app.ux6.delete", "Delete"), destructive: true }))) return; deleteDraft(x.id).then(() => { show('Draft deleted'); load(); }).catch(e => show(e.message, 'err')); }} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.screens.Drafts.delete_draft", "Delete draft")}><Icon name="trash" size={20} color={C.inkSoft} /></Pressable>
        </Card>{manage && look === x.id ? <Preview d={x} /> : null}
          {manage && look === x.id ? <View style={{ marginBottom: S.md }}>
            <Field label={$t("app.screens.Drafts.name", "Draft name")} value={name} onChangeText={setName} maxLength={80} placeholder={$t("app.screens.Drafts.name_hint", "Only you see this name")} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
              <Btn small title={$t("app.screens.Drafts.save_name", "Save name")} disabled={busy || name.trim() === (x.body?.draftName ?? '')} onPress={() => act(renameDraft(x.id, name), $t("app.screens.Drafts.named", "Name saved"))} />
              <Btn small kind="ghost" icon="copy" title={$t("app.screens.Drafts.copy", "Make a copy")} disabled={busy} onPress={() => act(copyDraft(x.id), $t("app.screens.Drafts.copied", "Copy made"))} />
            </View></View> : null}
        </Mo>))}
      {d && !d.items.length ? <Card style={{ alignItems: 'center', gap: 8 }}><Icon name="archive" size={28} color={C.inkSoft} /><Text style={T.h3}>{$t("app.screens.Drafts.no_drafts", "No drafts")}</Text><Text style={[T.small, { textAlign: 'center' }]}>{$t("app.screens.Drafts.start_writing_in_make_it_saves_here_auto", "Start writing in Make — it saves here automatically.")}</Text></Card> : null}
    </Screen>{toast}</View>
  );
}

import { CalmCard } from './SocialMore';
import { OffNote } from '../components/OffNote';
// Comments that wait for the author of a Drop, and who else's comments should wait (features.commentFilters, strict OFF). Server: comment_review.py.
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { isVideoUrl } from '../lib/uploads';
import { VideoClip } from '../components/VideoClip';
import { VibeMoji } from '../components/VibeMoji';
import { mediaUri } from '../lib/mediaUri';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { useSocial } from '../store/useSocial';
import { shown } from '../lib/gone';
import { Btn, Card, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';

type Held = { id: string; postId: string; by: string; user?: { id: string; name: string; handle?: string } | null; text: string; at: number; mediaUrl?: string | null; moji?: number | null; postText: string };
const useReviewOn = () => useConfig(c => (c.cfg.features as any).commentFilters === true);

/** In Comment Guard: whose comments wait, and the way to the waiting ones. */
export function CommentReviewRows({ navigation, show }: { navigation: any; show: (m: string, k?: 'err') => void }) {
  const on = useReviewOn(); const p = useSocial(s => s.privacy); const [busy, setBusy] = useState(false);
  if (!online()) return null; if (!on) return <CalmCard show={show} />;      // quiet time has its own switch
  const set = async (k: 'guardStrangers' | 'guardNew', v: boolean) => {   // only this choice is sent, and shown once it is saved
    if (busy) return; setBusy(true); const who = scope();
    try { await call('PUT', '/social-prefs', { privacy: { [k]: v } }); if (same(who)) useSocial.setState(s => ({ privacy: { ...s.privacy, [k]: v } })); }
    catch (e: any) { if (same(who)) show(e.message, 'err'); } finally { setBusy(false); }
  };
  const row = (k: 'guardStrangers' | 'guardNew', title: string) => <Row icon="user" title={title} sub={$t("app.screens.HeldComments.wait_sub", "They wait until you allow them")} right={<Toggle value={p[k] === true} onChange={v => { set(k, v); }} label={title} />} />;
  return <><CalmCard show={show} />
    {row('guardStrangers', $t("app.screens.HeldComments.strangers", "Review people who don’t follow you"))}
    {row('guardNew', $t("app.screens.HeldComments.new_accounts", "Review accounts newer than a week"))}
    <Row icon="chat" title={$t("app.screens.HeldComments.title", "Comments to review")} sub={$t("app.screens.HeldComments.row_sub", "Only you can see these")} onPress={() => navigation.navigate('HeldComments')} />
  </>;
}

export function HeldComments({ navigation }: any) {
  const on = useReviewOn(); const me = useSession(s => s.activeId); const blocked = useSocial(s => s.blocked); const { toast, show } = useToast(); const turn = useRef(0);
  const [all, setAll] = useState<Held[] | null>(null); const [next, setNext] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [sure, setSure] = useState<string | null>(null);
  const load = useCallback((before?: string) => {
    const mine = ++turn.current, who = scope(), wanted = () => mine === turn.current && same(who); setErr(null); if (!on || !online()) return;
    call<{ items: Held[]; next: string | null }>('GET', `/me/comments/held${before ? `?before=${encodeURIComponent(before)}` : ''}`).then(r => { if (wanted()) { setAll(x => (before && x ? [...x, ...r.items] : r.items)); setNext(r.next); } }).catch(e => { if (wanted()) setErr(e.message); });
  }, [on, me]);
  useEffect(() => { setAll(null); setNext(null); setSure(null); load(); return () => { turn.current++; }; }, [load]);
  const act = async (c: Held, method: 'POST' | 'DELETE') => {
    if (busy) return; setBusy(true); const who = scope();
    try { await call(method, method === 'POST' ? `/comments/${c.id}/allow` : `/comments/${c.id}`); if (same(who)) { setSure(null); setAll(x => x && x.filter(y => y.id !== c.id)); show(method === 'POST' ? $t("app.screens.HeldComments.allowed", "Everyone can see it now") : $t("app.screens.HeldComments.deleted", "Comment deleted")); } }
    catch (e: any) { if (same(who)) show(e.message, 'err'); } finally { setBusy(false); }
  };
  const title = $t("app.screens.HeldComments.title", "Comments to review");
  if (!on) return <Screen><Header title={title} /><OffNote text={$t("app.screens.HeldComments.off", "This isn’t available right now.")} of={['commentFilters']} /></Screen>;
  const items = all ? shown(blocked, all) : null;
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => load()}>
    <Header title={title} sub={$t("app.screens.HeldComments.row_sub", "Only you can see these")} />
    {!items || err || !items.length ? <LoadState loading={!items && !err && online()} err={err} offline={!online()} onRetry={() => load()} empty={items && !items.length && !next ? $t("app.screens.HeldComments.none", "No comments are waiting.") : null} /> : null}
    {(items ?? []).map(c => <Card key={c.id} style={{ marginBottom: S.sm, gap: S.sm }}>
      <Row icon="user" title={c.user?.name ?? ''} sub={c.postText ? `${$t("app.screens.HeldComments.on_drop", "On your Drop")}: ${c.postText}` : $t("app.screens.HeldComments.on_drop", "On your Drop")} onPress={() => navigation.navigate('CreatorProfile', { id: c.by })} />
      {c.text ? <Text selectable style={T.body}>{c.text}</Text> : null}
      {c.moji ? <VibeMoji id={c.moji} size={56} /> : null}
      {c.mediaUrl ? (isVideoUrl(c.mediaUrl) ? <View accessibilityLabel={$t("app.screens.HeldComments.video", "Video in this comment")} style={{ width: 200, borderRadius: 14, overflow: 'hidden' }}><VideoClip uri={mediaUri(c.mediaUrl)!} h={260} autoPlay={false} localSound seek /></View>
        : <Image source={{ uri: mediaUri(c.mediaUrl)! }} accessible accessibilityLabel={$t("app.screens.HeldComments.photo", "Photo in this comment")} style={{ width: 180, height: 180, borderRadius: 14, backgroundColor: C.line }} />) : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{sure === c.id
        ? <><Btn small kind="danger" disabled={busy} title={$t("app.screens.HeldComments.yes_delete", "Yes, delete")} onPress={() => act(c, 'DELETE')} /><Btn small kind="ghost" title={$t("app.screens.HeldComments.keep", "Keep")} onPress={() => setSure(null)} /></>
        : <><Btn small disabled={busy} title={$t("app.screens.HeldComments.allow", "Allow")} onPress={() => act(c, 'POST')} /><Btn small kind="ghost" title={$t("app.screens.HeldComments.delete", "Delete")} onPress={() => setSure(c.id)} /></>}</View>
    </Card>)}
    {next ? <Btn kind="ghost" title={$t("app.screens.HeldComments.more", "Show more")} onPress={() => load(next)} /> : null}
  </Screen>{toast}</View>;
}

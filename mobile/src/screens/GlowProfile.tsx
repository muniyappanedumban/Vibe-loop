import { vsp } from '../theme/tokens';
import { ProfileNotesPref } from '../components/ProfileNote';
import { StoryCommentsChoice } from '../components/StoryMore';
import { OffNote } from '../components/OffNote';
import { ArrangePosts, FriendsLikesChoice } from '../components/SocialExtras';
// Glow gaps batch 2 (tab vibeloop7; server backend/app/glow_profile.py): Profile Preview + Preview Grid, Thought Chain, profile layout and
// hidden numbers. Each reads its own switch with === true.
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { T, S } from '../theme/tokens';
import { Screen, Header, Card, Chip, Row, Toggle, useToast, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { useSwitch } from '../lib/config';
import { useSocial } from '../store/useSocial';
import { Mo } from '../lib/motionKit';

const Off = ({ of }: { of?: string[] }) => <OffNote text={$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")} of={of} />;
type Tile = { id: string; text?: string; kind?: string; scheduled?: boolean; pinned?: boolean; audience?: string };

function Grid({ items }: { items: Tile[] }) {
  const nav = useNavigation<any>();
  return <Mo motionKey="glow.r72_discover_search_typeahead_row_stagger" trigger={items.length} style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 4 }}>
    {items.map(p => <Pressable key={p.id} accessibilityRole="button" onPress={() => nav.navigate('PostDetail', { id: p.id })} style={{ width: '32%', aspectRatio: 1 }}>
      <Card style={{ flex: 1, padding: vsp(6) }}>
        <Text style={T.small} numberOfLines={4}>{p.text || p.kind}</Text>
        {p.scheduled ? <Text style={T.small}>{$t("app.screens.GlowProfile.scheduled", "Scheduled")}</Text> : p.pinned ? <Text style={T.small}>{$t("app.screens.GlowProfile.pinned", "Pinned")}</Text> : null}
      </Card></Pressable>)}
  </Mo>;
}

/** L1281 + L1081: my profile as a stranger sees it, and my grid with what is scheduled in its place. */
export function ProfilePreview() {
  const on = useSwitch('profilePreview'); const [as, setAs] = useState<'stranger' | 'grid'>('stranger'); const [items, setItems] = useState<Tile[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setItems(null); setErr(null); call<any>('GET', as === 'grid' ? '/me/grid-preview' : '/me/preview').then(r => setItems(r.items ?? r.posts ?? [])).catch(e => setErr(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again."))); };
  useEffect(() => { if (on) load(); }, [as, on]);
  return <Screen><Header title={$t("app.screens.GlowProfile.preview_title", "Preview my profile")} sub={$t("app.screens.GlowProfile.preview_sub", "See what others see, and how your grid will look")} />
    {!on ? <Off of={['profilePreview']} /> : <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: S.md }}>
        <Chip label={$t("app.screens.GlowProfile.as_others", "As others see it")} active={as === 'stranger'} onPress={() => setAs('stranger')} />
        <Chip label={$t("app.screens.GlowProfile.my_grid", "My grid with scheduled")} active={as === 'grid'} onPress={() => setAs('grid')} />
      </View>
      {err || !items ? <LoadState loading={!err} err={err} onRetry={load} /> : items.length ? <Grid items={items} /> : <LoadState empty={as === 'stranger' ? $t("app.screens.GlowProfile.nothing_public", "Someone who doesn't follow you sees no Drops.") : $t("app.screens.GlowProfile.no_drops", "No Drops yet.")} {...nextStep({ route: 'NewPost', params: { mode: 'post' }, title: $t('app.next.post', 'Make a post') })} />}
    </>}</Screen>;
}

/** L1138: a chain of thoughts, oldest first. */
export function ThoughtChain({ route }: any) {
  const on = useSwitch('thoughtChains'); const id: string = route?.params?.id ?? ''; const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); setItems(null); call<any>('GET', `/posts/${id}/chain`).then(r => setItems(r.items ?? [])).catch(e => setErr(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again."))); };
  useEffect(() => { if (on && id) load(); }, [id, on]);
  return <Screen><Header title={$t("app.screens.GlowProfile.chain_title", "Thought chain")} sub={$t("app.screens.GlowProfile.chain_sub", "Connected thoughts, in the order they were written")} />
    {!on ? <Off of={['thoughtChains']} /> : err || !items || !items.length ? <LoadState loading={!err && !items && !!id} err={err} onRetry={load} empty={items || !id ? $t("app.ux6.chain_empty", "This chain has no thoughts to show.") : null} /> : items.map((p, i) => <Card key={p.id} style={{ marginBottom: S.sm }}>
      <Text style={T.small}>{`${i + 1} / ${items!.length}`}</Text><Text style={T.body}>{p.text}</Text></Card>)}
  </Screen>;
}

/** L1138 on the page of a thought: open its chain; the author also puts it after an earlier thought of their own, or takes it out. */
export function ThoughtLinks({ p, show }: { p: any; show: (m: string, k?: 'err') => void }) {
  const on = useSwitch('thoughtChains') && p.kind === 'thought' && !p.scheduled; const nav = useNavigation<any>();
  const [n, setN] = useState(0); const [list, setList] = useState<any[] | null>(null); const [tied, setTied] = useState(!!p.canvas?.chainOf); const [busy, setBusy] = useState(false);
  const count = () => call<any>('GET', `/posts/${encodeURIComponent(p.id)}/chain`).then(r => setN(r.items.length)).catch(() => {});
  useEffect(() => { setTied(!!p.canvas?.chainOf); setList(null); setN(0); if (on) count(); }, [p.id, on]);
  if (!on || (!p.mine && n < 2)) return null;
  const put = (after: string | null) => { if (busy) return; setBusy(true); call('PUT', `/posts/${encodeURIComponent(p.id)}/chain`, { after }).then(() => { setTied(!!after); setList(null); return count(); }).catch(e => show(e?.message ?? $t("app.screens.GlowProfile.chain_failed", "That did not work. Try again."), 'err')).finally(() => setBusy(false)); };
  const pick = () => { if (list) { setList(null); return; } call<any>('GET', '/users/me/posts').then(r => setList((r.items ?? []).filter((x: any) => x.kind === 'thought' && x.id !== p.id && !x.scheduled).slice(0, 20))).catch(e => show(e?.message ?? $t("app.screens.GlowProfile.chain_failed", "That did not work. Try again."), 'err')); };
  return <Card style={{ marginTop: S.sm }}>
    {n > 1 ? <Row icon="link" title={$t("app.screens.GlowProfile.chain_title", "Thought chain")} sub={$t("app.screens.GlowProfile.chain_count", "{n} thoughts").replace('{n}', String(n))} onPress={() => nav.navigate('ThoughtChain', { id: p.id })} /> : null}
    {p.mine ? tied ? <Row icon="close" title={$t("app.screens.GlowProfile.chain_out", "Take this thought out of the chain")} onPress={() => put(null)} />
      : <Row icon="plus" title={$t("app.screens.GlowProfile.chain_add", "Put it after an earlier thought")} onPress={pick} /> : null}
    {list ? list.length ? list.map(x => <Row key={x.id} title={String(x.text || $t("app.screens.GlowProfile.chain_untitled", "A thought")).slice(0, 80)} onPress={() => put(x.id)} />) : <Text style={T.small}>{$t("app.screens.GlowProfile.chain_none", "You have no other thoughts yet.")}</Text> : null}
  </Card>;
}

type Layout = 'grid' | 'list' | 'featured';
/** L67 layout + L1676 hidden numbers. */
export function ProfileOptions() {
  const layoutOn = useSwitch('profileLayout'); const metricsOn = useSwitch('hideMetrics'); const p = useSocial(s => s.privacy); const setPrivacy = useSocial(s => s.setPrivacy);
  const [layout, setLayout] = useState<Layout>('grid'); const orderOn = useSwitch('profileOrder'), friendsOn = useSwitch('videosFriends'); const { show, toast } = useToast();
  useEffect(() => { if (layoutOn) call<any>('GET', '/users/me/layout').then(r => setLayout(r.layout)).catch(() => {}); }, [layoutOn]);
  const pick = (l: Layout) => { const was = layout; setLayout(l); call('PUT', '/me/profile-layout', { layout: l }).catch((e: any) => { setLayout(was); show(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err'); }); };
  return <><Screen><Header title={$t("app.screens.GlowProfile.options_title", "Profile look and numbers")} sub={$t("app.screens.GlowProfile.options_sub", "How your profile is laid out and which numbers others see")} />
    {!layoutOn && !metricsOn && !orderOn && !friendsOn ? <Off /> : null}
    <ArrangePosts show={show} /><FriendsLikesChoice /><StoryCommentsChoice />
    {layoutOn ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.GlowProfile.layout", "Layout")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginTop: S.sm }}>
        <Chip label={$t("app.screens.GlowProfile.layout_grid", "Grid")} active={layout === 'grid'} onPress={() => pick('grid')} />
        <Chip label={$t("app.screens.GlowProfile.layout_list", "List")} active={layout === 'list'} onPress={() => pick('list')} />
        <Chip label={$t("app.screens.GlowProfile.layout_featured", "Pinned first")} active={layout === 'featured'} onPress={() => pick('featured')} />
      </View></Card> : null}
    {metricsOn ? <Card>
      <ProfileNotesPref Row={Row} Toggle={Toggle} />
      <Row icon="eye" title={$t("app.screens.GlowProfile.hide_views", "Hide view counts")} right={<Toggle value={!!p.hideViews} onChange={v => setPrivacy('hideViews', v)} label={$t("app.screens.GlowProfile.hide_views", "Hide view counts")} />} />
      <Row icon="send" title={$t("app.screens.GlowProfile.hide_shares", "Hide share counts")} right={<Toggle value={!!p.hideShares} onChange={v => setPrivacy('hideShares', v)} label={$t("app.screens.GlowProfile.hide_shares", "Hide share counts")} />} />
      <Row icon="chat" title={$t("app.screens.GlowProfile.hide_comment_count", "Hide comment counts")} right={<Toggle value={!!p.hideCommentCount} onChange={v => setPrivacy('hideCommentCount', v)} label={$t("app.screens.GlowProfile.hide_comment_count", "Hide comment counts")} />} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.GlowProfile.you_still_see", "You still see your own numbers.")}</Text>
    </Card> : null}
  </Screen>{toast}</>;
}

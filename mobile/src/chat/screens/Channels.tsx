import { withParams } from '../../components/RouteGuard';
import { vfs, vsp } from '../../theme/tokens';
import { inkOn } from '../../lib/contrast';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { ListSkeleton, Fx, useMotion } from '../../lib/motion';
// Hush broadcast channels (vlq #75): one-to-many updates. Owner posts; subscribers read, react and can mute.
// API: /channels (discover/create), /channels/mine, /channels/{id}(/subscribe|/mute|/posts|/posts/{pid}/react). Switch: features.broadcastChannels.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HushSponsoredRow } from '../../components/Sponsored';
import { View, Text, Pressable } from 'react-native';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { MoodRow } from '../SendFx';
import { CScreen, CTop, CHeader, CIconBtn, CCard, CBtn, CChip, CInput, CToggleRow, useCToast, ct, when } from '../ui';
import { call } from '../../lib/api';
import { MoreRows } from '../../components/ShowMore';
import { useConfig, useFeature } from '../../lib/config';
import { VLEmoji } from '../../components/VLEmoji';
import { ChannelThread, ThreadsToggle } from '../ChannelThread';
import { count } from '../../lib/plural';

type Channel = { id: string; name: string; about: string; public: boolean; subscribers: number; posts: number; lastPostAt: number | null;
  owner: { id: string; handle: string; name: string } | null; mine: boolean; subscribed: boolean; muted: boolean; suspended: boolean };
type CPost = { id: string; text: string; mediaUrl: string | null; reactions: Record<string, number>; myReaction: string | null; at: number };
const EMOJI: [string, string][] = [['heart', '❤️'], ['fire', '🔥'], ['laugh', '😂'], ['wow', '😮'], ['sad', '😢'], ['clap', '👏']];
// R165 proof (features.vibeMarks ON): the reactions are drawn by VLEmoji (rows VL_REACT_*); OFF stays exactly as above.
const REACT_LABEL: Record<string, () => string> = {
  heart: () => $t("app.chat.screens.Channels.react_heart", "Love"), fire: () => $t("app.chat.screens.Channels.react_fire", "Fire"),
  laugh: () => $t("app.chat.screens.Channels.react_laugh", "Funny"), wow: () => $t("app.chat.screens.Channels.react_wow", "Wow"),
  sad: () => $t("app.chat.screens.Channels.react_sad", "Sad"), clap: () => $t("app.chat.screens.Channels.react_clap", "Applause") };

function Off() { return <CScreen><CTop title={$t("app.chat.screens.Channels.channels", "Channels")} /><Text style={ct.small}>{$t("app.chat.screens.Channels.channels_are_switched_off_right_now", "Channels are switched off right now.")}</Text></CScreen>; }

function Row({ c, onPress, right }: { c: Channel; onPress: () => void; right?: React.ReactNode }) {
  return (
    <MoodRow><CCard onPress={onPress} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ width: 44, height: 44, borderRadius: 14, backgroundColor: CC.teal, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="speaker" color={inkOn(CC.teal)} /></View>
      <View style={{ flex: 1 }}>
        <Text style={ct.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.name}{c.public ? '' : ' · private'}</Text>
        <Text style={ct.small} numberOfLines={2}>{c.owner?.handle} · {count(c.subscribers, $t("app.chat.screens.Channels.subscriber", "subscriber"), $t("app.chat.screens.Channels.subscriber_other", "subscribers"))}{c.lastPostAt ? ` · ${when(c.lastPostAt)}` : ''}{c.muted ? ' · muted' : ''}</Text>
      </View>
      {right}
    </CCard></MoodRow>
  );
}

export function Channels({ navigation }: any) {
  const on = useFeature('broadcastChannels');
  const [mine, setMine] = useState<{ owned: Channel[]; subscribed: Channel[] } | null>(null);
  const [d, setD] = useState<{ path: string; r: any } | null>(null); const others = (r: any): Channel[] => (r?.items ?? []).filter((c: Channel) => !c.subscribed); const found = others(d?.r); const [q, setQ] = useState(''); const [err, setErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false); const [name, setName] = useState(''); const [about, setAbout] = useState(''); const [pub, setPub] = useState(true);
  const { toast, show } = useCToast(); const moCh = useMotion('hush.channels'); const turn = useRef(0);      // two words typed fast: the later answer counts
  const load = useCallback(async () => {
    const path = `/channels${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`; const n = ++turn.current;
    try { const [m, r] = await Promise.all([call<any>('GET', '/channels/mine'), call<any>('GET', path)]); if (n !== turn.current) return; setMine(m); setD({ path, r }); setErr(null); }
    catch (e: any) { if (n === turn.current) setErr(e?.message ?? $t('app.chat.screens.Channels.could_not_load_channels', 'Could not load channels')); }
  }, [q]);
  useEffect(() => { if (on) { const t = setTimeout(load, 300); return () => clearTimeout(t); } }, [load, on]);
  useEffect(() => navigation.addListener?.('focus', () => on && load()), [navigation, load, on]);
  if (!on) return <Off />;
  const create = async () => {
    try { const c = await call<Channel>('POST', '/channels', { name: name.trim(), about: about.trim(), public: pub }); setCreating(false); setName(''); setAbout(''); show(`Created ${c.name}`); navigation.navigate('Channel', { id: c.id }); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.Channels.could_not_create', 'Could not create'), true); }
  };
  const row = (c: Channel) => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })}
    right={<CBtn small title={$t("app.chat.screens.Channels.subscribe", "Subscribe")} onPress={async () => { try { await call('POST', `/channels/${c.id}/subscribe`); show(`Subscribed to ${c.name}`); load(); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.Channels.failed', 'Failed'), true); } }} />} />;
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CTop title={$t("app.chat.screens.Channels.channels", "Channels")} right={<CIconBtn name="plus" label={$t("app.chat.screens.Channels.start_a_channel", "Start a channel")} onPress={() => setCreating(!creating)} />} />
      <Text style={[ct.small, { marginBottom: 10 }]}>{$t("app.chat.screens.Channels.one_to_many_updates_only_the_owner_posts", "One-to-many updates. Only the owner posts; subscribers read and react. Channel posts never carry ads.")}</Text>
      {creating ? (
        <CCard style={{ marginBottom: 12 }}>
          <CInput label={$t("app.chat.screens.Channels.channel_name", "Channel name")} placeholder={$t("app.chat.screens.Channels.e_g_chai_comedy_updates", "e.g. Chai comedy updates")} value={name} onChangeText={setName} maxLength={60} />
          <CInput label={$t("app.chat.screens.Channels.about_optional", "About (optional)")} placeholder={$t("app.chat.screens.Channels.what_subscribers_get", "What subscribers get")} value={about} onChangeText={setAbout} maxLength={300} />
          <CToggleRow value={pub} onChange={setPub} label={$t("app.chat.screens.Channels.public_anyone_can_find_it", "Public — anyone can find it")} />
          <CBtn title={$t("app.chat.screens.Channels.create_channel", "Create channel")} disabled={name.trim().length < 3} onPress={create} style={{ marginTop: 8 }} />
        </CCard>
      ) : null}
      {err ? <View style={{ marginBottom: 8, gap: 6, alignItems: 'flex-start' }}><Text style={{ color: '#C2334A' }} accessibilityLiveRegion="polite">{err}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></View> : null}
      {!mine && !err ? <ListSkeleton hush rows={3} label={$t("app.chat.screens.Channels.loading_channels", "Loading channels")} /> : null}
      {mine?.owned.length ? <><Text style={[ct.tiny, { marginBottom: 8 }]}>{$t("app.chat.screens.Channels.your_channels", "YOUR CHANNELS")}</Text>{mine.owned.map(c => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })} />)}</> : null}
      {mine?.subscribed.length ? <><Text style={[ct.tiny, { marginVertical: 8 }]}>{$t("app.chat.screens.Channels.subscribed", "SUBSCRIBED")}</Text><Fx on={moCh} kind="rise" changesOnly trigger={mine.subscribed.length}>{mine.subscribed.map(c => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })} />)}</Fx></> : null}
      <Text style={[ct.tiny, { marginVertical: 8 }]}>{$t("app.chat.screens.Channels.discover", "Discover")}</Text>
      <CInput placeholder={$t("app.chat.screens.Channels.search_channels", "Search channels")} value={q} onChangeText={setQ} />
      <HushSponsoredRow place="hush_channels" />
      {found.map(row)}{d ? <MoreRows path={d.path} first={d.r} read={others} row={row} button={CBtn} /> : null}
      {mine && !found.length && !d?.r.nextCursor ? <Text style={ct.small}>{q.trim() ? 'No channels match.' : 'Nothing new to discover yet.'}</Text> : null}
    </CScreen>{toast}</View>
  );
}

function ChannelPage({ navigation, route }: any) {
  const id: string = route?.params?.id; const on = useFeature('broadcastChannels');
  const [c, setC] = useState<Channel | null>(null); const [posts, setPosts] = useState<CPost[]>([]); const [next, setNext] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const { toast, show } = useCToast(); const vlOn = useConfig(st => (st.cfg.features as Record<string, unknown>).vibeMarks === true);
  const load = useCallback(async () => {
    try {
      const ch = await call<Channel>('GET', `/channels/${id}`); setC(ch);
      if (ch.public || ch.subscribed || ch.mine) { const r = await call<any>('GET', `/channels/${id}/posts`); setPosts(r.items); setNext(r.next); } else setPosts([]);
      setErr(null);
    } catch (e: any) { setErr(e?.message ?? $t('app.chat.screens.Channels.could_not_open_the_channel', 'Could not open the channel')); }
  }, [id]);
  usePulled(() => { if (on && id) load(); });
  useEffect(() => { if (on && id) load(); }, [load, on, id]);
  if (!on) return <Off />;
  const act = async (fn: () => Promise<any>, ok?: string) => { try { await fn(); if (ok) show(ok); await load(); } catch (e: any) { show(e?.message ?? $t('app.chat.screens.Channels.failed', 'Failed'), true); } };
  const react = async (p: CPost, emoji: string) => {
    try { const r = await call<CPost>('POST', `/channels/${id}/posts/${p.id}/react`, { emoji: p.myReaction === emoji ? null : emoji }); setPosts(xs => xs.map(x => x.id === p.id ? r : x)); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.Channels.failed', 'Failed'), true); }
  };
  const post = async () => {
    setBusy(true);
    try { const p = await call<CPost>('POST', `/channels/${id}/posts`, { text: text.trim() }); setPosts(xs => [p, ...xs]); setText(''); show($t('app.chat.screens.Channels.posted_to_subscribers', 'Posted to subscribers')); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.Channels.could_not_post', 'Could not post'), true); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><CScreen>
      <CHeader title={c?.name ?? $t('app.chat.screens.Channels.channel', 'Channel')} sub={c ? `${c.owner?.handle ?? ''} · ${count(c.subscribers, $t("app.chat.screens.Channels.subscriber", "subscriber"), $t("app.chat.screens.Channels.subscriber_other", "subscribers"))}${c.public ? '' : ' · private'}` : undefined} />
      {err ? <View style={{ gap: 6, alignItems: 'flex-start' }}><Text style={{ color: '#C2334A' }} accessibilityLiveRegion="polite">{err}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></View> : null}
      {!c && !err ? <ListSkeleton hush rows={3} label={$t("app.chat.screens.Channels.loading_channels", "Loading channels")} /> : null}
      {c ? <>
        {c.about ? <Text style={[ct.small, { marginBottom: 10 }]}>{c.about}</Text> : null}
        {c.suspended ? <Text style={{ color: '#C2334A', marginBottom: 10 }}>{$t("app.chat.screens.Channels.this_channel_is_suspended_by_the_vibeloo", "This channel is suspended by the LoopVib team.")}</Text> : null}
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          {!c.mine ? (c.subscribed
            ? <><CBtn small kind="ghost" title={c.muted ? 'Unmute' : 'Mute'} onPress={() => act(() => call('POST', `/channels/${id}/mute`, { muted: !c.muted }), c.muted ? 'Notifications on' : 'Muted')} />
                <CBtn small kind="ghost" title={$t("app.chat.screens.Channels.unsubscribe", "Unsubscribe")} onPress={() => act(() => call('DELETE', `/channels/${id}/subscribe`), 'Unsubscribed')} /></>
            : <CBtn small title={$t("app.chat.screens.Channels.subscribe", "Subscribe")} onPress={() => act(() => call('POST', `/channels/${id}/subscribe`), 'Subscribed')} />) : null}
        </View>
        {c.mine && !c.suspended ? (
          <CCard style={{ marginBottom: 12 }}>
            <CInput placeholder={$t("app.chat.screens.Channels.post_an_update_to_your_subscribers", "Post an update to your subscribers")} value={text} onChangeText={setText} multiline maxLength={2000} />
            <CBtn small title={busy ? 'Posting…' : 'Post update'} disabled={busy || !text.trim()} onPress={post} />
          </CCard>
        ) : null}
        {!c.public && !c.subscribed && !c.mine ? <Text style={ct.small}>{$t("app.chat.screens.Channels.subscribe_to_read_this_private_channel", "Subscribe to read this private channel.")}</Text> : null}
        <ThreadsToggle cid={id} mine={!!c.mine} />
        {posts.map(p => (
          <CCard key={p.id} style={{ marginBottom: 8 }}>
            <Text style={{ color: CC.ink, fontSize: vfs(15), lineHeight: 22 }}>{p.text}</Text>
            <Text style={[ct.tiny, { marginTop: 6 }]}>{when(p.at)}</Text>
            <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
              {vlOn ? EMOJI.map(([k]) => <View key={k} style={{ flexDirection: 'row', alignItems: 'center' }}>
                <VLEmoji id={`VL_REACT_${k.toUpperCase()}`} size={22} color={CC.ink} tint={CC.tealSoft} edge={CC.teal} label={REACT_LABEL[k]()} state={p.myReaction === k ? 'active' : 'inactive'} onPress={() => react(p, k)} />
                {p.reactions[k] ? <Text style={ct.small}>{p.reactions[k]}</Text> : null}</View>)
              : EMOJI.map(([k, e]) => <CChip key={k} label={`${e} ${p.reactions[k] ?? ''}`.trim()} active={p.myReaction === k} onPress={() => react(p, k)} />)}
              {c.mine ? <Pressable hitSlop={{ top: 8, bottom: 8, left: 4, right: 4 }} onPress={() => act(() => call('DELETE', `/channels/${id}/posts/${p.id}`), 'Deleted')} accessibilityRole="button" accessibilityLabel={$t("app.chat.screens.Channels.delete_update", "Delete update")} style={{ padding: vsp(6) }}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable> : null}
            </View>
            <ChannelThread cid={id} pid={p.id} owner={!!c.mine} />
          </CCard>
        ))}
        {c && !posts.length && (c.public || c.subscribed || c.mine) ? <Text style={ct.small}>{$t("app.chat.screens.Channels.no_updates_yet", "No updates yet.")}</Text> : null}
        {next ? <CBtn small kind="ghost" title={$t("app.chat.screens.Channels.older_updates", "Older updates")} onPress={async () => { try { const r = await call<any>('GET', `/channels/${id}/posts?before=${next}`); setPosts(xs => [...xs, ...r.items]); setNext(r.next); } catch (e: any) { show(e?.message || $t("app.ux6.load_failed", "Couldn't load this. Try again."), true); } }} /> : null}
      </> : null}
    </CScreen>{toast}</View>
  );
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const Channel = withParams(ChannelPage, ['id'], 'Channel');

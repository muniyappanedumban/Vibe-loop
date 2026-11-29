// Hush broadcast channels (vlq #75): one-to-many updates. Owner posts; subscribers read, react and can mute.
// API: /channels (discover/create), /channels/mine, /channels/{id}(/subscribe|/mute|/posts|/posts/{pid}/react). Switch: features.broadcastChannels.
import { newestOnly } from '../../lib/newestOnly';
import React, { useCallback, useEffect, useState } from 'react';
import { HushSponsoredRow } from '../../components/Sponsored';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { CC } from '../theme';
import { ChatIcon } from '../ChatIcon';
import { CScreen, CTop, CHeader, CIconBtn, CCard, CBtn, CChip, CInput, CToggle, useCToast, ct, when } from '../ui';
import { call } from '../../lib/api';
import { useFeature } from '../../lib/config';

type Channel = { id: string; name: string; about: string; public: boolean; subscribers: number; posts: number; lastPostAt: number | null;
  owner: { id: string; handle: string; name: string } | null; mine: boolean; subscribed: boolean; muted: boolean; suspended: boolean };
type CPost = { id: string; text: string; mediaUrl: string | null; reactions: Record<string, number>; myReaction: string | null; at: number };
const EMOJI: [string, string][] = [['heart', '❤️'], ['fire', '🔥'], ['laugh', '😂'], ['wow', '😮'], ['sad', '😢'], ['clap', '👏']];

function Off() { return <CScreen><CTop title="Channels" /><Text style={ct.small}>Channels are switched off right now.</Text></CScreen>; }

function Row({ c, onPress, right }: { c: Channel; onPress: () => void; right?: React.ReactNode }) {
  return (
    <CCard onPress={onPress} style={{ marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ width: 44, height: 44, borderRadius: 14, backgroundColor: CC.teal, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="speaker" color="#fff" /></View>
      <View style={{ flex: 1 }}>
        <Text style={ct.h3} numberOfLines={1}>{c.name}{c.public ? '' : ' 🔒'}</Text>
        <Text style={ct.small} numberOfLines={1}>{c.owner?.handle} · {c.subscribers} subscriber{c.subscribers === 1 ? '' : 's'}{c.lastPostAt ? ` · ${when(c.lastPostAt)}` : ''}{c.muted ? ' · muted' : ''}</Text>
      </View>
      {right}
    </CCard>
  );
}

export function Channels({ navigation }: any) {
  const on = useFeature('broadcastChannels');
  const [mine, setMine] = useState<{ owned: Channel[]; subscribed: Channel[] } | null>(null);
  const [found, setFound] = useState<Channel[]>([]); const [q, setQ] = useState(''); const [err, setErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false); const [name, setName] = useState(''); const [about, setAbout] = useState(''); const [pub, setPub] = useState(true);
  const { toast, show } = useCToast();
  const turn = useState(newestOnly)[0];   // a slower answer to an earlier search never replaces a later one
  const load = useCallback(async () => {
    const my = turn.take(); try { const [m, d] = await Promise.all([call<any>('GET', '/channels/mine'), call<any>('GET', `/channels${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`)]); if (!turn.latest(my)) return; setMine(m); setFound(d.items); setErr(null); }
    catch (e: any) { if (turn.latest(my)) setErr(e?.message ?? 'Could not load channels'); }
  }, [q]);
  useEffect(() => { if (on) { const t = setTimeout(load, 300); return () => clearTimeout(t); } }, [load, on]);
  useEffect(() => navigation.addListener?.('focus', () => on && load()), [navigation, load, on]);
  if (!on) return <Off />;
  const create = async () => {
    try { const c = await call<Channel>('POST', '/channels', { name: name.trim(), about: about.trim(), public: pub }); setCreating(false); setName(''); setAbout(''); show(`Created ${c.name}`); navigation.navigate('Channel', { id: c.id }); }
    catch (e: any) { show(e?.message ?? 'Could not create', true); }
  };
  const pull = async () => { const my = turn.take(); const [m, d] = await Promise.all([call<any>('GET', '/channels/mine'), call<any>('GET', `/channels${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`)]); if (!turn.latest(my)) return; setMine(m); setFound(d.items); setErr(null); };
  return (
    <View style={{ flex: 1 }}><CScreen onRefresh={pull}>
      <CTop title="Channels" right={<CIconBtn name="plus" label="Start a channel" onPress={() => setCreating(!creating)} />} />
      <Text style={[ct.small, { marginBottom: 10 }]}>One-to-many updates. Only the owner posts; subscribers read and react. Channel posts never carry ads.</Text>
      {creating ? (
        <CCard style={{ marginBottom: 12 }}>
          <CInput label="Channel name" placeholder="e.g. Chai comedy updates" value={name} onChangeText={setName} maxLength={60} />
          <CInput label="About (optional)" placeholder="What subscribers get" value={about} onChangeText={setAbout} maxLength={300} />
          <CToggle value={pub} onChange={setPub} label="Public — anyone can find it" />
          <CBtn title="Create channel" disabled={name.trim().length < 3} onPress={create} style={{ marginTop: 8 }} />
        </CCard>
      ) : null}
      {err ? <Text style={{ color: '#C2334A', marginBottom: 8 }}>{err}</Text> : null}
      {!mine && !err ? <ActivityIndicator color={CC.teal} /> : null}
      {mine?.owned.length ? <><Text style={[ct.tiny, { marginBottom: 8 }]}>YOUR CHANNELS</Text>{mine.owned.map(c => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })} />)}</> : null}
      {mine?.subscribed.length ? <><Text style={[ct.tiny, { marginVertical: 8 }]}>SUBSCRIBED</Text>{mine.subscribed.map(c => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })} />)}</> : null}
      <Text style={[ct.tiny, { marginVertical: 8 }]}>DISCOVER</Text>
      <CInput placeholder="Search channels" value={q} onChangeText={setQ} />
      <HushSponsoredRow place="hush_channels" />
      {found.filter(c => !c.subscribed).map(c => <Row key={c.id} c={c} onPress={() => navigation.navigate('Channel', { id: c.id })}
        right={<CBtn small title="Subscribe" onPress={async () => { try { await call('POST', `/channels/${c.id}/subscribe`); show(`Subscribed to ${c.name}`); load(); } catch (e: any) { show(e?.message ?? 'Failed', true); } }} />} />)}
      {mine && !found.filter(c => !c.subscribed).length ? <Text style={ct.small}>{q.trim() ? 'No channels match.' : 'Nothing new to discover yet.'}</Text> : null}
    </CScreen>{toast}</View>
  );
}

export function Channel({ navigation, route }: any) {
  const id: string = route?.params?.id; const on = useFeature('broadcastChannels');
  const [c, setC] = useState<Channel | null>(null); const [posts, setPosts] = useState<CPost[]>([]); const [next, setNext] = useState<number | null>(null);
  const [err, setErr] = useState<string | null>(null); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  const { toast, show } = useCToast();
  const load = useCallback(async () => {
    try {
      const ch = await call<Channel>('GET', `/channels/${id}`); setC(ch);
      if (ch.public || ch.subscribed || ch.mine) { const r = await call<any>('GET', `/channels/${id}/posts`); setPosts(r.items); setNext(r.next); } else setPosts([]);
      setErr(null);
    } catch (e: any) { setErr(e?.message ?? 'Could not open the channel'); }
  }, [id]);
  useEffect(() => { if (on && id) load(); }, [load, on, id]);
  if (!on) return <Off />;
  const act = async (fn: () => Promise<any>, ok?: string) => { try { await fn(); if (ok) show(ok); await load(); } catch (e: any) { show(e?.message ?? 'Failed', true); } };
  const react = async (p: CPost, emoji: string) => {
    try { const r = await call<CPost>('POST', `/channels/${id}/posts/${p.id}/react`, { emoji: p.myReaction === emoji ? null : emoji }); setPosts(xs => xs.map(x => x.id === p.id ? r : x)); }
    catch (e: any) { show(e?.message ?? 'Failed', true); }
  };
  const post = async () => {
    setBusy(true);
    try { const p = await call<CPost>('POST', `/channels/${id}/posts`, { text: text.trim() }); setPosts(xs => [p, ...xs]); setText(''); show('Posted to subscribers'); }
    catch (e: any) { show(e?.message ?? 'Could not post', true); } finally { setBusy(false); }
  };
  const pull = async () => { const ch = await call<Channel>('GET', `/channels/${id}`); if (ch.public || ch.subscribed || ch.mine) { const r = await call<any>('GET', `/channels/${id}/posts`); setPosts(r.items); setNext(r.next); } else setPosts([]); setC(ch); setErr(null); };
  return (
    <View style={{ flex: 1 }}><CScreen onRefresh={pull}>
      <CHeader title={c?.name ?? 'Channel'} sub={c ? `${c.owner?.handle ?? ''} · ${c.subscribers} subscriber${c.subscribers === 1 ? '' : 's'}${c.public ? '' : ' · private'}` : undefined} />
      {err ? <Text style={{ color: '#C2334A' }}>{err}</Text> : null}
      {!c && !err ? <ActivityIndicator color={CC.teal} /> : null}
      {c ? <>
        {c.about ? <Text style={[ct.small, { marginBottom: 10 }]}>{c.about}</Text> : null}
        {c.suspended ? <Text style={{ color: '#C2334A', marginBottom: 10 }}>This channel is suspended by the VibeLoop team.</Text> : null}
        <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: 12 }}>
          {!c.mine ? (c.subscribed
            ? <><CBtn small kind="ghost" title={c.muted ? 'Unmute' : 'Mute'} onPress={() => act(() => call('POST', `/channels/${id}/mute`, { muted: !c.muted }), c.muted ? 'Notifications on' : 'Muted')} />
                <CBtn small kind="ghost" title="Unsubscribe" onPress={() => act(() => call('DELETE', `/channels/${id}/subscribe`), 'Unsubscribed')} /></>
            : <CBtn small title="Subscribe" onPress={() => act(() => call('POST', `/channels/${id}/subscribe`), 'Subscribed')} />) : null}
        </View>
        {c.mine && !c.suspended ? (
          <CCard style={{ marginBottom: 12 }}>
            <CInput placeholder="Post an update to your subscribers" value={text} onChangeText={setText} multiline maxLength={2000} />
            <CBtn small title={busy ? 'Posting…' : 'Post update'} disabled={busy || !text.trim()} onPress={post} />
          </CCard>
        ) : null}
        {!c.public && !c.subscribed && !c.mine ? <Text style={ct.small}>Subscribe to read this private channel.</Text> : null}
        {posts.map(p => (
          <CCard key={p.id} style={{ marginBottom: 8 }}>
            <Text style={{ color: CC.ink, fontSize: 15, lineHeight: 21 }}>{p.text}</Text>
            <Text style={[ct.tiny, { marginTop: 6 }]}>{when(p.at)}</Text>
            <View style={{ flexDirection: 'row', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
              {EMOJI.map(([k, e]) => <CChip key={k} label={`${e} ${p.reactions[k] ?? ''}`.trim()} active={p.myReaction === k} onPress={() => react(p, k)} />)}
              {c.mine ? <Pressable onPress={() => act(() => call('DELETE', `/channels/${id}/posts/${p.id}`), 'Deleted')} accessibilityRole="button" accessibilityLabel="Delete update" style={{ padding: 6 }}><ChatIcon name="close" size={16} color={CC.inkSoft} /></Pressable> : null}
            </View>
          </CCard>
        ))}
        {c && !posts.length && (c.public || c.subscribed || c.mine) ? <Text style={ct.small}>No updates yet.</Text> : null}
        {next ? <CBtn small kind="ghost" title="Older updates" onPress={async () => { const r = await call<any>('GET', `/channels/${id}/posts?before=${next}`); setPosts(xs => [...xs, ...r.items]); setNext(r.next); }} /> : null}
      </> : null}
    </CScreen>{toast}</View>
  );
}

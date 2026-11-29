// Stream preferences: one place for what shapes your Stream (owner feed/search/interests spec, app side).
// Interests (GET/PUT /me/interests), Stream dial (GET/PUT /me/feed-dial), hidden posts / people / topics with undo
// (GET /me/not-interested, DELETE /me/not-interested/{reason}/{target}) and search history (GET/DELETE /me/search-history).
import { saver } from '../lib/saver';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Row, Section, Toggle, Field, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';

type Pref = { id: number; kind: 'interested' | 'ni' | 'hide' | 'mute'; targetType: string; target: string; scope?: string; reason?: string; until?: number | null; user?: { name: string; handle: string } };
type Prefs = { items: Pref[]; blocked: { user: { name: string } }[]; restricted: { user: { name: string } }[]; durations: string[] };
type Dial = { friends: number; hype: number; boosts: boolean };
const LEVELS = [{ v: 0.2, l: 'Less' }, { v: 0.5, l: 'Balanced' }, { v: 0.85, l: 'More' }];
const KIND = { interested: 'More of', ni: 'Not interested', hide: 'Hidden', mute: 'Muted' } as const;
const what = (p: Pref) => p.user ? `${p.user.name} (@${p.user.handle.replace(/^@/, '')})` : p.targetType === 'keyword' ? `“${p.target}”` : p.targetType === 'hashtag' ? `#${p.target}` : p.targetType === 'post' ? 'a post' : p.targetType === 'story' ? 'a Blink' : p.target;

export function FeedPrefs({ navigation }: any) {
  const { toast, show } = useToast(); const [err, setErr] = useState<string | null>(null);
  const [dial, setDial] = useState<Dial | null>(null); const [mine, setMine] = useState<string[]>([]); const [catalog, setCatalog] = useState<string[]>([]);
  const [prefs, setPrefs] = useState<Prefs | null>(null); const [mod, setMod] = useState<'glow' | 'hush'>('glow'); const [kw, setKw] = useState(''); const [dur, setDur] = useState('30d'); const [pz, setPz] = useState<{ activity: boolean; crossModule: boolean } | null>(null); const [hist, setHist] = useState<any[]>([]);
  const load = () => {
    if (!online()) { setErr('Sign in to change your Stream preferences.'); return; }
    setErr(null);
    Promise.all([call<Dial>('GET', '/me/feed-dial'), call<any>('GET', '/me/interests'), call<Prefs>('GET', `/me/content-prefs?module=${mod}`), call<any[]>('GET', `/me/search-history?module=${mod}`).catch(() => [])])
      .then(([d, i, h, s]) => { setDial(d); setMine(i.interests ?? i ?? []); setCatalog(i.catalog ?? i.available ?? []); setPrefs(h); call<any>('GET', '/me/personalization').then(setPz).catch(() => {}); setHist(s); })
      .catch(e => setErr(e.message));
  };
  useEffect(load, [mod]);
  const no = (e: any) => show(e.message, 'err');
  const keepDial = useRef(saver<Dial>({ set: setDial, load: () => call('GET', '/me/feed-dial'), fail: no })).current; const keepMine = useRef(saver<string[]>({ set: setMine, load: () => call<any>('GET', '/me/interests').then(i => i.interests ?? i ?? []), fail: no })).current;
  const keepPz = useRef(saver<{ activity: boolean; crossModule: boolean }>({ set: setPz, load: () => call('GET', '/me/personalization'), fail: no })).current;
  const saveDial = (n: Dial) => keepDial(() => call<Dial>('PUT', '/me/feed-dial', n));
  const toggleInterest = (x: string) => {
    const n = mine.includes(x) ? mine.filter(y => y !== x) : mine.length >= 10 ? mine : [...mine, x];
    keepMine(() => call<any>('PUT', '/me/interests', { interests: n }).then(r => r.interests));
  };
  const undo = (p: Pref) => call('DELETE', `/me/content-prefs/${p.id}`).then(() => { setPrefs(x => x && { ...x, items: x.items.filter(y => y.id !== p.id) }); show('Undone'); }).catch(e => show(e.message, 'err'));
  const reset = (kind: Pref['kind']) => call('DELETE', `/me/content-prefs?module=${mod}&kind=${kind}`).then(() => { setPrefs(x => x && { ...x, items: x.items.filter(y => y.kind !== kind) }); show('Reset'); }).catch(e => show(e.message, 'err'));
  const muteWord = () => { const t = kw.trim(); if (!t) return; call<Pref>('POST', '/me/content-prefs', { module: mod, kind: 'mute', targetType: 'keyword', target: t, duration: dur }).then(r => { setKw(''); setPrefs(x => x && { ...x, items: [r, ...x.items] }); show('Muted'); }).catch(e => show(e.message, 'err')); };
  const savePz = (n: { activity: boolean; crossModule: boolean }) => keepPz(() => call('PUT', '/me/personalization', n));
  const clearHist = () => call('DELETE', `/me/search-history?module=${mod}`).then(() => { setHist([]); show('Search history cleared'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Stream preferences" sub="What you see in Glow, and why" />
      {err ? <LoadError msg={err} onRetry={load} /> : !dial || !prefs ? <SkeletonCard media={false} /> : (<>
        <Section title="Stream dial"><Card>
          {([['friends', 'People you follow'], ['hype', 'Trending and new creators']] as const).map(([k, label]) => (
            <View key={k} style={{ marginBottom: 10 }}>
              <Text style={[T.body, { marginBottom: 6 }]}>{label}</Text>
              <View style={{ flexDirection: 'row', gap: 8 }}>{LEVELS.map(l => <Chip key={l.l} label={l.l} active={Math.abs(dial[k] - l.v) < 0.17} onPress={() => saveDial({ ...dial, [k]: l.v })} />)}</View>
            </View>))}
          <Toggle label="Show boosted posts" value={dial.boosts} onChange={v => saveDial({ ...dial, boosts: v })} />
        </Card></Section>
        <Section title={`Your interests (${mine.length}/10)`}><Card>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(catalog.length ? catalog : mine).map(x => <Chip key={x} label={x} active={mine.includes(x)} onPress={() => toggleInterest(x)} />)}</View>
        </Card></Section>
        <View style={{ flexDirection: 'row', gap: 8, marginBottom: 8 }}>{(['glow', 'hush'] as const).map(m => <Chip key={m} label={m === 'glow' ? 'Glow' : 'Hush'} active={mod === m} onPress={() => setMod(m)} />)}</View>
        {(['ni', 'hide', 'mute', 'interested'] as const).map(k => { const xs = prefs.items.filter(p => p.kind === k); return (
          <Section key={k} title={`${KIND[k]} (${xs.length})`} action={xs.length ? 'Reset' : undefined} onAction={() => reset(k)}><Card>
            {!xs.length ? <Text style={T.small}>{k === 'ni' ? 'Use “Not interested” on any post to see less like it.' : k === 'mute' ? 'Nothing muted.' : k === 'hide' ? 'Nothing hidden.' : 'Nothing marked.'}</Text> :
              xs.map(p => <Row key={p.id} icon="eye" title={what(p)} sub={[p.scope && p.scope !== 'all' ? p.scope : '', p.reason?.replace(/_/g, ' ') ?? '', p.until ? `until ${new Date(p.until).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}` : ''].filter(Boolean).join(' · ')} right={<Btn small kind="ghost" title="Undo" onPress={() => undo(p)} />} />)}
            {k === 'mute' ? <View style={{ marginTop: 8 }}><Field value={kw} onChangeText={setKw} placeholder="Mute a word or phrase" maxLength={60} />
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{(prefs.durations ?? ['24h', '7d', '30d', 'forever']).map(d => <Chip key={d} label={d === 'forever' ? 'Until I unmute' : d} active={dur === d} onPress={() => setDur(d)} />)}</View>
              <Btn small title="Mute" disabled={!kw.trim()} onPress={muteWord} /></View> : null}
          </Card></Section>); })}
        {prefs.blocked.length || prefs.restricted.length ? <Section title="Blocked and restricted"><Card>
          {prefs.blocked.map((b, i) => <Row key={'b' + i} icon="close" title={b.user?.name ?? ''} sub="Blocked" />)}
          {prefs.restricted.map((b, i) => <Row key={'r' + i} icon="lock" title={b.user?.name ?? ''} sub="Restricted" />)}
        </Card></Section> : null}
        {pz ? <Section title="Personalisation"><Card>
          <Toggle label="Use my activity to rank what I see" value={pz.activity} onChange={v => savePz({ ...pz, activity: v })} />
          <Toggle label="Let Hush and Glow share interests" value={pz.crossModule} onChange={v => savePz({ ...pz, crossModule: v })} />
        </Card></Section> : null}
        <Section title="Search history"><Card>
          <Text style={T.small}>{hist.length ? `${hist.length} recent searches are kept to suggest results.` : 'No search history.'}</Text>
          {hist.length ? <Btn small kind="ghost" title="Clear search history" style={{ marginTop: 8 }} onPress={clearHist} /> : null}
        </Card></Section>
        <Btn kind="ghost" title="Ad preferences" style={{ marginTop: S.md }} onPress={() => navigation.navigate('AdPreferences')} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>These settings only change your own Stream. Nobody is told what you hide.</Text>
      </>)}
    </Screen>{toast}</View>
  );
}

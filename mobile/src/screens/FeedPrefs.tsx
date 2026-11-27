// Stream preferences: one place for what shapes your Stream (owner feed/search/interests spec, app side).
// Interests (GET/PUT /me/interests), Stream dial (GET/PUT /me/feed-dial), hidden posts / people / topics with undo
// (GET /me/not-interested, DELETE /me/not-interested/{reason}/{target}) and search history (GET/DELETE /me/search-history).
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Row, Section, Toggle, LoadError, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';

type Hidden = { reason: 'post' | 'author' | 'topic'; target: string; at: number };
type Dial = { friends: number; hype: number; boosts: boolean };
const LEVELS = [{ v: 0.2, l: 'Less' }, { v: 0.5, l: 'Balanced' }, { v: 0.85, l: 'More' }];
const KIND = { post: 'Hidden post', author: 'Fewer posts from this person', topic: 'Fewer posts about' } as const;

export function FeedPrefs({ navigation }: any) {
  const { toast, show } = useToast(); const [err, setErr] = useState<string | null>(null);
  const [dial, setDial] = useState<Dial | null>(null); const [mine, setMine] = useState<string[]>([]); const [catalog, setCatalog] = useState<string[]>([]);
  const [hidden, setHidden] = useState<Hidden[] | null>(null); const [hist, setHist] = useState<any[]>([]);
  const load = () => {
    if (!online()) { setErr('Sign in to change your Stream preferences.'); return; }
    setErr(null);
    Promise.all([call<Dial>('GET', '/me/feed-dial'), call<any>('GET', '/me/interests'), call<Hidden[]>('GET', '/me/not-interested'), call<any[]>('GET', '/me/search-history').catch(() => [])])
      .then(([d, i, h, s]) => { setDial(d); setMine(i.interests ?? i ?? []); setCatalog(i.catalog ?? i.available ?? []); setHidden(h); setHist(s); })
      .catch(e => setErr(e.message));
  };
  useEffect(load, []);
  const saveDial = (n: Dial) => { setDial(n); call('PUT', '/me/feed-dial', n).catch(e => show(e.message, 'err')); };
  const toggleInterest = (x: string) => {
    const n = mine.includes(x) ? mine.filter(y => y !== x) : mine.length >= 10 ? mine : [...mine, x];
    setMine(n); call('PUT', '/me/interests', { interests: n }).catch(e => show(e.message, 'err'));
  };
  const undo = (h: Hidden) => call('DELETE', `/me/not-interested/${h.reason}/${encodeURIComponent(h.target)}`)
    .then(() => { setHidden(l => (l ?? []).filter(x => !(x.reason === h.reason && x.target === h.target))); show('Restored'); }).catch(e => show(e.message, 'err'));
  const clearHist = () => call('DELETE', '/me/search-history').then(() => { setHist([]); show('Search history cleared'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title="Stream preferences" sub="What you see in Glow, and why" />
      {err ? <LoadError msg={err} onRetry={load} /> : !dial || !hidden ? <SkeletonCard media={false} /> : (<>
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
        <Section title="Hidden from your Stream"><Card>
          {!hidden.length ? <Text style={T.small}>Nothing hidden. Use “Not interested” on any post to see less like it.</Text> :
            hidden.map(h => <Row key={h.reason + h.target} icon="eye" title={h.reason === 'topic' ? `${KIND.topic} ${h.target}` : KIND[h.reason]} sub={new Date(h.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })} right={<Btn small kind="ghost" title="Undo" onPress={() => undo(h)} />} />)}
        </Card></Section>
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

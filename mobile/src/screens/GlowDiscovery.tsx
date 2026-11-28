// V2 feature registry (vlq #349): F002 TimeBox (finite viewing list) and F015 Discovery Reset. Both OFF until an admin
// turns on features.timeBox / features.discoveryReset; the server enforces the switch and the admin limits.
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Row, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { PostCard } from './Social';
import { IN_STATES } from '../lib/india';

type Opts = { timebox: { durations: number[]; customMaxMin: number } | null; reset: string[] | null; mood?: boolean };
export const useDiscoveryFlag = (k: 'timeBox' | 'discoveryReset' | 'moodDiscovery' | 'communityQuestions' | 'creatorRequests' | 'loopPulse' | 'dailyDigest') => useConfig(s => s.cfg.features[k] === true);

export function TimeBox({ navigation }: any) {
  const [o, setO] = useState<Opts | null>(null); const [min, setMin] = useState<number | null>(null);
  const [d, setD] = useState<{ items: any[]; seconds: number; count: number } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { call<Opts>('GET', '/discovery/options').then(setO).catch(e => setErr(e.message)); }, []);
  const pick = (m: number) => { setMin(m); setBusy(true); setErr(null); call<any>('GET', `/discovery/timebox?minutes=${m}`).then(setD).catch(e => setErr(e.message)).finally(() => setBusy(false)); };
  return (
    <Screen>
      <Header title="TimeBox" sub="A set amount of watching — then you're done" />
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !o ? <Text style={T.small}>Loading…</Text> : !o.timebox ? <Card><Text style={T.body}>TimeBox isn't switched on right now.</Text></Card> : (<>
        <Text style={[T.tiny, { marginBottom: 8 }]}>HOW LONG DO YOU HAVE?</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{o.timebox.durations.map(m => <Chip key={m} label={`${m} min`} active={min === m} onPress={() => pick(m)} />)}</View>
        {busy ? <Text style={T.small}>Building your list…</Text> : d ? (d.items.length ? (<>
          <Text style={[T.small, { marginBottom: 8 }]}>{d.count} Drops · about {Math.max(1, Math.round(d.seconds / 60))} min</Text>
          {d.items.map(p => <PostCard key={p.id} p={p} navigation={navigation} />)}
          <Card style={{ alignItems: 'center', marginBottom: 40 }}><Text style={T.h3}>That's your {min} minutes ✓</Text><Text style={[T.small, { textAlign: 'center', marginTop: 4 }]}>Nothing more loads here. Pick another box if you want more.</Text>
            <Btn small kind="ghost" title="Back" style={{ marginTop: 10 }} onPress={() => navigation.goBack()} /></Card>
        </>) : <Card><Text style={T.body}>Nothing fits that time yet — try a longer box.</Text></Card>) : null}
      </>)}
    </Screen>
  );
}

const LABEL: Record<string, [string, string]> = {
  history: ['Viewing history', 'What you watched stops shaping your feed'],
  interests: ['Interests you picked', 'Clears your chosen topics'],
  notInterested: ['Hidden posts and people', 'Brings back everything you marked Not interested'],
};
export function DiscoveryReset({ navigation }: any) {
  const [scopes, setScopes] = useState<string[] | null>(null); const [sure, setSure] = useState<string | null>(null); const { toast, show } = useToast();
  useEffect(() => { call<Opts>('GET', '/discovery/options').then(o => setScopes(o.reset ?? [])).catch(() => setScopes([])); }, []);
  const run = (scope: string) => { if (sure !== scope) return setSure(scope); call<any>('POST', '/me/discovery/reset', { scope }).then(r => { setSure(null); show(`Reset: ${r.reset.join(', ')}`); }).catch(e => show(e.message, 'err')); };
  return (
    <Screen>
      <Header title="Reset discovery" sub="Start your recommendations fresh" />
      <ScrollView>
        {scopes === null ? <Text style={T.small}>Loading…</Text> : !scopes.length ? <Card><Text style={T.body}>This shortcut is switched off. You can still reset your recommendation history in Settings → Privacy.</Text></Card> : (<Card>
          {scopes.map(s => <Row key={s} icon="undo" title={sure === s ? `Tap again to reset ${LABEL[s]?.[0].toLowerCase()}` : LABEL[s]?.[0] ?? s} sub={LABEL[s]?.[1]} onPress={() => run(s)} />)}
          {scopes.length > 1 ? <Row icon="trash" tint={C.danger} title={sure === 'all' ? 'Tap again to reset everything above' : 'Reset all of these'} onPress={() => run('all')} /> : null}
        </Card>)}
      </ScrollView>
      {toast}
    </Screen>
  );
}

/** F001 Mood Discovery: pick a mood → a finite list of public Drops tagged with it → open one → back keeps the list. */
export function MoodDiscovery({ navigation, route }: any) {
  const [moods, setMoods] = useState<{ key: string; label: string; emoji: string }[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [key, setKey] = useState<string | null>(route?.params?.key ?? null); const [d, setD] = useState<{ items: any[]; count: number } | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { call<any[]>('GET', '/discovery/moods').then(setMoods).catch(e => setErr(e.message)); }, []);
  useEffect(() => { if (!key) return; setBusy(true); call<any>('GET', `/discovery/mood?key=${encodeURIComponent(key)}`).then(setD).catch(e => setErr(e.message)).finally(() => setBusy(false)); }, [key]);
  return (
    <Screen>
      <Header title="Mood" sub="Pick how you feel — see Drops that match" />
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !moods ? <Text style={T.small}>Loading…</Text> : (<>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{moods.map(m => <Chip key={m.key} label={`${m.emoji} ${m.label}`.trim()} active={key === m.key} onPress={() => setKey(m.key)} />)}</View>
        {busy ? <Text style={T.small}>Finding Drops…</Text> : d ? (d.items.length ? (<>
          {d.items.map(p => <PostCard key={p.id} p={p} navigation={navigation} />)}
          <Card style={{ alignItems: 'center', marginBottom: 40 }}><Text style={T.h3}>That's all for this mood</Text><Text style={[T.small, { textAlign: 'center', marginTop: 4 }]}>Pick another mood, or go back to Drift.</Text></Card>
        </>) : <Card><Text style={T.body}>No Drops with this mood yet.</Text></Card>) : <Text style={T.small}>Choose a mood above.</Text>}
      </>)}
    </Screen>
  );
}

/** F006 LoopPulse: regional discussions ranked by how many different real people are talking (never padded). */
export function LoopPulse({ navigation }: any) {
  const [st, setSt] = useState<string | null>(null); const [d, setD] = useState<{ state: string; windowHours: number; items: any[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { setErr(null); call<any>('GET', `/discovery/pulse${st ? `?state=${st}` : ''}`).then(r => { setD(r); if (!st) setSt(r.state); }).catch(e => setErr(e.message)); }, [st]);
  return (
    <Screen>
      <Header title="Pulse" sub={d ? `What ${IN_STATES.find(x => x.code === d.state)?.name ?? d.state} is talking about · last ${d.windowHours} h` : 'Regional discussions'} />
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }} style={{ marginBottom: S.md, flexGrow: 0 }}>{IN_STATES.map(x => <Chip key={x.code} label={x.name} active={st === x.code} onPress={() => setSt(x.code)} />)}</ScrollView>
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !d ? <Text style={T.small}>Loading…</Text> : !d.items.length ? <Card><Text style={T.body}>No busy discussions here right now.</Text></Card>
        : d.items.map(p => <View key={p.id}><Text style={[T.tiny, { marginBottom: 4 }]}>{p.pulse?.commenters} PEOPLE TALKING</Text><PostCard p={p} navigation={navigation} /></View>)}
    </Screen>
  );
}

/** F010 Daily Digest: opt in, pick an India-time hour and categories; after that hour, one short list a day. */
export function DailyDigest({ navigation }: any) {
  const [p, setP] = useState<{ on: boolean; hour: number; categories: string[]; hours: number[]; allCategories: string[] } | null>(null);
  const [today, setToday] = useState<{ ready: boolean; items: any[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { call<any>('GET', '/me/digest').then(setP).catch(e => setErr(e.message)); call<any>('GET', '/me/digest/today').then(setToday).catch(() => {}); }, []);
  const save = (x: any) => call<any>('PUT', '/me/digest', { on: p!.on, hour: p!.hour, categories: p!.categories, ...x }).then(r => { setP(r); call<any>('GET', '/me/digest/today').then(setToday).catch(() => {}); }).catch(e => setErr(e.message));
  return (
    <Screen>
      <Header title="Daily Digest" sub="One short list a day — then you're done" />
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !p ? <Text style={T.small}>Loading…</Text> : (<>
        <Card>
          <Row icon="bell" title={p.on ? 'Digest is on' : 'Digest is off'} sub="You can turn it off any time" onPress={() => save({ on: !p.on })} />
          <Text style={[T.tiny, { marginTop: 8 }]}>WHEN (INDIA TIME)</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{p.hours.map(h => <Chip key={h} label={`${h % 12 || 12} ${h < 12 ? 'am' : 'pm'}`} active={p.hour === h} onPress={() => save({ hour: h })} />)}</View>
          <Text style={[T.tiny, { marginTop: 10 }]}>TOPICS (NONE = ALL)</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{p.allCategories.map(c => <Chip key={c} label={c} active={p.categories.includes(c)} onPress={() => save({ categories: p.categories.includes(c) ? p.categories.filter(x => x !== c) : [...p.categories, c] })} />)}</View>
        </Card>
        {today?.ready ? (<>{today.items.map(x => <PostCard key={x.id} p={x} navigation={navigation} />)}
          <Card style={{ alignItems: 'center', marginBottom: 40 }}><Text style={T.h3}>That's today's digest ✓</Text></Card></>)
          : <Card style={{ marginTop: 10 }}><Text style={T.small}>{p.on ? `Your digest will be ready after ${p.hour % 12 || 12} ${p.hour < 12 ? 'am' : 'pm'}.` : 'Turn it on to get one short list a day.'}</Text></Card>}
      </>)}
    </Screen>
  );
}

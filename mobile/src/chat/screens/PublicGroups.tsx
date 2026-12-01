// R44 #2: find and join public group chats (GET /groups/discover, POST /groups/{id}/join). No member lists are shown.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CInput, useCToast, ct } from '../ui';
import { call } from '../../lib/api';
import { useConfig } from '../../lib/config';
import { chat } from '../useChat';
import { CATEGORIES, catLabel, publicGroupsOn, joinResult, LABEL_GROUP, LABEL_HOOD } from '../../lib/publicGroups';

type Item = { id: string; title: string; purpose?: string; category?: string; size: number; member: boolean; approval: boolean };
export function PublicGroups({ navigation }: any) {
  const on = useConfig(x => publicGroupsOn(x.cfg.features)); const { toast, show } = useCToast();
  const [q, setQ] = useState(''); const [cat, setCat] = useState<string | null>(null); const [items, setItems] = useState<Item[] | null>(null); const [next, setNext] = useState<string | null>(null); const [asked, setAsked] = useState<string[]>([]);
  const load = (before?: string | null) => call<{ items: Item[]; next: string | null }>('GET', `/groups/discover?q=${encodeURIComponent(q.trim())}${cat ? `&category=${cat}` : ''}${before ? `&before=${encodeURIComponent(before)}` : ''}&limit=20`)
    .then(r => { setItems(x => (before && x ? [...x, ...r.items] : r.items)); setNext(r.next); }).catch(e => show(e?.message ?? 'Could not load', true));
  useEffect(() => { if (on) { const t = setTimeout(() => load(), 300); return () => clearTimeout(t); } }, [on, q, cat]);
  if (!on) return <CScreen><CHeader title="Public group chats" /><Text style={ct.small}>Public group chats are turned off by VibeLoop.</Text></CScreen>;
  const join = (g: Item) => call<any>('POST', `/groups/${g.id}/join`).then(r => { const j = joinResult(r); if ('asked' in j) { setAsked(a => [...a, g.id]); show('Asked the admins to let you in'); } else { chat.loadAll?.(); navigation.navigate('ChatRoom', { id: j.open }); } }).catch(e => show(e?.message ?? 'Could not join', true));
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title="Public group chats" sub={`Group chats anyone can find. Not the same as a ${LABEL_HOOD}.`} />
    <CInput label="Search" value={q} onChangeText={setQ} placeholder="Name or what it's about" maxLength={60} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>
      <CChip label="All" active={!cat} onPress={() => setCat(null)} />{CATEGORIES.map(c => <CChip key={c} label={catLabel(c)} active={cat === c} onPress={() => setCat(c)} />)}
    </View>
    {items && !items.length ? <Text style={ct.small}>No public group chats found.</Text> : null}
    {(items ?? []).map(g => <CCard key={g.id} style={{ marginBottom: 8 }}>
      <Text style={ct.tiny}>{LABEL_GROUP.toUpperCase()} · {catLabel(g.category)} · {g.size} members{g.approval ? ' · admins approve' : ''}</Text>
      <Text style={ct.h3}>{g.title}</Text>{g.purpose ? <Text style={ct.small} numberOfLines={3}>{g.purpose}</Text> : null}
      {g.member ? <CBtn small kind="ghost" title="Open" onPress={() => navigation.navigate('ChatRoom', { id: g.id })} /> : asked.includes(g.id) ? <Text style={ct.small}>Waiting for the admins</Text>
        : <CBtn small title={g.approval ? 'Ask to join' : 'Join'} onPress={() => join(g)} />}
    </CCard>)}
    {next ? <CBtn small kind="ghost" title="More" onPress={() => load(next)} /> : null}
  </CScreen>{toast}</View>;
}

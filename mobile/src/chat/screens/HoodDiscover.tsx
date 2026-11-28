// CAT10K M083 Hood discovery (vibeloop4): search, topic-tag and language filters, saved Hoods. Rows/filters switched off in
// the feature catalogue are hidden (useCatalogOn); the server enforces the same switches.
import React, { useEffect, useState } from 'react';
import { View, Text, ScrollView } from 'react-native';
import { T } from '../../theme/tokens';
import { Screen, Header, Card, Field, Chip, Btn, LoadError, Segmented } from '../../components/UI';
import { call } from '../../lib/api';
import { useCatalogOn, itemId } from '../../lib/catalog10k';

const LANG: Record<string, string> = { en: 'English', hi: 'हिन्दी', ta: 'தமிழ்', te: 'తెలుగు', kn: 'ಕನ್ನಡ', ml: 'മലയാളം', bn: 'বাংলা', mr: 'मराठी' };

export function HoodDiscover({ navigation }: any) {
  const tagsOn = useCatalogOn(itemId(83, 2, 1), 'hush'); const langOn = useCatalogOn(itemId(83, 7, 1), 'hush'); const saveOn = useCatalogOn(itemId(83, 9, 1), 'hush');
  const [tab, setTab] = useState<'all' | 'saved'>('all'); const [q, setQ] = useState(''); const [tag, setTag] = useState<string | null>(null); const [lang, setLang] = useState<string | null>(null);
  const digestOn = useCatalogOn(itemId(83, 8, 1), 'hush'); const [act, setAct] = useState<any[]>([]);
  useEffect(() => { if (digestOn) call<any>('GET', '/me/hood-digest?days=7').then(r => setAct(r.items)).catch(() => {}); }, [digestOn]);
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const [tags, setTags] = useState<any[]>([]);
  const load = () => { setErr(null);
    if (tab === 'saved') { call<any>('GET', '/me/saved-hoods').then(r => setRows(r.items)).catch(e => setErr(e.message)); return; }
    const p = new URLSearchParams(); if (q.trim()) p.set('q', q.trim()); if (tag) p.set('tag', tag); if (lang) p.set('lang', lang);
    call<any>('GET', `/towns/discover?${p}`).then(r => setRows(r.items)).catch(e => setErr(e.message)); };
  useEffect(load, [tab, tag, lang]);
  useEffect(() => { if (tagsOn) call<any>('GET', '/towns/tags').then(r => setTags(r.items)).catch(() => {}); }, [tagsOn]);
  const toggleSave = (h: any) => call(h.saved ? 'DELETE' : 'POST', `/me/saved-hoods/${h.id}`).then(load).catch(() => {});
  return <Screen>
    <Header title="Find Hoods" sub="Communities by topic and language" />
    {saveOn ? <Segmented options={[{ key: 'all', label: 'Discover' }, { key: 'saved', label: 'Saved' }]} value={tab} onChange={setTab as any} /> : null}
    {act.length ? <Card style={{ marginVertical: 8 }}><Text style={T.h3}>This week in your Hoods</Text>
      {act.slice(0, 5).map(a => <Text key={a.id} style={T.small} onPress={() => navigation.navigate('TownRoom', { id: a.id })}>{a.name}: {a.messages} messages{a.boardPosts ? `, ${a.boardPosts} board posts` : ''}{a.newMembers ? `, ${a.newMembers} new members` : ''}</Text>)}</Card> : null}
    {tab === 'all' ? <>
      <Field placeholder="Search Hoods" value={q} onChangeText={setQ} onEndEditing={load} returnKeyType="search" />
      {tagsOn && tags.length ? <ScrollView horizontal showsHorizontalScrollIndicator={false}><View style={{ flexDirection: 'row', gap: 6, marginVertical: 6 }}>
        {tags.map(t => <Chip key={t.tag} label={`#${t.tag}`} active={tag === t.tag} onPress={() => setTag(tag === t.tag ? null : t.tag)} />)}</View></ScrollView> : null}
      {langOn ? <ScrollView horizontal showsHorizontalScrollIndicator={false}><View style={{ flexDirection: 'row', gap: 6, marginBottom: 6 }}>
        {Object.entries(LANG).map(([k, v]) => <Chip key={k} label={v} active={lang === k} onPress={() => setLang(lang === k ? null : k)} />)}</View></ScrollView> : null}
    </> : null}
    {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <Text style={T.small}>Loading…</Text> : !rows.length ? <Text style={T.small}>{tab === 'saved' ? 'No saved Hoods yet.' : 'No Hoods match.'}</Text> :
      rows.map(h => <Card key={h.id} style={{ marginBottom: 8 }} onPress={() => navigation.navigate('TownRoom', { id: h.id })}>
        <Text style={T.h3}>{h.name}</Text><Text style={T.small}>{h.members} members{h.language ? ` · ${LANG[h.language] ?? h.language}` : ''}{h.tags?.length ? ` · ${h.tags.map((x: string) => `#${x}`).join(' ')}` : ''}</Text>
        {h.about ? <Text style={[T.body, { marginTop: 4 }]} numberOfLines={2}>{h.about}</Text> : null}
        {saveOn ? <Btn small kind="ghost" title={h.saved ? 'Saved ✓' : 'Save'} onPress={() => toggleSave(h)} style={{ marginTop: 6, alignSelf: 'flex-start' }} /> : null}
      </Card>)}
  </Screen>;
}

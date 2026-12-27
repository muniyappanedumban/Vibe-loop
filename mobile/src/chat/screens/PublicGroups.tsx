// R44 #2: find and join public group chats (GET /groups/discover, POST /groups/{id}/join). No member lists are shown.
import { AlsoHere } from '../../components/AlsoHere';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CChip, CInput, useCToast, ct } from '../ui';
import { OffNote } from '../../components/OffNote';
import { call } from '../../lib/api';
import { useConfig } from '../../lib/config';
import { chat } from '../useChat';
import { LoadState } from '../../components/UI';
import { CATEGORIES, catLabel, publicGroupsOn, joinResult, LABEL_GROUP, LABEL_HOOD } from '../../lib/publicGroups';

type Item = { id: string; title: string; purpose?: string; category?: string; size: number; member: boolean; approval: boolean };
export function PublicGroups({ navigation, route }: any) {
  const on = useConfig(x => publicGroupsOn(x.cfg.features)); const { toast, show } = useCToast();
  const [q, setQ] = useState(''); const [cat, setCat] = useState<string | null>(route?.params?.category ?? null); const [items, setItems] = useState<Item[] | null>(null); const [next, setNext] = useState<string | null>(null); const [asked, setAsked] = useState<string[]>([]);
  const [no, setNo] = useState<string | null>(null); const turn = useRef(0);      // a late answer to older words never replaces a newer one
  const near = useConfig(x => (x.cfg.features as any)?.groupsNearMe === true); const [st, setSt] = useState(''); const [city, setCity] = useState('');   // groups near me (21 Dec, OFF)
  const load = (before?: string | null) => { const my = before ? turn.current : ++turn.current; setNo(null); return call<{ items: Item[]; next: string | null }>('GET', `/groups/discover?q=${encodeURIComponent(q.trim())}${cat ? `&category=${cat}` : ''}${near && st.trim().length === 2 ? `&state=${st.trim()}` : ''}${near && city.trim() ? `&city=${encodeURIComponent(city.trim())}` : ''}${before ? `&before=${encodeURIComponent(before)}` : ''}&limit=20`)
    .then(r => { if (my !== turn.current) return; setItems(x => (before && x ? [...x, ...r.items] : r.items)); setNext(r.next); })
    .catch(e => { if (my !== turn.current) return; const m = e?.message ?? $t('app.chat.screens.PublicGroups.could_not_load', 'Could not load'); if (before) show(m, true); else { setItems(null); setNext(null); setNo(m); } }); };
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) { const t = setTimeout(() => load(), 300); return () => clearTimeout(t); } }, [on, q, cat, st, city]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.PublicGroups.public_group_chats", "Public group chats")} /><OffNote text={$t("app.chat.screens.PublicGroups.public_group_chats_are_turned_off_by_vib", "Public group chats are turned off by LoopVib.")} of={['publicGroups']} /></CScreen>;
  const join = (g: Item) => call<any>('POST', `/groups/${g.id}/join`).then(r => { const j = joinResult(r); if ('asked' in j) { setAsked(a => [...a, g.id]); show($t('app.chat.screens.PublicGroups.asked_the_admins_to_let_you_in', 'Asked the admins to let you in')); } else { chat.loadAll?.(); navigation.navigate('ChatRoom', { id: j.open }); } }).catch(e => show(e?.message ?? $t('app.chat.screens.PublicGroups.could_not_join', 'Could not join'), true));
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={$t("app.chat.screens.PublicGroups.public_group_chats", "Public group chats")} sub={`Group chats anyone can find. Not the same as a ${LABEL_HOOD}.`} />
    <CInput label={$t("app.chat.screens.PublicGroups.search", "Search")} value={q} onChangeText={setQ} placeholder={$t("app.chat.screens.PublicGroups.name_or_what_it_s_about", "Name or what it's about")} maxLength={60} />
    {near ? <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 6 }}><View style={{ width: 90 }}><CInput label={$t("app.chat.screens.PublicGroups.state", "State")} value={st} onChangeText={setSt} placeholder={$t("app.chat.screens.PublicGroups.tn", "TN")} maxLength={2} /></View><View style={{ flex: 1 }}><CInput label={$t("app.chat.screens.PublicGroups.city", "City")} value={city} onChangeText={setCity} maxLength={40} /></View></View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>
      <CChip label={$t("app.chat.screens.PublicGroups.all", "All")} active={!cat} onPress={() => setCat(null)} />{CATEGORIES.map(c => <CChip key={c} label={catLabel(c)} active={cat === c} onPress={() => setCat(c)} />)}
    </View>
    {!items ? <LoadState loading={!no} err={no} onRetry={() => load()} /> : null}
    {items && !items.length ? <Text style={ct.small}>{$t("app.chat.screens.PublicGroups.no_public_group_chats_found", "No public group chats found.")}</Text> : null}
    {(items ?? []).map(g => <CCard key={g.id} style={{ marginBottom: 8, gap: 6 }}>
      <Text style={ct.tiny}>{LABEL_GROUP.toUpperCase()} · {catLabel(g.category)} · {g.size} {$t("app.chat.screens.PublicGroups.members", "members")}{g.approval ? ' · admins approve' : ''}</Text>
      <Text style={ct.h3}>{g.title}</Text>{g.purpose ? <Text style={ct.small} numberOfLines={3}>{g.purpose}</Text> : null}
      {g.member ? <CBtn small kind="ghost" title={$t("app.chat.screens.PublicGroups.open", "Open")} onPress={() => navigation.navigate('ChatRoom', { id: g.id })} /> : asked.includes(g.id) ? <Text style={ct.small}>{$t("app.chat.screens.PublicGroups.waiting_for_the_admins", "Waiting for the admins")}</Text>
        : <CBtn small title={g.approval ? 'Ask to join' : 'Join'} onPress={() => join(g)} />}
    </CCard>)}
    {next ? <CBtn small kind="ghost" title={$t("app.chat.screens.PublicGroups.more", "More")} onPress={() => load(next)} /> : null}
    <AlsoHere hush routes={['RegionalHoods']} navigation={navigation} />
  </CScreen>{toast}</View>;
}

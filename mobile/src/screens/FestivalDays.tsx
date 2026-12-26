// Festivals: the coming days of this person's state, a card and ready words to send, and what they want of it (features.festivalLooks, OFF; server backend/app/festival_looks.py).
// A state, a community, a district or a language counts only when the person picks it here; nothing is worked out about anyone.
import React, { useCallback, useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { AppIconPicker } from '../components/AppIconPicker';
import { FestArt } from '../components/FestivalDay';
import { EmptyNote, ListLoading } from '../components/ListStates';
import { Btn, Card, Chip, Choices, Header, LoadError, Row, Screen, Section, useToast } from '../components/UI';
import { call } from '../lib/api';
import { LANG_NAMES, loadConfigNow, t as $t, useConfig, useSwitch } from '../lib/config';
import { IN_STATES, stateName } from '../lib/india';
import { date } from '../lib/locale';
import { wearNow } from '../theme/festivalWear';
import type { Festival } from '../theme/festivalLook';
import { C, S, T } from '../theme/tokens';
const K = 'app.screens.FestivalDays.';
type Item = { id: string; name: string; date: string; kind: string; states: string[]; colors: string[]; pat: number[]; hidden?: boolean; greet: string; own?: string; calm?: boolean };
type Mine = { noFestivals?: boolean; mode?: string; one?: string; home?: string; hide?: string[]; communities?: string[]; district?: string; lang?: string };
type Page = { state: string; now: Festival | null; mine: Mine; communities: string[]; names: [string, string][]; items: Item[] };
type Words = { who: string; lang: string; text: string }[];
const day = (d: string) => date(new Date(d + 'T00:00:00+05:30'), { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
const MODES = () => [{ key: 'region', label: $t(K + 'region', 'My state and all India') }, { key: 'india', label: $t(K + 'india', 'All India only') }, { key: 'one', label: $t(K + 'one', 'One festival I pick') }, { key: 'still', label: $t(K + 'still', 'Colours and words, no falling shapes') }, { key: 'original', label: $t(K + 'original', 'Always the original LoopVib look') }];
const WHO: () => Record<string, string> = () => ({ person: $t(K + 'who_person', 'From you'), creator: $t(K + 'who_creator', 'For your followers'), business: $t(K + 'who_business', 'From a business'), organisation: $t(K + 'who_org', 'From an organisation') });

function Ready({ id, onUsed }: { id: string; onUsed: () => void }) {
  const [w, setW] = useState<Words | null>(null), [err, setErr] = useState<string | null>(null), who = WHO();
  const load = useCallback(() => { setErr(null); call<{ items: Words }>('GET', `/me/festivals/words?id=${encodeURIComponent(id)}`).then(r => setW(r.items)).catch(e => setErr(e?.message ?? '')); }, [id]); useEffect(load, [load]);
  if (err !== null) return <LoadError msg={err} onRetry={load} />;
  if (!w) return <ListLoading rows={2} />;
  return <View style={{ gap: S.sm }}>{w.map(x => <View key={x.who + x.lang} style={{ gap: 4 }}><Text style={T.tiny}>{who[x.who] ?? x.who} · {LANG_NAMES[x.lang] ?? x.lang}</Text><Text style={T.body} selectable>{x.text}</Text>
    <Btn small kind="ghost" icon="send" title={$t(K + 'send', 'Send these words')} onPress={() => { Share.share({ message: x.text }).then(r => { if (r.action !== Share.dismissedAction) onUsed(); }).catch(() => {}); }} style={{ alignSelf: 'flex-start' }} /></View>)}</View>;
}

export function FestivalDays({ navigation }: any) {
  const on = useSwitch('festivalLooks'), scene = useSwitch('festivalScene'), uid = useConfig(s => s.loadedAt); const { toast, show } = useToast();
  const [d, setD] = useState<Page | null>(null), [err, setErr] = useState<string | null>(null), [open, setOpen] = useState<string | null>(null), [busy, setBusy] = useState(false), [more, setMore] = useState(false), [all, setAll] = useState(12);
  const load = useCallback(() => { if (!on) return; setErr(null); call<Page>('GET', '/me/festivals').then(setD).catch(e => setErr(e?.message ?? '')); }, [on]); useEffect(load, [load, uid === 0]);
  const put = async (b: Record<string, unknown>) => { if (busy) return; setBusy(true); try { setD(await call<Page>('PUT', '/me/festivals', b)); await loadConfigNow().catch(() => {}); const c = useConfig.getState().cfg; await wearNow(c.festival ?? null); } catch (e: any) { show(e?.message ?? $t(K + 'not_saved', 'Not saved. Try again.'), 'err'); } finally { setBusy(false); } };
  const used = (id: string, what: string) => { call('POST', '/me/festivals/used', { id, what }).catch(() => {}); };
  const card = (id: string) => { used(id, 'card'); navigation.push('Engines', { kind: 'festivalScene', id }); };
  if (!on) return <Screen><Header title={$t(K + 'title', 'Festivals')} /><Text style={T.small}>{$t("app.screens.GlowLists.not_on_yet", "This isn't switched on yet.")}</Text></Screen>;
  const m = d?.mine ?? {}, hide = m.hide ?? [], mode = m.noFestivals ? 'original' : m.mode ?? 'region';
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => load()}><Header title={$t(K + 'title', 'Festivals')} sub={d?.state ? stateName(d.state) ?? undefined : $t(K + 'no_state', 'Choose your state in your profile to see its own festivals')} />
    {err !== null ? <LoadError msg={err} onRetry={load} /> : !d ? <ListLoading /> : <>
      {d.now ? <Card style={{ marginBottom: S.md, gap: S.sm, alignItems: 'center' }}><FestArt f={d.now} size={84} /><Text style={[T.h2, { textAlign: 'center' }]} accessibilityRole="header">{d.now.own ?? d.now.greet}</Text>
        {d.now.own ? <Text style={[T.small, { textAlign: 'center' }]}>{d.now.greet}</Text> : null}{d.now.also?.length ? <Text style={T.small}>{$t(K + 'also', 'Also today')}: {d.now.also.join(', ')}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, justifyContent: 'center' }}>{scene ? <Btn small icon="spark" title={$t(K + 'card', 'Make a card')} onPress={() => card(d.now!.id)} /> : null}<Btn small kind="ghost" title={$t(K + 'words', 'Ready words')} onPress={() => setOpen(o => (o === d.now!.id ? null : d.now!.id))} />
          <Btn small kind="ghost" title={$t(K + 'hide', 'Hide this one')} disabled={busy} onPress={() => void put({ hide: [...hide, d.now!.id] })} /></View>
        {open === d.now.id ? <View style={{ alignSelf: 'stretch' }}><Ready id={d.now.id} onUsed={() => used(d.now!.id, 'words')} /></View> : null}</Card> : null}
      <Section title={$t(K + 'coming', 'Coming up')}><Card>
        {d.items.filter(x => x.id !== d.now?.id).slice(0, all).map(x => <View key={x.id + x.date}><Row title={x.name} sub={`${day(x.date)} · ${x.states.length ? $t(K + 'state_day', 'State festival') : $t(K + 'india_day', 'All India')}${x.hidden ? ' · ' + $t(K + 'hidden', 'hidden') : ''}`} right={<FestArt f={x} size={32} />} onPress={() => setOpen(o => (o === x.id ? null : x.id))} />
          {open === x.id ? <View style={{ gap: S.sm, paddingBottom: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{scene && !x.calm && x.kind !== 'day' ? <Btn small icon="spark" title={$t(K + 'card', 'Make a card')} onPress={() => card(x.id)} /> : null}
            <Btn small kind="ghost" disabled={busy} title={x.hidden ? $t(K + 'show', 'Show it again') : $t(K + 'hide', 'Hide this one')} onPress={() => void put({ hide: x.hidden ? hide.filter(i => i !== x.id) : [...hide, x.id] })} /></View>{x.calm ? <Text style={T.small}>{$t(K + 'quiet', 'A quiet day. LoopVib keeps its usual look, without effects or greetings.')}</Text> : <Ready id={x.id} onUsed={() => used(x.id, 'words')} />}</View> : null}</View>)}
        {!d.items.length ? <EmptyNote text={$t(K + 'none', 'No confirmed festival day is near. Days appear here after our team has checked them.')} /> : null}
        {d.items.length > all ? <Btn small kind="ghost" title={$t(K + 'more_days', 'More days')} onPress={() => setAll(n => n + 20)} /> : null}</Card></Section>
      <Section title={$t(K + 'choice', 'What you want to see')}><Card style={{ gap: S.sm }}>
        <Choices options={MODES()} value={mode} onChange={(v: string) => { if (v === 'one' && !m.one) { setMore(true); } void put({ mode: v === 'region' ? null : v, noFestivals: null }); }} />
        <Text style={T.small}>{$t(K + 'first', 'Your own colours, strong contrast and less motion always go first.')}</Text>
        {mode === 'one' ? <><Text style={T.small}>{$t(K + 'which', 'Which festival')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{d.names.filter(([i]) => i === m.one || more).map(([i, n]) => <Chip key={i} label={n} active={i === m.one} onPress={() => { setMore(false); void put({ one: i }); }} />)}{more ? null : <Chip label={$t(K + 'change', 'Change')} onPress={() => setMore(true)} />}</View></> : null}
        <Pick title={$t(K + 'home', 'Festivals of another state too')} note={$t(K + 'home_note', 'For example the state your family comes from')} value={m.home ? stateName(m.home) ?? m.home : null} options={IN_STATES.map(s => [s.code, s.name])} on={v => void put({ home: v })} />
        <Pick title={$t(K + 'lang', 'Language of the greeting')} value={m.lang ? LANG_NAMES[m.lang] ?? m.lang : null} options={Object.entries(LANG_NAMES)} on={v => void put({ lang: v })} />
        {d.communities.length ? <Pick title={$t(K + 'community', 'Only these community days')} note={$t(K + 'community_note', 'You choose; we never guess it.')} value={m.communities?.length ? m.communities.join(', ') : null} options={d.communities.map(c => [c, c])} many={m.communities ?? []} on={v => void put({ communities: v ? ((m.communities ?? []).includes(v) ? (m.communities ?? []).filter(c => c !== v) : [...(m.communities ?? []), v]) : [] })} /> : null}
      </Card></Section>
      <AppIconPicker /></>}
  </Screen>{toast}</View>;
}
/** A closed line with the choice; opened, the list. The first chip takes it away again. */
function Pick({ title, note, value, options, on, many }: { title: string; note?: string; value: string | null; options: (readonly [string, string])[]; on: (v: string | null) => void; many?: string[] }) {
  const [open, setOpen] = useState(false);
  return <View style={{ gap: 6 }}><Row title={title} sub={value ?? note ?? $t(K + 'not_set', 'Not chosen')} onPress={() => setOpen(o => !o)} />
    {open ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}><Chip label={$t(K + 'nothing', 'None')} active={!value} color={C.violet} onPress={() => { setOpen(false); on(null); }} />{options.map(([k, n]) => <Chip key={k} label={n} active={many ? many.includes(k) : value === n} onPress={() => { if (!many) setOpen(false); on(k); }} />)}</View> : null}</View>;
}

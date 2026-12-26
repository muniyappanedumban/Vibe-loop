import { t as $t, useConfig, useSwitch } from '../lib/config';
import { makers, MoodWheel } from '../engines/MoodWheel';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import type { Post } from '../store/useSocial';
import { Btn, Chip, Section } from './UI';
import { PostTiles } from './RelatedPosts';
import { useMoods } from '../lib/useMoods';
/** The main colours the server works out for photos (vibeloop2, colour_search.py). */
export const COLOURS = ['Red', 'Orange', 'Yellow', 'Green', 'Blue', 'Purple', 'Pink', 'Brown', 'Black', 'White'];
type Page = { items: Post[]; next: string | null };
/** A page can be empty while more follow (safe search took its posts out): go on, a few pages at most per tap. */
export async function nextPosts(get: (cursor: string | null) => Promise<Page>, cursor: string | null, wanted: () => boolean, most = 5): Promise<Page> {
  let r = await get(cursor);
  for (let n = 1; n < most && !r.items.length && r.next && wanted(); n++) r = await get(r.next);
  return { items: r.items, next: r.next ?? null };
}
function Finder({ title, options, path, navigation, wheel }: { /** the moods as a ring to turn (moodWheel, OFF) */ wheel?: boolean; title: string; options: { key: string; label: string }[]; path: (k: string) => string; navigation: any }) {
  const acct = useSession(s => s.activeId); const turn = useRef(0);
  const [picked, setPicked] = useState<string | null>(null); const [items, setItems] = useState<Post[]>([]); const [next, setNext] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(false);
  const clear = () => { turn.current++; setPicked(null); setItems([]); setNext(null); setBusy(false); setErr(false); };
  const load = (k: string, cursor: string | null) => {
    const mine = ++turn.current, who = scope(), wanted = () => mine === turn.current && same(who); setBusy(true); setErr(false); if (!cursor) { setItems([]); setNext(null); }
    nextPosts(c => call<Page>('GET', path(k) + (c ? `&cursor=${encodeURIComponent(c)}` : '')), cursor, wanted)
      .then(r => { if (!wanted()) return; setItems(x => [...(cursor ? x : []), ...r.items.filter(p => !cursor || !x.some(y => y.id === p.id))]); setNext(r.next); setBusy(false); })
      .catch(e => { if (!wanted()) return; setBusy(false); if (e?.status === 404) setNext(null); else setErr(true); });   // 404: staff took this mood away, or the switch went off
  };
  useEffect(() => { clear(); return () => { turn.current++; }; }, [acct]);
  const [list, setList] = useState(false); const people = useMemo(() => (wheel ? makers(items) : []), [wheel, items]);
  const pick = (k: string) => { if (k === picked) clear(); else { setPicked(k); load(k, null); } };
  return <Section title={title}>
    {wheel && !list ? <><MoodWheel moods={options} picked={picked} onPick={k => { if (k !== picked) pick(k); }} people={people} onPerson={id => navigation.navigate('CreatorProfile', { id })} /><Btn small kind="ghost" title={$t('app.components.MoodSearch.list', 'Show as a list')} onPress={() => setList(true)} /></>
    : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{options.map(o => <Chip key={o.key} label={o.label} active={o.key === picked} onPress={() => pick(o.key)} />)}</View>}
    {picked && items.length ? <PostTiles items={items} navigation={navigation} /> : null}
    {busy ? <Text style={T.small}>{$t("app.components.MoodSearch.loading", "Loading…")}</Text>
      : err && picked ? <><Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{$t("app.components.MoodSearch.failed", "Couldn't load these posts.")}</Text><Btn small kind="ghost" title={$t("app.components.MoodSearch.again", "Try again")} onPress={() => load(picked, items.length ? next : null)} /></>
      : picked && next ? <Btn small kind="ghost" title={$t("app.components.MoodSearch.more", "Show more")} onPress={() => load(picked, next)} style={{ marginTop: S.sm }} />
      : picked && !items.length ? <Text style={T.small}>{$t("app.components.MoodSearch.none", "No posts found.")}</Text> : null}
  </Section>;
}
/** G16: find posts by the mood their author gave them (features.moodSearch, strict OFF until the server has /search/mood). Not the mood feed: that one doesn't ask safe search. */
export function MoodSearch({ navigation }: { navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any).moodSearch === true);
  const moods = useMoods(), wheel = useSwitch('moodWheel');
  return on && online() && moods.length ? <Finder title={$t("app.components.MoodSearch.title", "By mood")} options={moods} path={k => `/search/mood?m=${encodeURIComponent(k.toLowerCase())}`} navigation={navigation} wheel={wheel && moods.length > 2} /> : null;
}
/** G16: find photos by their main colour (features.colourSearch, the server's switch, strict OFF). */
export function ColourSearch({ navigation }: { navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any).colourSearch === true);
  return on && online() ? <Finder title={$t("app.components.MoodSearch.colour", "By colour")} options={COLOURS.map(c => ({ key: c, label: c }))} path={k => `/search/colour?c=${k.toLowerCase()}`} navigation={navigation} /> : null;
}

import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useMemo, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { isGone } from '../lib/gone';
import { findMine, Mine, ofEvents, ofNotes, ofSaved, ofTasks } from '../lib/mineSearch';
import { useSocial } from '../store/useSocial';
import { Card, Row, Section } from './UI';
import { dateTime } from '../lib/locale';

const ICON = { note: 'text', event: 'calendar', task: 'check', saved: 'bookmark' } as const;
const SOURCES: [string, (x: any[]) => Mine[]][] = [['/me/notes', ofNotes], ['/me/planner/events', ofEvents], ['/me/planner/tasks', ofTasks]];

/** The lists are read once per visit and searched on the phone: what is typed here is sent nowhere. */
export function MineSearch({ q, navigation }: { q: string; navigation: any }) {
  const on = useConfig(c => (c.cfg.features as any).mineSearch === true); const acct = useSession(s => s.activeId); const want = on && !!q.trim();
  const [own, setOwn] = useState<Mine[]>([]); const [open, setOpen] = useState<string | null>(null); const [missed, setMissed] = useState(false);
  const posts = useSocial(s => s.posts), saved = useSocial(s => s.saved), blocked = useSocial(s => s.blocked);
  useEffect(() => {
    setOwn([]); setOpen(null); setMissed(false); if (!want || !online()) return; const who = scope(); let live = true;
    for (const [path, of] of SOURCES) call<{ items?: any[] }>('GET', path).then(r => { if (live && same(who)) setOwn(x => [...x, ...of(r?.items ?? [])]); })
      .catch(e => { if (live && same(who) && e?.status !== 403 && e?.status !== 404) setMissed(true); });   // 403: the admin has that part switched off
    return () => { live = false; };
  }, [want, acct]);
  const hits = useMemo(() => (want ? findMine([...own, ...ofSaved(posts.filter(p => saved.includes(p.id) && !isGone(blocked, p)))], q) : []), [want, own, posts, saved, blocked, q]);
  if (!want || (!hits.length && !missed)) return null;
  const name = { note: $t("app.components.MineSearch.note", "Note"), event: $t("app.components.MineSearch.event", "Plan"), task: $t("app.components.MineSearch.task", "Task"), saved: $t("app.components.MineSearch.saved", "Saved Drop") };
  return <Section title={$t("app.components.MineSearch.yours", "Yours")}>
    {hits.map(m => { const k = m.kind + m.id; const when = m.at ? dateTime(new Date(m.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '';
      return <React.Fragment key={k}>
        <Row icon={ICON[m.kind]} title={m.title} sub={[name[m.kind], when].filter(Boolean).join(' · ')} onPress={() => (m.kind === 'saved' ? navigation.navigate('PostDetail', { id: m.id }) : setOpen(o => (o === k ? null : k)))} />
        {open === k ? <Card style={{ marginBottom: 8 }}><Text selectable style={T.body}>{m.text || m.title}</Text></Card> : null}
      </React.Fragment>; })}
    {missed ? <Text style={T.small}>{$t("app.components.MineSearch.missed", "Some of your notes or plans couldn’t be read. Check your connection and search again.")}</Text> : null}
  </Section>;
}

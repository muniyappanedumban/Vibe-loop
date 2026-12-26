import { plainState } from '../lib/plainState';
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import { dateTime } from '../lib/locale';
// PRD-173/174 + Drop expiry (backend: vibeloop3 #473, backend/app/loop_release.py). Owner-only; each piece renders
// nothing if the server says no (not yours, older server).
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T, S } from '../theme/tokens';
import { Card, Chip, Section } from './UI';
import { call } from '../lib/api';
import { useStore } from '../store/useStore';
import { useLimit } from '../lib/config';

/** LoopDetail: notes written from this Loop's real reactions (counts and words, no AI). */
export function ReleaseNotes({ loopId }: { loopId: string }) {
  const [d, setD] = useState<{ notes: string[]; reactions: number; source?: string } | null>(null);
  useEffect(() => { call<any>('GET', `/loops/${loopId}/release-notes`).then(setD).catch(() => setD(null)); }, [loopId]);
  if (!d) return null;
  return <Section title={$t("app.components.LoopRelease.release_notes", "Release notes")}><Card>
    {d.notes.length ? d.notes.map((n, i) => <Text key={i} style={[T.body, { marginBottom: 6 }]}>• {n}</Text>) : <Text style={T.small}>{$t("app.components.LoopRelease.no_reactions_yet_nothing_to_summarise", "No reactions yet — nothing to summarise.")}</Text>}
    {d.source ? <Text style={T.tiny}>{sayWith($t('app.components.LoopRelease.from', "From {x}"), d.source)}.</Text> : null}
  </Card></Section>;
}

/** Your own Drop: what the private Loop it came from taught you (author only). */
export function FromYourLoop({ postId }: { postId: string }) {
  const [d, setD] = useState<any>(null); const loops = useStore(st => st.loops); const [err, setErr] = useState<string | null>(null);
  const load = () => call<any>('GET', `/posts/${postId}/learnings`).then(setD).catch(() => setD(null));
  useEffect(() => { load(); }, [postId]);
  if (!d) return null;
  if (!d.linked) return loops.length ? <Section title={$t("app.components.LoopRelease.came_from_a_loop", "Came from a Loop?")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
    {loops.slice(0, 12).map(l => <Chip key={l.id} label={l.title} onPress={() => call('PUT', `/loops/${l.id}/public-post`, { postId }).then(load).catch(e => setErr(e.message))} />)}</View>
    <Text style={[T.tiny, { marginTop: 6 }]}>{$t("app.components.LoopRelease.link_this_drop_to_the_private_loop_where", "Link this Drop to the private Loop where you tested it — only you see what it learned.")}</Text>{err ? <Text style={T.small}>{err}</Text> : null}</Section> : null;
  return <Section title={$t("app.components.LoopRelease.from_your_loop", "From your Loop")}><Card>
    <Text style={T.h3}>{d.loop.title}</Text><Text style={T.small}>{plainState(d.loop.status, $t)}{d.loop.failReason ? ` · ${d.loop.failReason}` : ''}</Text>
    {[...(d.releaseNotes ?? []), ...(d.loop.notes ?? []).map((n: string) => `Note: ${n}`)].slice(0, 8).map((n: string, i: number) => <Text key={i} style={[T.body, { marginTop: 6 }]}>• {n}</Text>)}
    <Text style={[T.tiny, { marginTop: 6 }]}>{$t("app.components.LoopRelease.only_you_can_see_this", "Only you can see this.")}</Text>
  </Card></Section>;
}

const OPTS: [string, number | null][] = [['Never', null], ['10 min', 600e3], ['1 hour', 3600e3], ['24 hours', 86400e3], ['7 days', 7 * 86400e3], ['30 days', 30 * 86400e3], ['1 year', 365 * 86400e3 - 60e3]];
/** Drop expiry: the Drop hides itself at that time (10 min – 1 year). */
export function DropExpiry({ postId, initial }: { postId: string; initial?: number | null }) {
  const [at, setAt] = useState<number | null>(initial ?? null); const [msg, setMsg] = useState<string | null>(null);
  // admin window (limits.postExpiryMinMin / limits.postExpiryMaxDays, vibeloop3) — only offer choices inside it
  const minMs = useLimit('postExpiryMinMin', 10) * 60e3; const maxMs = useLimit('postExpiryMaxDays', 365) * 86400e3;
  const pick = (ms: number | null) => { const t = ms == null ? null : Date.now() + ms;
    call<any>('PUT', `/posts/${postId}/expiry`, { at: t }).then(r => { setAt(r.expiresAt); setMsg(r.expiresAt ? `Hides on ${dateTime(r.expiresAt)}` : 'Stays up'); }).catch(e => setMsg(e.message)); };
  return <Section title={$t("app.components.LoopRelease.expires", "Expires")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
    {OPTS.filter(([, ms]) => ms == null || (ms >= minMs && ms <= maxMs)).map(([l, ms]) => <Chip key={l} label={l} active={ms == null ? at == null : false} onPress={() => pick(ms)} />)}</View>
    {msg || at ? <Text style={[T.small, { marginTop: 6 }]}>{msg ?? `Hides on ${dateTime(at!)}`}</Text> : null}</Section>;
}

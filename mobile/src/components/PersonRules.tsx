// Two settings of one's own: which single notifications come (features.notifTypes, OFF), and who may mention me or comment quickly (features.commentRules, OFF).
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { inTurn, saver } from '../lib/saver';
import { Btn, Chip, Row, Toggle } from './UI';

type Kind = { kind: string; label: string; on: boolean; locked: boolean; categoryOn: boolean };
/** Also shown to anyone who has one turned off, so it can always be turned on again. */
export function NotifTypes() {
  const on = useConfig(s => (s.cfg.features as any).notifTypes === true); const [open, setOpen] = useState(false);
  const [d, setD] = useState<{ categories: Record<string, Kind[]> } | null>(null); const [no, setNo] = useState('');
  const load = () => call<any>('GET', '/me/notification-types');
  const keep = useRef(inTurn(saver<any>({ set: r => { setD(r); setNo(''); }, load, fail: e => setNo(e.message) }))).current;
  useEffect(() => { if ((open || !on) && online()) load().then(r => { setD(r); setNo(''); }).catch(e => setNo(e.message)); }, [on, open]);
  if (!on && !open && !(d && Object.values(d.categories).flat().some(k => !k.on && !k.locked))) return null;
  return <View style={{ marginTop: 8 }}>
    <Btn small kind="ghost" title={open ? $t("app.components.PersonRules.hide", "Hide the list") : $t("app.components.PersonRules.choose", "Choose one by one")} onPress={() => setOpen(!open)} />
    {open && d ? Object.values(d.categories).flat().map(k => <Row key={k.kind} title={k.label}
      sub={k.locked ? $t("app.components.PersonRules.always", "Always comes") : k.categoryOn ? undefined : $t("app.components.PersonRules.group_off", "Its group above is off")}
      right={k.locked ? undefined : <Toggle value={k.on} label={k.label} onChange={v => { keep(() => call('PUT', '/me/notification-types', { types: { [k.kind]: v } })); }} />} />) : null}
    {open && no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}
  </View>;
}

type Who = 'everyone' | 'following' | 'nobody';
type Rules = { mentionsFrom: Who; slowSec: number; tagsFrom?: Who; on: boolean };
/** Shown while the admin offers it, and to anyone who has a rule set, so it can always be taken back. */
export function CommentRules() {
  const photoTags = useConfig(s => (s.cfg.features as any).photoTags === true);
  const [d, setD] = useState<Rules | null>(null); const [no, setNo] = useState(''); const now = useRef<Rules | null>(null); now.current = d;      // read when it is sent: two quick taps don't undo each other
  useEffect(() => { let live = true; if (online()) call<Rules>('GET', '/me/comment-rules').then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, []);
  const keep = useRef(inTurn(saver<any>({ set: r => { now.current = r; setD(r); setNo(''); }, load: () => call('GET', '/me/comment-rules'), fail: e => setNo(e.message) }))).current;
  if (!d || (!d.on && d.mentionsFrom === 'everyone' && !d.slowSec && (d.tagsFrom ?? 'everyone') === 'everyone')) return null;
  const put = (b: Partial<Rules>) => { keep(() => call('PUT', '/me/comment-rules', { mentionsFrom: now.current!.mentionsFrom, slowSec: now.current!.slowSec, tagsFrom: now.current!.tagsFrom, ...b })); };
  const who = [['everyone', $t("app.components.PersonRules.everyone", "Everyone")], ['following', $t("app.components.PersonRules.following", "People I follow")], ['nobody', $t("app.components.PersonRules.nobody", "Nobody")]] as const;
  const slow = [[0, $t("app.components.PersonRules.off", "Off")], [10, '10 s'], [30, '30 s'], [60, '1 min'], [300, '5 min'], [900, '15 min']] as const;
  const line = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 } as const;
  return <View style={{ marginTop: 10 }}>
    <Text style={T.h3}>{$t("app.components.PersonRules.mention", "Who can mention me")}</Text>
    <View style={line}>{who.map(([k, l]) => <Chip key={k} label={l} active={d.mentionsFrom === k} onPress={() => put({ mentionsFrom: k })} />)}</View>
    {d.tagsFrom && (photoTags || d.tagsFrom !== 'everyone') ? <>
      <Text style={T.h3}>{$t("app.components.PersonRules.tag", "Who can tag me in photos")}</Text>
      <Text style={T.small}>{$t("app.components.PersonRules.tag_sub", "You still approve each tag before it shows")}</Text>
      <View style={line}>{who.map(([k, l]) => <Chip key={k} label={l} active={d.tagsFrom === k} onPress={() => put({ tagsFrom: k })} />)}</View>
    </> : null}
    <Text style={T.h3}>{$t("app.components.PersonRules.slow", "Slow comments on my Drops")}</Text>
    <Text style={T.small}>{$t("app.components.PersonRules.slow_sub", "The time one person waits between two comments")}</Text>
    <View style={line}>{slow.map(([k, l]) => <Chip key={k} label={l} active={d.slowSec === k} onPress={() => put({ slowSec: k })} />)}</View>
    {no ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{no}</Text> : null}
  </View>;
}

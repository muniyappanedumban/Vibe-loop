import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { CCard, CBtn, CInput, CChip, ct, when } from './ui';
import { CC } from './theme';
import { call } from '../lib/api';
import { MoreRows } from '../components/ShowMore';
import { t as $t, useConfig } from '../lib/config';
import { S } from '../theme/tokens';
import { TownPoll, pollPct, canVote, cleanOptions, pollReady, closesAtFrom } from '../lib/townPolls';

const HOURS = [0, 24, 72, 168];

/** L1330 Tribe Polls (features.townPolls, OFF): polls inside a Hood; one vote per member, results, close time. */
export function TownPollsCard({ tid, role, show }: { tid: string; role: string | null; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).townPolls === true);
  const [data, setData] = useState<{ items: TownPoll[]; who: string; canCreate: boolean; canManage: boolean } | null>(null);
  const [making, setMaking] = useState(false); const [q, setQ] = useState(''); const [opts, setOpts] = useState(['', '']); const [hours, setHours] = useState(0);
  const load = () => call<any>('GET', `/towns/${tid}/polls`).then(setData).catch(e => show(e.message, true));
  useEffect(() => { if (on && role) load(); }, [on, tid, role]);
  if (!on || !role) return null;
  const act = (p: Promise<any>) => p.then(load).catch(e => show(e.message, true));
  const create = () => act(call('POST', `/towns/${tid}/polls`, { q: q.trim(), options: cleanOptions(opts), closesAt: closesAtFrom(hours, Date.now()) }).then(() => { setMaking(false); setQ(''); setOpts(['', '']); setHours(0); }));
  const row = (p: TownPoll) => { const can = canVote(p, Date.now()); return (
    <View key={p.id} style={{ gap: 4, paddingVertical: vsp(4) }}>
      <Text style={{ fontWeight: '700', color: CC.ink }}>{p.q}</Text>
      {p.options.map((o, i) => (
        <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={i} disabled={!can} accessibilityRole="button" accessibilityState={{ disabled: !can, selected: p.myVote === i }} onPress={() => act(call('POST', `/towns/${tid}/polls/${p.id}/vote`, { option: i }))}
          style={{ padding: vsp(8), borderRadius: 10, borderWidth: 1, borderColor: p.myVote === i ? CC.teal : CC.line }}>
          <Text style={{ color: CC.ink }}>{o.text}{can ? '' : ` · ${pollPct(o.votes, p.total)}% (${o.votes})`}</Text>
        </Pressable>))}
      <Text style={ct.small}>{p.closed ? $t('app.chat.TownPolls.closed', 'Closed') : p.closesAt ? $t('app.chat.TownPolls.closes', 'Closes {when}').replace('{when}', when(p.closesAt)) : $t('app.chat.TownPolls.open', 'Open')}{` · ${$t('app.chat.TownPolls.votes', '{n} votes').replace('{n}', String(p.total))}`}</Text>
      <View style={{ flexDirection: 'row', gap: S.md }}>
        {!p.closed && (p.mine || data?.canManage) ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => act(call('POST', `/towns/${tid}/polls/${p.id}/close`))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownPolls.close', 'Close poll')}</Text></Pressable> : null}
        {p.mine || data?.canManage || role === 'moderator' ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={() => act(call('DELETE', `/towns/${tid}/polls/${p.id}`))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownPolls.remove', 'Remove')}</Text></Pressable> : null}
      </View>
    </View>); };
        <Pressable key={i} disabled={!can} accessibilityRole="button" accessibilityState={{ disabled: !can, selected: p.myVote === i }} onPress={() => act(call('POST', `/towns/${tid}/polls/${p.id}/vote`, { option: i }))}
        {!p.closed && (p.mine || data?.canManage) ? <Pressable accessibilityRole="button" onPress={() => act(call('POST', `/towns/${tid}/polls/${p.id}/close`))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownPolls.close', 'Close poll')}</Text></Pressable> : null}
        {p.mine || data?.canManage || role === 'moderator' ? <Pressable accessibilityRole="button" onPress={() => act(call('DELETE', `/towns/${tid}/polls/${p.id}`))}><Text style={{ color: CC.inkSoft, fontWeight: '700' }}>{$t('app.chat.TownPolls.remove', 'Remove')}</Text></Pressable> : null}
  return (
    <CCard style={{ marginBottom: S.md, gap: S.sm }}>
      <Text style={ct.h3}>{$t('app.chat.TownPolls.title', 'Polls')}</Text>
      {data && !data.items.length ? <Text style={ct.small}>{$t('app.chat.TownPolls.empty', 'No polls yet.')}</Text> : null}
      {(data?.items ?? []).map(row)}
      <MoreRows path={`/towns/${tid}/polls`} first={data} row={row} button={CBtn} />
      {data?.canCreate && !making ? <CBtn small title={$t('app.chat.TownPolls.new', 'New poll')} onPress={() => setMaking(true)} /> : null}
      {making ? (
        <View style={{ gap: S.xs }}>
          <CInput placeholder={$t('app.chat.TownPolls.question', 'Question')} value={q} onChangeText={setQ} />
          {opts.map((o, i) => <CInput key={i} placeholder={$t('app.chat.TownPolls.option', 'Option {n}').replace('{n}', String(i + 1))} value={o} onChangeText={v => setOpts(xs => xs.map((x, j) => (j === i ? v : x)))} />)}
          {opts.length < 6 ? <CBtn small kind="ghost" title={$t('app.chat.TownPolls.add_option', 'Add option')} onPress={() => setOpts(xs => [...xs, ''])} /> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{HOURS.map(h => <CChip key={h} label={h ? $t('app.chat.TownPolls.hours', '{n} h').replace('{n}', String(h)) : $t('app.chat.TownPolls.no_close', 'No close time')} active={hours === h} onPress={() => setHours(h)} />)}</View>
          <View style={{ flexDirection: 'row', gap: S.sm }}><CBtn small title={$t('app.chat.TownPolls.start', 'Start poll')} onPress={() => pollReady(q, opts) ? create() : show($t('app.chat.TownPolls.need', 'A poll needs a question and 2–6 options'), true)} /><CBtn small kind="ghost" title={$t('app.chat.TownBoard.cancel', 'Cancel')} onPress={() => setMaking(false)} /></View>
        </View>) : null}
      {data?.canManage ? (
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, alignItems: 'center' }}><Text style={ct.small}>{$t('app.chat.TownPolls.who', 'Who can start polls')}</Text>
          <CChip label={$t('app.chat.TownPolls.who_members', 'All members')} active={data.who === 'members'} onPress={() => act(call('PUT', `/towns/${tid}/polls/settings`, { who: 'members' }))} />
          <CChip label={$t('app.chat.TownPolls.who_admins', 'Owner and admins')} active={data.who === 'admins'} onPress={() => act(call('PUT', `/towns/${tid}/polls/settings`, { who: 'admins' }))} /></View>) : null}
    </CCard>
  );
}

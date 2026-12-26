// Create: save this post's look under a campaign's name, and use it again with one tap (features.creatorTools, OFF).
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { Btn, Chip, Field } from './UI';
import { lockProblem, MAX_LOCKS, type Lock, type Locks } from '../lib/styleLockRule';

export function StyleLocks({ now, onUse, say }: { now: Lock; onUse: (l: Lock) => void; say: (m: string, bad?: boolean) => void }) {
  const on = useConfig(s => s.cfg.features.creatorTools === true); const me = useSession(s => s.activeId);
  const [locks, setLocks] = useState<Locks | null>(null); const [picked, setPicked] = useState<string | null>(null); const [name, setName] = useState(''); const [busy, setBusy] = useState(false); const [failed, setFailed] = useState(false); const [turn, setTurn] = useState(0);
  useEffect(() => { setLocks(null); setPicked(null); setFailed(false); if (!on || !me || !online()) return; const at = scope(); call<any>('GET', '/me/style-locks').then(r => { if (same(at)) setLocks(r.locks ?? {}); }).catch(() => { if (same(at)) setFailed(true); }); }, [on, me, turn]);
  if (!on) return null;
  if (failed) return <View style={{ marginTop: S.md }}><Text style={T.small}>{$t("app.components.StyleLocks.not_loaded", "Your campaign styles couldn’t be loaded.")}</Text>
    <Btn small kind="ghost" title={$t("app.components.StyleLocks.try_again", "Try again")} style={{ alignSelf: 'flex-start', marginTop: 6 }} onPress={() => setTurn(n => n + 1)} /></View>;
  if (!locks) return null;
  // The newest list is read first: another phone may have saved one meanwhile.
  const change = async (f: (l: Locks) => Locks | null, done: string) => {
    if (busy) return false; setBusy(true); const at = scope();
    try { const cur: Locks = (await call<any>('GET', '/me/style-locks')).locks ?? {}; if (!same(at)) return false; const next = f(cur); if (!next) return false;
      const r = await call<any>('PUT', '/me/style-locks', { locks: next }); if (!same(at)) return false; setLocks(r.locks); say(done); return true;
    } catch (e: any) { if (same(at)) say(e.message, true); return false; } finally { setBusy(false); }
  };
  const save = async () => { const n = name.trim(); const ok = await change(l => { const no = lockProblem(l, n); if (!no) return { ...l, [n]: now };
      say(no === 'name' ? $t("app.components.StyleLocks.name_rule", "Use 2 to 40 letters or numbers for the name") : sayWith($t('app.components.StyleLocks.full', "Remove one first. The most you can keep is {x}"), MAX_LOCKS), true); return null; }, $t("app.components.StyleLocks.saved", "Style saved"));
    if (ok) { setName(''); setPicked(n); } };
  const remove = async (n: string) => { if (await change(l => { const { [n]: _gone, ...rest } = l; return rest; }, $t("app.components.StyleLocks.removed", "Style removed"))) setPicked(null); };
  return (
    <View style={{ marginTop: S.md }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.StyleLocks.campaign_styles", "CAMPAIGN STYLES")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{Object.keys(locks).map(n => <Chip key={n} label={n} active={picked === n} onPress={() => { setPicked(n); onUse(locks[n]); }} />)}</View>
      {picked && locks[picked] ? <Btn small kind="ghost" icon="trash" title={$t("app.components.StyleLocks.remove", "Remove this style")} disabled={busy} style={{ marginBottom: 8, alignSelf: 'flex-start' }} onPress={() => remove(picked)} /> : null}
      <Field label={$t("app.components.StyleLocks.save_as", "Save this look for a campaign")} value={name} onChangeText={setName} maxLength={40} placeholder={$t("app.components.StyleLocks.example", "For example: Diwali")} />
      <Btn small kind="ghost" title={$t("app.components.StyleLocks.save", "Save style")} disabled={busy || name.trim().length < 2} style={{ alignSelf: 'flex-start' }} onPress={save} />
    </View>);
}

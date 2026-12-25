// R136 §9: ask for a feature, see the answer, take a waiting request back (shapes vibeloop8). Strict OFF: features.access_v2 and features.accessRequests.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Row } from './UI';
import { call, online, useSession } from '../lib/api';
import { useConfig } from '../lib/config';
import { askLine, canAsk, labelOf, notReady, type AccessAsk, type AccessItem } from '../lib/myAccess';
export function useAsks(page: boolean, show: (m: string, k?: any) => void) {
  const on = useConfig(x => (x.cfg.features as any).access_v2 === true && (x.cfg.features as any).accessRequests === true) && page; const account = useSession(s => s.activeId); const [list, setList] = useState<AccessAsk[] | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { if (on && online()) { const who = account; call<AccessAsk[]>('GET', '/me/access/requests').then(l => { if (useSession.getState().activeId === who) setList(Array.isArray(l) ? l : []); }).catch(() => {}); } };
  useEffect(() => { setList(null); load(); }, [on, account]);
  const run = async (f: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); try { await f(); show(ok); } catch (e: any) { show(notReady(e.body) ?? e.message, 'err'); } finally { setBusy(false); load(); } };
  return { list, busy, can: (i: AccessItem) => on && !!list && canAsk(i, list),
    ask: (feature: string) => run(() => call('POST', '/me/access/requests', { feature, mode: 'both' }), 'Sent. A person on our team decides.'),
    back: (id: string) => run(() => call('POST', `/me/access/requests/${encodeURIComponent(id)}/withdraw`), 'Withdrawn') };
}
export function AsksCard({ a }: { a: ReturnType<typeof useAsks> }) {
  return a.list?.length ? <Card style={{ marginTop: S.sm }}><Text style={T.h3}>{$t("app.components.AccessAsks.what_you_asked_for", "What you asked for")}</Text>{a.list.map(x => <Row key={x.id} icon={x.status === 'approved' ? 'check' : x.status === 'pending' ? 'clock' : 'close'}
    title={`${labelOf(x.feature)} · ${x.mode === 'both' ? 'Glow and Hush' : x.mode === 'hush' ? 'Hush' : 'Glow'}`} sub={askLine(x)}
    right={x.status === 'pending' ? <Btn small kind="ghost" title={$t("app.components.AccessAsks.withdraw", "Withdraw")} disabled={a.busy} onPress={() => a.back(x.id)} /> : undefined} />)}</Card> : null;
}

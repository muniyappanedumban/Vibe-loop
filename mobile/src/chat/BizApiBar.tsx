// Business Messaging API in a chat (bizApiPeople, OFF; server biz_api.py): the "Business" label, one tap to stop that business (or allow it again),
// and a report. Stop always works. RAJI's "Ask RAJI" for business chats sits beside this (vibeloop10). Draws nothing for a person who isn't a business.
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { CBtn, CCard, ct } from './ui';
import { call } from '../lib/api';
import { confirm, showDialog } from '../lib/dialog';
import { t as $t, useConfig } from '../lib/config';
import type { Label } from '../lib/bizApi';
import { S } from '../theme/tokens';
import { useNavigation } from '@react-navigation/native';
import { useSwitch } from '../lib/config';

// RAJI 1.0 in a business chat (board 8, vibeloop10): shown only while raji01 and rji are on; each tap opens the existing RajiAsk with the ask filled in.
export const RAJI_BIZ = [['sum', 'Sum up this chat'], ['draft', 'Draft a reply'], ['order', 'Find an order'], ['help', 'Help']] as const;

const K = 'app.bizApi.';
export function BizApiBar({ uid, show }: { uid: string; show: (m: string, err?: boolean) => void }) {
  const on = useConfig(x => (x.cfg.features as any).bizApi === true && (x.cfg.features as any).bizApiPeople === true);
  const nav = useNavigation<any>(); const r1 = useSwitch('raji01'), r2 = useSwitch('rji'); const raji = r1 && r2;
  const [b, setB] = useState<Label['business']>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; setB(null); if (on) call<Label>('GET', `/biz-api/label/${encodeURIComponent(uid)}`).then(r => { if (live) setB(r.business); }).catch(() => {}); return () => { live = false; }; }, [on, uid]);
  if (!on || !b) return null;
  const go = async (what: 'stop' | 'allow') => {
    if (busy) return;
    if (what === 'stop' && !(await confirm({ title: $t(K + 'stop_q', 'Stop messages from {n}?').replace('{n}', b.name), message: $t(K + 'stop_why', "They can't message you again until you write to them."), ok: $t(K + 'stop', 'Stop'), destructive: true }))) return;
    setBusy(true);
    call<{ state: 'yes' | 'stop' }>('POST', `/biz-api/${encodeURIComponent(b.org)}/${what}`, what === 'allow' ? { source: 'chat' } : undefined)
      .then(r => { setB(x => (x ? { ...x, state: r.state } : x)); show(r.state === 'stop' ? $t(K + 'stopped_ok', 'Stopped.') : $t(K + 'allowed_ok', 'Allowed.')); })
      .catch(e => show(e?.message ?? $t(K + 'failed', "That didn't work. Try again."), true)).finally(() => setBusy(false));
  };
  const report = async () => {
    const r = await showDialog<string | null>({ title: $t(K + 'report_q', 'What is wrong with these messages?'), cancelValue: null, buttons: [
      { text: $t(K + 'r_unasked', 'Messages I never asked for'), value: 'Messages I never asked for' }, { text: $t(K + 'r_harm', 'Rude, false or harmful'), value: 'Rude, false or harmful' },
      { text: $t(K + 'r_fake', 'Pretends to be someone else'), value: 'Pretends to be someone else' }, { text: $t(K + 'cancel', 'Cancel'), kind: 'secondary', value: null }] });
    if (!r) return;
    call('POST', `/biz-api/${encodeURIComponent(b.org)}/report`, { reason: r }).then(() => show($t(K + 'reported', 'Thanks. Our team will look.'))).catch(e => show(e?.message ?? $t(K + 'failed', "That didn't work. Try again."), true));
  };
  return <CCard>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, flexWrap: 'wrap' }}>
      <Text style={ct.h3}>{b.name}</Text>
      <Text accessibilityRole="text" style={[ct.tiny, { paddingHorizontal: vsp(6), paddingVertical: vsp(2), borderRadius: 6, overflow: 'hidden' }]}>{$t(K + 'label', 'BUSINESS')}</Text>
    </View>
    <Text style={[ct.small, { marginVertical: S.xs }]}>{b.state === 'stop' ? $t(K + 'is_stopped', "You stopped this business. It can't message you.") : $t(K + 'can', 'This business can message you because you allowed it or wrote first.')}</Text>
    <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap' }}>
      {b.state === 'stop' ? <CBtn small title={$t(K + 'allow', 'Allow again')} onPress={() => go('allow')} disabled={busy} /> : <CBtn small kind="coral" title={$t(K + 'stop', 'Stop')} onPress={() => go('stop')} disabled={busy} />}
      <CBtn small kind="ghost" title={$t(K + 'report', 'Report')} onPress={report} disabled={busy} />
    </View>
    {raji ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, flexWrap: 'wrap', marginTop: S.sm }}>
      <Text style={[ct.small, { alignSelf: 'center' }]}>{$t(K + 'raji', 'Ask RAJI, any time:')}</Text>
      {RAJI_BIZ.map(([k, d]) => <CBtn key={k} small kind="ghost" title={$t(K + 'raji_' + k, d)} onPress={() => nav.navigate('RajiAsk', { text: `${$t(K + 'raji_' + k, d)}: ${b.name}` })} />)}
    </View> : null}
  </CCard>;
}

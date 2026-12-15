// Settings: businesses that can message me (bizApiPeople, OFF; server biz_api.py). One switch for all, and one per business. Stop always works.
import React, { useCallback, useEffect, useState } from 'react';
import { Text } from 'react-native';
import { CCard, CHeader, CNotReady, CRow, CScreen, CToggleRow, useCToast, ct } from '../ui';
import { call } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { ordered, stateLine, type Mine } from '../../lib/bizApi';
import { S } from '../../theme/tokens';

const K = 'app.bizApi.';
export function BizApiPeople() {
  const on = useConfig(x => (x.cfg.features as any).bizApi === true && (x.cfg.features as any).bizApiPeople === true);
  const [m, setM] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const toast = useCToast();
  const load = useCallback(() => { setErr(null); call<Mine>('GET', '/me/biz-api').then(setM).catch(e => setErr(e?.message ?? 'error')); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const title = $t(K + 'title', 'Businesses that can message me');
  if (!on) return <CScreen><CHeader title={title} /><CNotReady what={title} why={$t(K + 'off', "This isn't available yet.")} featureKey="bizApiPeople" /></CScreen>;
  const put = (path: string, v: boolean) => { if (busy) return; setBusy(true); call('PUT', path, { on: v }).then(load).catch(e => toast.show(e?.message ?? $t(K + 'failed', "That didn't work. Try again."), true)).finally(() => setBusy(false)); };
  return <CScreen onRefresh={load}>
    <CHeader title={title} />
    {toast.toast}
    {err ? <CCard><Text style={ct.small}>{err}</Text><CRow title={$t(K + 'retry', 'Try again')} onPress={load} /></CCard> : !m ? <Text style={ct.small}>{$t(K + 'loading', 'Loading…')}</Text> : <>
      <CCard>
        <CToggleRow label={$t(K + 'all', 'Businesses can message me')} value={m.on} onChange={v => put('/me/biz-api', v)} />
        <Text style={[ct.small, { marginTop: S.xs }]}>{$t(K + 'all_why', 'Only the ones below, and only after you allowed them or wrote first. Off: none of them can.')}</Text>
      </CCard>
      {m.businesses.length ? ordered(m.businesses).map(b => <CCard key={b.org}>
        <CToggleRow label={b.name} value={b.state === 'yes'} onChange={v => put(`/me/biz-api/${encodeURIComponent(b.org)}`, v)} />
        <Text style={ct.small}>{stateLine(b, $t)}</Text>
      </CCard>) : <CCard><Text style={ct.small}>{$t(K + 'none', 'No business has asked yet.')}</Text></CCard>}
    </>}
  </CScreen>;
}

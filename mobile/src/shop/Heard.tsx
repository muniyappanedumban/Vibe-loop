// "How did you find us?" after an order (server: backend/app/lead_doors.py; switch leadDoors, OFF).
// Asked once per business and only when the server says the door is unknown. Answering is optional; "Don't ask me" is an answer too.
// The answer is one word from a short list, never a person's name: the store sees counts and the door of its own orders.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Chip } from '../components/UI';
import { bold, wrap } from '../screens/shop/bits';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, S } from '../theme/tokens';

type Ask = { ask: boolean; store?: string; options: { id: string; label: string }[] };
const K = 'app.shop.Heard.';

export function Heard({ id }: { id: string }) {
  const on = useSwitch('leadDoors'); const [a, setA] = useState<Ask | null>(null); const [done, setDone] = useState(false); const [busy, setBusy] = useState(false);
  useEffect(() => { if (!on || !id) return; let live = true; call<Ask>('GET', `/shop/orders/${encodeURIComponent(id)}/heard`).then(r => { if (live) setA(r); }).catch(() => {}); return () => { live = false; }; }, [on, id]);
  if (!on || !a?.ask) return null;
  const say = (door: string | null) => { if (busy) return; setBusy(true); call('POST', `/shop/orders/${encodeURIComponent(id)}/heard`, { door }).then(() => setDone(true)).catch(() => setDone(true)).finally(() => setBusy(false)); };
  if (done) return <Card style={{ marginTop: S.md }}><Text style={bold()}>{$t(K + 'thanks', 'Thank you! That helps the store.')}</Text></Card>;
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    <Text style={bold()}>{(a.store ? $t(K + 'q_store', 'How did you find {s}?').replace('{s}', a.store) : $t(K + 'q', 'How did you find this store?'))}</Text>
    <Text style={{ color: C.inkSoft }}>{$t(K + 'sub', 'One tap, only once. The store sees the answer, never anything about you.')}</Text>
    <View style={wrap}>{a.options.map(o => <Chip key={o.id} label={$t(K + o.id, o.label)} onPress={() => say(o.id)} />)}<Chip label={$t(K + 'skip', 'Don’t ask me')} onPress={() => say(null)} /></View>
  </Card>;
}

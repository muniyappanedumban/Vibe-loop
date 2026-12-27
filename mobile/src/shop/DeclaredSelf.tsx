// The buyer's optional word for "only women may book me" (owner 28 Dec; server driver_rules.py; driverWomenOnly OFF): woman, man, or nothing. On the profile page, never at sign-up.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Chip, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';

const K = 'app.shop.DeclaredSelf.';
type Said = 'woman' | 'man' | null;
export function DeclaredSelf() {
  const on = useSwitch('driverWomenOnly'); const [said, setSaid] = useState<Said | undefined>(undefined); const { toast, show } = useToast();
  useEffect(() => { if (!on) { setSaid(undefined); return; } call<{ declared: Said }>('GET', '/me/declared').then(x => setSaid(x.declared)).catch(() => setSaid(undefined)); }, [on]);
  if (!on || said === undefined) return null;
  const put = (v: Said) => call<{ declared: Said }>('PUT', '/me/declared', { declared: v }).then(x => { setSaid(x.declared); show($t(K + 'saved', 'Saved')); }).catch(e => show(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.'), 'err'));
  return <Card style={{ marginTop: S.md }}><Text accessibilityRole="header" style={T.h3}>{$t(K + 'title', 'I am (optional)')}</Text>
    <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'why', 'Some helpers and delivery people take bookings only from women. Say it only if you want your orders shown to them too. Nobody else sees this, and it changes nothing else.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      <Chip label={$t(K + 'woman', 'A woman')} active={said === 'woman'} onPress={() => put(said === 'woman' ? null : 'woman')} />
      <Chip label={$t(K + 'man', 'A man')} active={said === 'man'} onPress={() => put(said === 'man' ? null : 'man')} />
      <Chip label={$t(K + 'none', 'Rather not say')} active={said === null} onPress={() => put(null)} />
    </View>{toast}</Card>;
}

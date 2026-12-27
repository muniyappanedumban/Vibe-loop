import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card } from './UI';
import { call, useSession } from '../lib/api';

const later = new Set<string>();   // "Later" hides it until the app is opened again; it never blocks anything

/** Home, the day after an account was made by its number alone (features.addEmailReminder, OFF): one card asking for an address.
 *  The server decides when (GET /me/contact -> remindEmail); the card only shows what it says. */
export function AddEmailCard({ navigation }: { navigation: any }) {
  const on = useConfig(x => (x.cfg.features as any).addEmailReminder === true); const account = useSession(x => x.activeId) ?? '';
  const [show, setShow] = useState(false);
  useEffect(() => { let live = true; setShow(false); if (!on || later.has(account)) return;
    call<{ remindEmail?: boolean }>('GET', '/me/contact').then(r => { if (live) setShow(r.remindEmail === true); }).catch(() => {}); return () => { live = false; }; }, [on, account]);
  if (!on || !show) return null;
  return <Card style={{ marginTop: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{$t("app.components.AddEmailCard.title", "Add your email")}</Text>
    <Text style={[T.small, { marginTop: 4 }]}>{$t("app.components.AddEmailCard.why", "Your account has only a mobile number. An email gives you a second way back in if you change your number.")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      <Btn small title={$t("app.components.AddEmailCard.add", "Add email")} onPress={() => navigation.navigate('ChangeEmail')} />
      <Btn small kind="ghost" title={$t("app.components.AddEmailCard.later", "Later")} onPress={() => { later.add(account); setShow(false); }} />
    </View>
  </Card>;
}

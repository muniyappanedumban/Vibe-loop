// Passkeys (features.passkeys, OFF; server passkeys.py): list, add, remove. Adding works in a browser only (lib/passkeys).
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useState } from 'react';
import { ActivityIndicator, Text } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Row, Screen, Section, useToast, LoadState } from '../components/UI';
import { call, useSession } from '../lib/api';
import { ago } from '../lib/util';
import { addPasskey, passkeysHere, type Passkey } from '../lib/passkeys';
import { passkeyError } from '../lib/passkeyWire';

/** Another account starts a new page. */
export function Passkeys() { const id = useSession(s => s.activeId); return <Page key={id ?? ''} />; }
function Page() {
  const on = useConfig(s => (s.cfg.features as any).passkeys === true); const { toast, show } = useToast();
  const [items, setItems] = useState<Passkey[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [name, setName] = useState(''); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<{ items: Passkey[] }>('GET', '/me/passkeys').then(r => setItems(r.items)).catch(e => setErr(e.message)); }, []);
  useFocusEffect(load);
  const run = async (fn: () => Promise<unknown>, ok: string) => {
    if (busy) return; setBusy(true);
    try { await fn(); show(ok); load(); } catch (e: any) { const m = passkeyError(e); if (m) show(m, 'err'); } finally { setBusy(false); }
  };
  return (
    <Screen>
      <Header title={$t("app.screens.Passkeys.title", "Passkeys")} sub={$t("app.screens.Passkeys.sub", "Sign in with your device's own lock instead of a code")} />
      {err ? <Card><Text style={T.body} accessibilityRole="alert">{err}</Text><Btn small kind="ghost" title={$t("app.screens.Passkeys.again", "Try again")} onPress={load} style={{ marginTop: 10 }} /></Card>
        : !items ? <ListLoading style={{ marginTop: 30 }} />
        : <Card>
          {!items.length ? <LoadState empty={$t("app.screens.Passkeys.none", "You have no passkeys.")} /> : null}
          {items.map(k => <React.Fragment key={k.id}>
            <Row icon="lock" title={k.name} sub={k.lastUsedAt ? `Last used ${ago(k.lastUsedAt)}` : `Added ${ago(k.at)}`}
              right={ask === k.id ? undefined : <Btn small kind="ghost" title={$t("app.screens.Passkeys.remove", "Remove")} onPress={() => setAsk(k.id)} />} />
            {ask === k.id ? <>
              <Text style={T.small}>{$t("app.screens.Passkeys.ask", "You won't be able to sign in with this passkey any more. Remove it from your device's own list too.")}</Text>
              <Btn small kind="danger" disabled={busy} title={$t("app.screens.Passkeys.remove_yes", "Remove passkey")} style={{ marginTop: S.sm }} onPress={() => run(() => call('DELETE', `/me/passkeys/${encodeURIComponent(k.id)}`), 'Passkey removed').then(() => setAsk(null))} />
              <Btn small kind="ghost" title={$t("app.screens.Passkeys.keep", "Keep it")} style={{ marginTop: S.sm }} onPress={() => setAsk(null)} />
            </> : null}
          </React.Fragment>)}
        </Card>}
      {!on ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Passkeys.off", "Adding passkeys is switched off.")}</Text>
        : passkeysHere() ? <Section title={$t("app.screens.Passkeys.add_title", "Add a passkey")}><Card>
          <Field label={$t("app.screens.Passkeys.name", "Name, so you can tell it apart")} value={name} onChangeText={setName} maxLength={60} />
          <Btn title={$t("app.screens.Passkeys.add", "Add a passkey")} icon="lock" disabled={busy} onPress={() => run(async () => { await addPasskey(name); setName(''); }, 'Passkey added')} />
        </Card></Section>
        : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.Passkeys.web_only", "You can add a passkey in LoopVib's web version, in a browser that supports passkeys.")}</Text>}
      {toast}
    </Screen>
  );
}

// App PIN and second PIN (features.duressPin, OFF). The page looks the same whichever PIN opened the app. See lib/appPin.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Platform, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { check, remove, save, useAppPin } from '../lib/appPin';
import { pinProblem } from '../lib/appPinRules';
import { useAppLock } from '../lib/appLock';

const digits = (f: (t: string) => void) => (t: string) => f(t.replace(/\D/g, ''));
const pad = { keyboardType: 'number-pad' as const, secureTextEntry: true, maxLength: 6, autoComplete: 'off' as const };
export function AppPin({ navigation }: any) {
  const on = useConfig(s => (s.cfg.features as any).duressPin === true); const { ready, pins } = useAppPin(); const lock = useAppLock(); const { toast, show } = useToast();
  const [cur, setCur] = useState(''); const [pin, setPin] = useState(''); const [again, setAgain] = useState(''); const [second, setSecond] = useState(''); const [out, setOut] = useState(false); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<string | null>, ok: string) => {
    if (busy) return; setBusy(true);
    try { const no = await fn(); if (no) show(no, 'err'); else { show(ok); navigation.goBack(); } } catch (e: any) { show(e?.status === 403 ? 'To choose this for your other devices, sign out and in again, then set your PIN within 10 minutes.' : "Couldn't save. Nothing was changed.", 'err'); } finally { setBusy(false); setCur(''); }
  };
  const set = () => run(async () => {
    const no = pinProblem(pin, again, second); if (no) return no;
    const r = await check(cur); if ('error' in r) return r.error;
    if (!lock.on) { const e = await lock.set({ on: true }); if (e) return e; }
    else if (!pins && !(await lock.unlock())) return 'Not confirmed';      // an open phone in someone else's hands
    await save(r.as, pin, second, out); return null;
  }, 'PIN saved');
  const off = () => run(async () => { const r = await check(cur); if ('error' in r) return r.error; await remove(); return null; }, 'PIN removed');
  const title = $t("app.screens.AppPin.title", "App PIN");
  if (Platform.OS === 'web' || !ready || (!on && !pins)) return <Screen><Header title={title} /><Text style={T.small}>{$t("app.screens.AppPin.off", "The app PIN isn't available here.")}</Text></Screen>;
  return (
    <Screen>
      <Header title={title} sub={$t("app.screens.AppPin.sub", "Open VibeLoop with a PIN of its own instead of your phone's unlock")} />
      {pins ? <Card><Field label={$t("app.screens.AppPin.current", "Current PIN")} value={cur} onChangeText={digits(setCur)} {...pad} />
        <Btn small kind="ghost" title={$t("app.screens.AppPin.remove", "Remove PIN")} disabled={busy || cur.length < 6} onPress={off} /></Card> : null}
      {on ? <>
        <Section title={pins ? $t("app.screens.AppPin.change", "Change PIN") : $t("app.screens.AppPin.choose", "Choose a PIN")}><Card>
          <Field label={$t("app.screens.AppPin.new", "New PIN, 6 digits")} value={pin} onChangeText={digits(setPin)} {...pad} />
          <Field label={$t("app.screens.AppPin.again", "New PIN again")} value={again} onChangeText={digits(setAgain)} {...pad} />
        </Card></Section>
        <Section title={$t("app.screens.AppPin.second_title", "Second PIN (optional)")}><Card>
          <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.AppPin.second_why", "If someone makes you open VibeLoop, type this PIN instead. The app opens without the chats that have Vibe Lock. To see them again, sign out and sign in. Messages still waiting to be sent in those chats are removed from this phone.")}</Text>
          <Field label={$t("app.screens.AppPin.second", "Second PIN, 6 digits")} value={second} onChangeText={digits(setSecond)} {...pad} />
          <Row icon="layers" title={$t("app.screens.AppPin.others", "Also sign out this account on my other devices")} right={<Toggle value={out} onChange={setOut} label={$t("app.screens.AppPin.others", "Also sign out this account on my other devices")} />} />
        </Card></Section>
        <Text style={[T.small, { marginVertical: S.md }]}>{$t("app.screens.AppPin.keep", "Your PINs stay on this phone. If you forget yours, you can sign out from the lock screen and sign in again.")}</Text>
        <Btn title={busy ? 'Saving…' : 'Save PIN'} icon="lock" disabled={busy || (!!pins && cur.length < 6) || pin.length < 6 || again.length < 6} onPress={set} />
      </> : null}
      {toast}
    </Screen>
  );
}

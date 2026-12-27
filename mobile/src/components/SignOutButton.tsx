// Sign out: the last thing on every settings page, the short one and the full one.
import { t as $t } from '../lib/config';
import React from 'react';
import { S } from '../theme/tokens';
import { useSession } from '../lib/api';
import { signOut } from '../lib/sync';
import { maySignOut } from '../lib/maySignOut';
import { Btn } from './UI';

/** Last on the page, so nobody hits it on the way to a setting. */
export function SignOutButton({ navigation }: any) {
  const on = useSession(x => x.mode === 'online'); if (!on) return null;
  return <Btn kind="danger" title={$t("app.screens.Extras.sign_out", "Sign out")} style={{ marginTop: S.lg }} onPress={async () => { if (!(await maySignOut())) return; await signOut(); if (useSession.getState().activeId) return navigation.reset({ index: 0, routes: [{ name: 'Main' }] }); navigation.reset({ index: 0, routes: [{ name: 'SignIn' }] }); }} />;
}

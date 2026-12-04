import { t as $t } from './config';
import { useSession } from './api';
import { confirm } from './dialog';
import { useOutbox } from './outbox';
import { unsentOf } from './unsentRules';
/** Signing out deletes what this account hasn't sent yet: asked first, when there is any. false: they thought better of it, or somebody switched meanwhile. */
export async function maySignOut(id: string | null = useSession.getState().activeId): Promise<boolean> {
  const n = unsentOf(useOutbox.getState().items, id); if (!n) return true;
  const active = useSession.getState().activeId;
  const yes = await confirm({ title: $t("app.lib.maySignOut.title", "Sign out?"), message: $t("app.lib.maySignOut.unsent", "Not sent yet: {n}. Signing out deletes it from this phone.").replace('{n}', String(n)),
    ok: $t("app.lib.maySignOut.yes", "Sign out anyway"), cancel: $t("app.lib.maySignOut.no", "Stay signed in"), destructive: true });
  return yes && useSession.getState().activeId === active;
}

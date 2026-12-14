// L1159 (register): react to a friend's Drop with a selfie (features.postReactionSelfie, OFF). The front camera opens, one photo goes
// privately to the Drop's author in Hush (POST /posts/{id}/selfie); the server checks who may be messaged and that the Drop is visible.
import { hushShown } from '../lib/sides';
import React, { useState } from 'react';
import { Btn } from './UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';

export function PostSelfie({ postId, mine, show }: { postId: string; mine: boolean; show: (m: string, k?: 'ok' | 'err') => void }) {
  const on = useSwitch('postReactionSelfie');
  const [busy, setBusy] = useState(false);
  if (!on || mine || !online() || !hushShown()) return null;
  const go = async () => {
    if (busy) return; setBusy(true);
    try {
      const m = await pickMedia('camera', 'images', { front: true }); if (!m) return;
      const up = await uploadMedia(m.uri, m.mime, m.name);
      await call('POST', `/posts/${encodeURIComponent(postId)}/selfie`, { url: up.url });
      show($t('app.components.PostSelfie.sent', 'Selfie sent to them in Hush'));
    } catch (e: any) { show(e?.message ?? $t('app.components.PostSelfie.failed', 'That didn’t send'), 'err'); } finally { setBusy(false); }
  };
  return <Btn small kind="ghost" disabled={busy} title={$t('app.components.PostSelfie.react', 'React with a selfie')} onPress={go} style={{ marginTop: 6 }} />;
}

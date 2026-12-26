// Receiving shares from other apps (owner decision 5, features.shareReceive, OFF; package expo-share-intent).
// Text and links that another app shares open a new Drop with the words filled in; the person still decides what to post.
// Nothing is posted or sent by itself. Files are named and left for the person to pick in the normal flow (no silent upload).
// While the switch is off the shared item is dropped unseen; on the web there is nothing to receive.
import React, { useEffect } from 'react';
import { Platform } from 'react-native';
import { useConfig } from '../lib/config';
import { count, plural } from '../lib/plural';
import { t as $t } from '../lib/config';

export function ShareInbox({ go }: { go: (route: string, params: any) => void }) {
  const on = useConfig(c => (c.cfg.features as any)?.shareReceive === true);
  if (Platform.OS === 'web') return null;
  return <Receiver on={on} go={go} />;
}
function Receiver({ on, go }: { on: boolean; go: (route: string, params: any) => void }) {
  const { hasShareIntent, shareIntent, resetShareIntent } = require('expo-share-intent').useShareIntent();
  useEffect(() => {
    if (!hasShareIntent) return;
    if (on) {
      const words = [shareIntent?.text, shareIntent?.webUrl].filter(Boolean).join(' ').trim();
      const files = (shareIntent?.files ?? []).length;
      go('NewPost', { text: (words || (files ? `${count(files, $t("app.components.ShareInbox.file_one", "file"), $t("app.components.ShareInbox.file_other", "files"))} shared from another app: pick ${plural(files, $t("app.components.ShareInbox.it_one", "it"), $t("app.components.ShareInbox.it_other", "them"))} below.` : '')).slice(0, 200) });
    }
    resetShareIntent();
  }, [hasShareIntent]);   // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

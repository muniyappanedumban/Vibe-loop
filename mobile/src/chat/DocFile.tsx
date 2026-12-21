// E/077 a file in a chat (features.docPreview, OFF): the first tap says what it is (and shows the start of a text file), "Open" opens it.
// Inside the bubble, not a window of its own, so it stays under the Hush lock. OFF: one tap opens the file, as before.
import { vfs } from '../theme/tokens';
import { openChatFile } from './MsgExtras';
import React, { useState } from 'react';
import { Linking, Pressable, Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { useSession } from '../lib/api';
import { canRead, docKind, firstPart, type DocKind } from '../lib/docInfo';
import { mediaKindOf } from '../lib/mediaFile';
import { useMediaViewer } from './media';
import { S } from '../theme/tokens';
import { CC } from './theme';
import { CBtn } from './ui';

type Att = { url?: string | null; name?: string | null; size?: number | null; mime?: string | null };
export function DocFile({ att, me, pending, children }: { att?: Att | null; me: boolean; pending?: boolean; children: React.ReactNode }) {
  const on = useConfig(s => (s.cfg.features as any).docPreview === true); const [open, setOpen] = useState(false); const [text, setText] = useState<string | null>(null);
  const url = att?.url && !pending ? (att.url.startsWith('/') ? useSession.getState().apiUrl + att.url : att.url) : null;
  const { open: openMedia, viewer } = useMediaViewer();
  // a picture or video opens in the app's own viewer (owner order 7 Dec); other files keep the Open file flow
  const go = () => { if (!url || !att?.url) return; const mk = mediaKindOf(att.name, att.mime); if (mk) return openMedia({ uri: att.url!, kind: mk });  /* the raw address: the viewer shows it the way the bubble does (signed link, sign-in for protected media) */ openChatFile(att as any, me); };
  const tap = () => { if (!on) return go(); if (!url) return; setOpen(!open);
    if (!open && text === null && canRead(att?.name, att?.size) && att?.url?.startsWith('/')) fetch(url).then(r => (r.ok ? r.text() : '')).then(x => setText(firstPart(x))).catch(() => {}); };
  const what: Record<DocKind, string> = { pdf: 'PDF', word: 'Word', sheet: 'Excel', slides: 'PowerPoint', zip: 'ZIP', text: $t("app.chat.DocFile.text", "Text"), other: $t("app.chat.DocFile.file", "File") };
  const k = docKind(att?.name); const ink = { color: me ? '#fff' : CC.ink, fontSize: vfs(12) };
  return <View>
    <Pressable onPress={tap} accessibilityRole="button" accessibilityState={on ? { expanded: open } : undefined} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minWidth: 200 }}>{children}</Pressable>
    {on && open && url ? <View style={{ marginTop: S.sm, gap: S.sm, alignItems: 'flex-start' }}>
      <Text style={[ink, { fontWeight: '700' }]}>{what[k]}</Text>
      {text ? <Text selectable style={ink}>{text}</Text> : null}
      {k === 'zip' && !me ? <Text style={ink}>{$t("app.chat.DocFile.zip", "A ZIP can hold apps or other programs. Open it only if you know the sender and expected it.")}</Text> : null}
      <CBtn small kind="ghost" title={$t("app.chat.DocFile.open", "Open file")} onPress={go} /></View> : null}
    {viewer}
  </View>;
}

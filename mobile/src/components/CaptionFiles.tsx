// The captions of one's own video as a file (captionExport, OFF; server: video_edit.py): SRT for most video programs, VTT for websites. Only the person who posted it gets them.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, useToast } from './UI';
import { t as $t, useSwitch } from '../lib/config';
import { downloadFile } from '../lib/downloadPdf';
import { S, T } from '../theme/tokens';

const K = 'app.captionFiles.';
export function CaptionFiles({ postId }: { postId: string }) {
  const on = useSwitch('captionExport'); const [busy, setBusy] = useState(false); const { toast, show } = useToast(); if (!on) return null;
  const get = async (f: 'srt' | 'vtt') => { if (busy) return; setBusy(true); try { show(await downloadFile(`/posts/${encodeURIComponent(postId)}/captions.${f}`, `captions-${postId}.${f}`)); } catch (e: any) { show(e?.message ?? $t(K + 'not_now', 'The file could not be made now.'), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: 12 }}><Text style={T.h3}>{$t(K + 'title', 'Captions as a file')}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'sub', 'The words of this video with their times. Empty when it has no captions.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t(K + 'srt', 'For video programs (SRT)')} disabled={busy} onPress={() => get('srt')} /><Btn small kind="ghost" title={$t(K + 'vtt', 'For websites (VTT)')} disabled={busy} onPress={() => get('vtt')} /></View>{toast}</Card>;
}

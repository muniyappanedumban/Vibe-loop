// Saving a file from a page: one at a time, and when it fails the reason stays on the page with Try again. A message that goes away after two seconds is not enough for a receipt.
import React, { useState } from 'react';
import { View } from 'react-native';
import { t as $t } from '../lib/config';
import { downloadFile } from '../lib/downloadPdf';
import { LoadState } from './UI';

export function useFiles(show: (m: string) => void) {
  const [busy, setBusy] = useState(false); const [bad, setBad] = useState<{ why: string; again: () => Promise<unknown> } | null>(null);
  const run = async (fn: () => Promise<unknown>) => {
    if (busy) return; setBusy(true); setBad(null);
    try { const r = await fn(); if (typeof r === 'string' && r) show(r); } catch (e: any) { setBad({ why: e?.message || $t('app.file.server', 'LoopVib could not make this file just now. Try again.'), again: fn }); } finally { setBusy(false); }
  };
  return { busy, run, get: (path: string, file: string) => run(() => downloadFile(path, file)), note: bad ? <View accessibilityRole="alert"><LoadState err={bad.why} onRetry={() => { void run(bad.again); }} /></View> : null };
}

// Finished marks on the creator guides and a certificate per section (server: backend/app/learn_done.py; switch guideDone, OFF, needs creatorGrowth).
// Nothing is posted by itself: sharing is the person's own tap, through the phone's share sheet, with our own words.
import React, { useCallback, useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { Btn, Card, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { S, T } from '../theme/tokens';

const K = 'app.screens.GuideDone.'; const enc = encodeURIComponent;
export type DoneSection = { key: string; name: string; total: number; done: number; certificate?: string; givenAt?: number };
export type Done = { done: Record<string, number>; sections: DoneSection[] };
export const failed = (e: any) => e?.message || $t(K + 'failed', 'That didn’t work. Try again.');

/** The person's marks for one side of the app; null while they load or while the part is off. */
export function useGuideDone(mode: 'hush' | 'glow') {
  const on = useSwitch('guideDone'); const [d, setD] = useState<Done | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { if (!on || !online()) return; setErr(null); call<Done>('GET', `/learn/done?module=${mode}`).then(setD).catch(e => setErr(failed(e))); }, [on, mode]);
  useEffect(() => { let live = true; if (!on || !online()) { setD(null); return; } call<Done>('GET', `/learn/done?module=${mode}`).then(r => { if (live) setD(r); }).catch(e => { if (live) setErr(failed(e)); }); return () => { live = false; }; }, [on, mode]);
  return { on, d, err, load, setD };
}

/** "Mark as finished" under a guide; the mark goes to the server before anything is shown, and a second tap waits for the first. */
export function FinishedButton({ slug, mode }: { slug: string; mode: 'hush' | 'glow' }) {
  const { on, d, setD } = useGuideDone(mode); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  if (!on || !d) return null;
  const is = slug in d.done;
  const flip = async () => { if (busy) return; setBusy(true); try { const r = await call<Done>(is ? 'DELETE' : 'POST', `/learn/guides/${enc(slug)}/done?module=${mode}`); setD(r); const sec = r.sections.find(s => s.certificate && !d.sections.find(o => o.key === s.key)?.certificate); if (sec) show($t(K + 'earned', 'You finished every guide of {s}. Your certificate is in the list.').replace('{s}', sec.name)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <><Btn small kind={is ? 'ghost' : 'prism'} icon="check" disabled={busy} title={is ? $t(K + 'finished', 'Finished · tap to undo') : $t(K + 'mark', 'Mark as finished')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={flip} />{toast}</>;
}

/** The section's progress and, once every guide is finished, its certificate with a share button and the PDF paper. */
export function SectionCertificate({ section, mode }: { section: DoneSection | undefined; mode: 'hush' | 'glow' }) {
  const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  if (!section || !section.total) return null;
  const share = async () => { if (busy) return; setBusy(true); try { const c = await call<{ certificate: string; name: string; who: string; givenAt: number }>('GET', `/learn/sections/${enc(section.key)}/certificate?module=${mode}`); await Share.share({ message: $t(K + 'share_words', '{who} finished every LoopVib guide of {s} on {d}. Certificate {no}: anybody can check it on LoopVib.').replace('{who}', c.who).replace('{s}', c.name).replace('{d}', dateTime(c.givenAt, { day: 'numeric', month: 'long', year: 'numeric' })).replace('{no}', c.certificate) }); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: S.sm }}>
    <Text style={T.h3}>{section.certificate ? $t(K + 'cert', 'Certificate · {no}').replace('{no}', section.certificate) : $t(K + 'progress', '{n} of {t} guides finished').replace('{n}', String(section.done)).replace('{t}', String(section.total))}</Text>
    <Text style={T.small}>{section.certificate ? $t(K + 'cert_sub', 'Every guide of this section finished on {d}. Anybody can check the number on LoopVib.').replace('{d}', dateTime(section.givenAt ?? 0, { day: 'numeric', month: 'long', year: 'numeric' })) : $t(K + 'progress_sub', 'Finish every guide here and your certificate comes by itself.')}</Text>
    {section.certificate ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}><Btn small icon="send" disabled={busy} title={$t(K + 'share', 'Share')} onPress={share} /></View> : null}
    {toast}
  </Card>;
}

// M23: the box for describing each picture. Optional; people who use a screen reader hear it.
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Field } from './UI';
import { ALT_MAX, anyAlt, type Alts } from '../lib/imageAlt';
import type { TrayItem } from '../lib/media';
import { canDescribe, describePicture } from '../lib/describePicture';
export const useAltOn = () => useConfig(s => (s.cfg.features as any).imageAlt === true);   // missing (older server) = off
export function AltTexts({ items, locked, alts, onChange }: { items: TrayItem[]; locked: boolean; alts: Alts; onChange: (a: Alts) => void }) {
  const on = useAltOn(); const [open, setOpen] = useState(false); const pics = items.map((it, i) => ({ it, n: i + 1 })).filter(x => x.it.file.kind === 'image');
  const group = useConfig(s => (s.cfg.features as any).rji === true && (s.cfg.features as any).rjiVision === true), [raji, setRaji] = useState(false);      // RAJI's help: the admin's switch, then the admin's row
  useEffect(() => { let live = true; if (on && group && open) void canDescribe().then(y => { if (live) setRaji(y); }); else setRaji(false); return () => { live = false; }; }, [on, group, open]);
  if (!on || !pics.length) return null;
  if (!open) return <Btn small kind="ghost" title={anyAlt(items, alts) ? $t("app.components.AltTexts.edit", "Edit picture descriptions") : $t("app.components.AltTexts.add", "Describe your pictures")} onPress={() => setOpen(true)} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />;
  return <View style={{ marginTop: S.sm }}>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t("app.components.AltTexts.why", "Optional. People who use a screen reader hear this.")}</Text>
    {pics.map(({ it, n }) => <View key={it.id}><Field label={`${$t("app.components.AltTexts.picture", "Picture")} ${n}`} value={alts[it.file.uri] ?? ''} editable={!locked} maxLength={ALT_MAX} multiline onChangeText={v => onChange({ ...alts, [it.file.uri]: v })} />
      {raji && !locked ? <RajiWords uri={it.file.uri} now={alts[it.file.uri] ?? ''} onUse={v => onChange({ ...alts, [it.file.uri]: v })} /> : null}</View>)}
  </View>;
}
/** RAJI's words for one picture. They go into the box only when the person taps Use. */
function RajiWords({ uri, now, onUse }: { uri: string; now: string; onUse: (v: string) => void }) {
  const [words, setWords] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState('');
  const ask = async () => { setBusy(true); setErr(''); try { setWords(await describePicture(uri)); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } };
  const full = (now.trim() ? `${now.trim()} ${words}` : words).slice(0, ALT_MAX);
  return <View style={{ marginBottom: S.md }}>
    {words ? <><Text style={T.body}>{words}</Text><Text style={[T.small, { marginVertical: S.xs }]}>{$t("app.components.AltTexts.raji_note", "RAJI only names colours, counts faces and reads words. It can be wrong. Check it, and add what the picture shows.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t("app.components.AltTexts.raji_use", "Use these words")} onPress={() => { onUse(full); setWords(''); }} /><Btn small kind="ghost" title={$t("app.components.AltTexts.raji_no", "No, thanks")} onPress={() => setWords('')} /></View></>
      : <Btn small kind="ghost" disabled={busy} title={$t("app.components.AltTexts.raji", "Let RAJI help")} onPress={ask} style={{ alignSelf: 'flex-start' }} />}
    {err ? <Text style={T.small}>{err}</Text> : null}
  </View>;
}

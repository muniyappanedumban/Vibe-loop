// APPEAR-3: personal colour studio (Glow and Hush separately, WCAG AA checked on the server) + shareable themes
// (publish → code, import by code with a preview first, report). Both only show when the admin has switched them on.
import React, { useEffect, useState } from 'react';
import { View, Text, TextInput, Pressable } from 'react-native';
import { C, T } from '../theme/tokens';
import { Btn, Segmented, Toggle, useToast } from '../components/UI';
import { useConfig, t as $t } from '../lib/config';
import { call, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { keepPal, phonePals } from '../lib/phoneColors';
import { myColors, restartToApply } from '../theme/appearance';
import { checks } from '../lib/contrast';
import { useMyThemeFavs, useThemeFavs } from '../lib/themeFavs';
import { isFav, MAX_FAVS } from '../lib/themeFavRules';

type Pal = { bg: string; surface: string; ink: string; primary: string; accent: string };
const KEYS: (keyof Pal)[] = ['bg', 'surface', 'ink', 'primary', 'accent'];
const LABEL: Record<keyof Pal, string> = { bg: 'Background', surface: 'Cards', ink: 'Text', primary: 'Buttons', accent: 'Highlights' };
const START: Record<'glow' | 'hush', Pal> = {
  glow: { bg: '#FFFFFF', surface: '#F4F6FA', ink: '#111827', primary: '#5B3FD9', accent: '#C2187A' },
  hush: { bg: '#F2FAFA', surface: '#FFFFFF', ink: '#0B1416', primary: '#1E4C80', accent: '#0E7C86' },
};
const hex = (v: string) => /^#[0-9A-Fa-f]{6}$/.test(v);

function Swatches({ p }: { p: Pal }) {
  return <View style={{ flexDirection: 'row', gap: 6, marginVertical: 6 }} accessibilityLabel="Theme colours">
    {KEYS.map(k => <View key={k} style={{ width: 28, height: 28, borderRadius: 8, backgroundColor: p[k], borderWidth: 1, borderColor: C.line }} />)}
  </View>;
}

/** Curated 047: how these colours look together, and which pairs are hard to read, before saving. */
function ContrastPreview({ p }: { p: Pal }) {
  return <View style={{ marginTop: 12, padding: 14, borderRadius: 14, backgroundColor: p.bg, borderWidth: 1, borderColor: C.line }}>
    <View style={{ padding: 12, borderRadius: 10, backgroundColor: p.surface }}>
      <Text style={{ color: p.ink, fontSize: 16 }}>{$t("app.screens.ThemeStudio.preview_text", "This is how your text looks.")}</Text>
      <Text style={{ color: '#FFFFFF', backgroundColor: p.primary, alignSelf: 'flex-start', marginTop: 8, paddingHorizontal: 14, paddingVertical: 8, borderRadius: 10, overflow: 'hidden', fontWeight: '700' }}>{$t("app.screens.ThemeStudio.preview_button", "Button")}</Text>
    </View>
    <View style={{ height: 4, width: 60, borderRadius: 2, marginTop: 10, backgroundColor: p.accent }} />
    <View style={{ marginTop: 10, padding: 10, borderRadius: 10, backgroundColor: C.surface }}>
      {checks(p).map(c => <Text key={c.what} style={[T.small, { color: c.ok ? C.ink : C.danger }]}>{c.what}: {c.ok ? 'easy to read' : `hard to read (${c.ratio}:1, needs ${c.need}:1)`}</Text>)}
    </View>
  </View>;
}

export function ThemeStudio() {
  const a = useConfig(s => s.cfg.appearance);
  const { show: toastShow, toast: node } = useToast();
  const show = (m: string, err?: boolean) => toastShow(m, err ? 'err' : 'ok');
  const favs = useMyThemeFavs(); const toggleFav = useThemeFavs(x => x.toggle);
  const [mod, setMod] = useState<'glow' | 'hush'>('hush');
  const saved = (myColors() as any)[mod] as Pal | undefined;
  const [pal, setPal] = useState<Pal>(saved ?? START[mod]);
  const [adjust, setAdjust] = useState(true);
  const phoneOn = useConfig(s => (s.cfg.features as any).phoneColors === true); const me = useSession(s => s.activeId);
  const [onPhone, setOnPhone] = useState<{ glow?: boolean; hush?: boolean }>({});   // curated 060: what is kept on this phone only, then what the person changed
  useEffect(() => { let here = true; setOnPhone({}); if (phoneOn) phonePals(me).then(p => { if (here) setOnPhone(x => ({ glow: !!p.glow, hush: !!p.hush, ...x })); }).catch(() => {}); return () => { here = false; }; }, [phoneOn, me]);
  const [name, setName] = useState(''); const [code, setCode] = useState(''); const [pv, setPv] = useState<any>(null);
  if (a?.colorStudio?.enabled !== true && a?.sharedThemes?.enabled !== true) return null;   // R114 port: strict, missing = OFF
  const pick = (m: 'glow' | 'hush') => { setMod(m); setPal(((myColors() as any)[m] as Pal) ?? START[m]); };
  const save = async (p: Pal, m = mod) => {
    const at = scope();
    try { const local = phoneOn && !!me && (onPhone[m] ?? !!(await phonePals(me))[m]); if (!same(at)) return;   // another account came in: its saved colours are not touched
      const r = await call<any>('PUT', '/me/theme-colors', { module: m, colors: p, adjust, ...(local ? { keep: false } : {}) });
      if (me) await keepPal(me, m, local ? r.colors : null);   // for the account that saved; also with the switch off, or an old copy would win later
      setPal(r.colors); show(r.adjusted?.length ? `Saved — ${r.adjusted.join('; ')}. Restarting…` : 'Saved — restarting to apply');
      const { syncMyColors } = require('../theme/appearance'); await syncMyColors(true); setTimeout(restartToApply, 1200);
    } catch (e: any) { show(e.message, true); }
  };
  const publish = async () => {
    try { const r = await call<any>('POST', '/me/themes', { name, module: mod, colors: pal }); show(`Shared — code ${r.code}`); setName(''); }
    catch (e: any) { show(e.message, true); }
  };
  const load = async (c = code) => { try { setPv(await call<any>('GET', `/themes/${encodeURIComponent(c.trim())}`)); } catch (e: any) { setPv(null); show(e?.status === 429 ? $t("app.screens.ThemeStudio.too_many_tries", "Too many tries. Please wait a minute and try again.") : e.message, true); } };   // vibeloop8: GET /themes/{code} is limited per IP
  const report = async () => { try { const r = await call<any>('POST', `/themes/${pv.code}/report`, { details: 'Reported from the theme preview' }); show(`Reported — ticket ${r.ticket}`); setPv(null); } catch (e: any) { show(e?.status === 409 ? $t("app.screens.ThemeStudio.already_reported", "You already reported this theme") : e.message, true); if (e?.status === 409) setPv(null); } };   // vibeloop8: a second report is 409
  const field = { borderWidth: 1, borderColor: C.line, borderRadius: 10, paddingHorizontal: 10, paddingVertical: 6, color: C.ink, minWidth: 96 } as const;
  return (
    <View style={{ marginTop: 14 }}>
      {node}
      <Text style={T.h3}>My colours</Text>
      <Segmented options={[{ key: 'hush', label: 'Hush' }, { key: 'glow', label: 'Glow' }]} value={mod} onChange={(v: string) => pick(v as any)} />
      {a?.colorStudio?.enabled === true ? <>
        {KEYS.map(k => (
          <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 8 }}>
            <View style={{ width: 24, height: 24, borderRadius: 6, backgroundColor: hex(pal[k]) ? pal[k] : 'transparent', borderWidth: 1, borderColor: C.line }} />
            <Text style={[T.small, { flex: 1 }]}>{LABEL[k]}</Text>
            <TextInput value={pal[k]} onChangeText={v => setPal({ ...pal, [k]: v.trim() })} autoCapitalize="characters" maxLength={7} style={field} accessibilityLabel={`${LABEL[k]} colour hex`} />
          </View>))}
        {KEYS.every(k => hex(pal[k])) ? <ContrastPreview p={pal} /> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 10 }}>
          <Text style={[T.small, { flex: 1 }]}>Fix unreadable colours for me</Text><Toggle value={adjust} onChange={setAdjust} label="Fix unreadable colours" />
        </View>
        {phoneOn ? <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 10 }}>
          <Text style={[T.small, { flex: 1 }]}>{$t("app.screens.ThemeStudio.phone_only", "Keep these colours on this phone only")}</Text>
          <Toggle value={!!onPhone[mod]} onChange={v => setOnPhone(x => ({ ...x, [mod]: v }))} label={$t("app.screens.ThemeStudio.phone_only", "Keep these colours on this phone only")} />
        </View> : null}
        <Text style={[T.tiny, { marginTop: 4 }]}>Text must stay readable (WCAG AA, 4.5:1). Glow and Hush are saved separately.</Text>
        <Btn small title={`Save ${mod === 'hush' ? 'Hush' : 'Glow'} colours`} style={{ marginTop: 8 }} disabled={!KEYS.every(k => hex(pal[k]))} onPress={() => save(pal)} />
      </> : null}
      {a?.sharedThemes?.enabled === true ? <>
        <Text style={[T.h3, { marginTop: 16 }]}>Share a theme</Text>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}>
          <TextInput value={name} onChangeText={setName} placeholder="Theme name (2–40)" maxLength={40} style={[field, { flex: 1 }]} accessibilityLabel="Theme name" />
          <Btn small title="Share" disabled={name.trim().length < 2 || !KEYS.every(k => hex(pal[k]))} onPress={publish} />
        </View>
        <Text style={[T.h3, { marginTop: 16 }]}>Use a theme code</Text>
        <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}>
          <TextInput value={code} onChangeText={setCode} placeholder="e.g. 3F9A12BC" autoCapitalize="characters" maxLength={16} style={[field, { flex: 1 }]} accessibilityLabel="Theme code" />
          <Btn small kind="ghost" title="Preview" disabled={code.trim().length < 4} onPress={() => load()} />
        </View>
        {favs.length ? <><Text style={[T.small, { marginTop: 12 }]}>{$t("app.screens.ThemeStudio.favourites", "Favourites")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>
            {favs.map(f => <Pressable key={f.code} onPress={() => load(f.code)} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 14, borderRadius: 22, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface }}>
              <Text style={T.small}>{f.name} · {f.module === 'hush' ? 'Hush' : 'Glow'}</Text></Pressable>)}
          </View></> : null}
        {pv ? <View style={{ marginTop: 8 }}>
          <Text style={T.small}>{pv.name} · {pv.module === 'hush' ? 'Hush' : 'Glow'} · font {pv.font}</Text>
          <Swatches p={pv.colors} />
          <View style={{ flexDirection: 'row', gap: 8 }}>
            {a?.colorStudio?.enabled === true ? <Btn small title="Apply" onPress={() => save(pv.colors, pv.module)} /> : null}
            <Btn small kind="ghost" title={isFav(favs, pv.code) ? $t("app.screens.ThemeStudio.remove_favourite", "Remove favourite") : $t("app.screens.ThemeStudio.add_favourite", "Add to favourites")}
              onPress={() => (!isFav(favs, pv.code) && favs.length >= MAX_FAVS ? show(`You can keep ${MAX_FAVS} favourites. Remove one first.`, true) : toggleFav({ code: pv.code, name: pv.name, module: pv.module }))} />
            <Pressable onPress={report} accessibilityRole="button" accessibilityLabel="Report this theme"><Text style={[T.small, { color: C.danger, paddingVertical: 8 }]}>Report</Text></Pressable>
          </View>
        </View> : null}
      </> : null}
    </View>
  );
}

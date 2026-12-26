// The small Rules icon of a module or section (moduleRules, OFF): the admin's rules in the person's language, prices from the price book (read only),
// and "I have read it" when the admin marked it must-read; then it opens by itself until read.
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { Icon } from './Icon';
import { Btn } from './UI';
import { MoModal } from '../lib/motion';
import { call } from '../lib/api';
import { flash } from '../lib/flash';
import { loadConfig, useConfig, useShownLang, t as $t } from '../lib/config';
import { useRoute } from '@react-navigation/native';
import { inLang, mustAsk, nextOpen, type RuleItem, type RulesCfg } from '../lib/moduleRules';
import { moduleOfRoute } from '../lib/tourRoutes';
import { C, S, T } from '../theme/tokens';

export function RulesButton({ k, color = C.inkSoft, screen }: { k: string; color?: string; screen?: string }) {
  const { it, lang, cfg } = useRule(k); const ask = mustAsk(cfg, k); const [open, setOpen] = useState(false), [busy, setBusy] = useState(false);
  useEffect(() => { if (ask) setOpen(true); }, [ask]);
  const text = inLang(it?.rules, lang); const prices = (it?.prices ?? []).filter(p => p.lines.length);
  if (!it || (!text && !prices.length)) return null;
  const read = async () => { setBusy(true); try { await call('POST', `/me/module-rules/${encodeURIComponent(k)}/read`, { v: it.v ?? 0 }); await loadConfig(); setOpen(false); } catch { await loadConfig(); } finally { setBusy(false); } };
  const name = inLang(it.name, lang) || $t('app.rules.title', 'Rules');
  const own = (key: string, off: boolean) => { setBusy(true); call('PUT', `/me/module-rules/${encodeURIComponent(key)}`, { off }).then(() => loadConfig()).catch((e: any) => flash(e?.message || $t('app.ux6.not_saved', 'Not saved. Try again.'), 'err')).finally(() => setBusy(false)); };
  const hidden = screen ? (cfg?.off ?? []).filter(x => x.startsWith(screen + '.')) : [];
  return <>
    <Pressable accessibilityRole="button" accessibilityLabel={$t('app.rules.open', 'Rules of {n}').replace('{n}', name)} hitSlop={10} onPress={() => setOpen(true)} style={{ padding: 4 }}><Icon name="library" size={20} color={color} /></Pressable>
    <MoModal visible={open} transparent animationType="slide" onRequestClose={() => { if (!ask) setOpen(false); }}>
      <View style={{ flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(0,0,0,0.4)' }}><View style={{ backgroundColor: C.surface, borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: S.lg, maxHeight: '80%' }}>
        <Text style={T.h2}>{name}</Text>{nextOpen(it.hours) ? <Text style={[T.small, { marginTop: 4 }]}>{$t('app.rules.hours', 'Open {h} (India time)').replace('{h}', nextOpen(it.hours)!)}</Text> : null}
        <ScrollView style={{ marginTop: S.md }}>{text ? <Text style={T.body}>{text}</Text> : null}
          {prices.map(p => <View key={p.code} style={{ marginTop: S.md }}>{p.lines.map((l, i) => <Text key={i} style={T.body}>{l}</Text>)}</View>)}</ScrollView>
        {k.includes('.') && !it.mandatory ? <Btn kind="ghost" title={$t('app.rules.hide', 'Hide this part for me')} disabled={busy} onPress={() => { own(k, true); setOpen(false); }} /> : null}
        {hidden.map(h => <Btn key={h} kind="ghost" title={$t('app.rules.show', 'Show {n} again').replace('{n}', inLang(cfg?.items?.[h]?.name, lang) || h.split('.')[1])} disabled={busy} onPress={() => own(h, false)} />)}
        <View style={{ marginTop: S.md }}>{ask ? <Btn title={$t('app.rules.read', 'I have read it')} disabled={busy} onPress={read} /> : <Btn kind="ghost" title={$t('app.rules.close', 'Close')} onPress={() => setOpen(false)} />}</View>
      </View></View>
    </MoModal></>;
}

/** In page headers: the Rules icon of the module this page belongs to (tourRoutes), else of the page itself (admin key = the page name). */
export function PageRules({ color }: { color?: string }) {
  let r: string | null = null; try { r = useRoute().name; } catch { /* outside a screen */ }
  const { cfg } = useRule(''); if (!cfg || !r) return null;
  const k = cfg.items[moduleOfRoute(r) ?? ''] ? moduleOfRoute(r)! : r;
  return cfg.items[k] ? <RulesButton k={k} color={color} screen={r} /> : null;
}

export function useRule(key: string): { it: RuleItem | null; lang: string; cfg: RulesCfg | undefined } {
  const cfg = useConfig(s => (s.cfg as any).moduleRules as RulesCfg | undefined); const lang = useShownLang();
  return { it: cfg?.items?.[key] ?? null, lang, cfg };
}

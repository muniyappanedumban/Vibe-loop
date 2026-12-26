// The pieces of an answer: its boxes, the answer itself, bars, a list and a small drawing. All in the look the person chose.
import { num } from '../lib/locale';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { SvgXml } from 'react-native-svg';
import { Bar, Card, Choices, Field, Segmented } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { LevelBar } from '../components/LevelBar';
import { t as $t } from '../lib/config';
import { C, R, S, T } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';
import { typedNum, type Ans, type Handy, type Inp } from './lib/base';

export const K = 'app.handy.';
export const ICON: Record<string, IconName> = { feed: 'home', video: 'film', make: 'wand', chat: 'chat', call: 'mic', group: 'users', raji: 'spark', day: 'calendar', family: 'heart', shop: 'shop', move: 'bolt', trip: 'compass', work: 'archive', play: 'trophy', creator: 'star', biz: 'chart', ads: 'graph', pay: 'cash', safe: 'shield', set: 'gear', web: 'globe', fast: 'motion', home: 'home' };
// Names and lines of the book are looked up by the id of the answer, so a language pack can bring its own words.
export const nameOf = (x: Handy) => $t(`${K}n.${x.id}`, x.name);
export const sayOf = (x: Handy) => $t(`${K}s.${x.id}`, x.say);
const labelOf = (x: Handy, i: Inp) => $t(`${K}i.${x.id}.${i.k}`, i.label);

/** The colours of a drawing are words; here they become the colours of the look in use. */
export function Drawing({ xml }: { xml: string }) {
  const sky = useSkyline('glow'); const [, w, h] = /viewBox="0 0 ([\d.]+) ([\d.]+)"/.exec(xml) ?? ['', '1', '1'];
  const col: Record<string, string> = { acc: sky?.c.accent ?? C.violet, ink: sky?.c.ink ?? C.ink, field: sky?.c.surface2 ?? C.track, line: sky?.c.line ?? C.line, bad: C.danger, card: sky?.c.surface ?? C.surface };
  return <View accessible accessibilityRole="image" accessibilityLabel={$t(K + 'drawing', 'A small drawing of the answer')} style={{ width: '100%', maxWidth: 420, alignSelf: 'center', aspectRatio: +w / +h, borderRadius: R.md, overflow: 'hidden' }}>
    <SvgXml xml={xml.replace(/ role="img"/, '').replace(/var\(--(\w+)\)/g, (_, k: string) => col[k] ?? col.ink)} width="100%" height="100%" /></View>;
}
/** The answer: said to a screen reader when it changes. */
export function Answer({ a }: { a: Ans }) {
  return <View style={{ gap: S.sm }}><View accessibilityLiveRegion="polite" style={{ gap: S.xs }}><Text style={T.h2}>{a.big}</Text>{a.sub ? <Text style={T.body}>{a.sub}</Text> : null}</View>
    {a.s ? <Drawing xml={a.s} /> : null}
    {a.b?.length ? <View style={{ gap: S.sm }}>{a.b.map((b, i) => <View key={i} accessible accessibilityLabel={`${b[0]}: ${b[2] ?? Math.round(b[1] * 100) + '%'}`} style={{ gap: S.xs }}><View style={{ flexDirection: 'row', gap: S.sm }}><Text style={[T.small, { flex: 1, minWidth: 0 }]}>{b[0]}</Text><Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{b[2] ?? ''}</Text></View><Bar pct={Math.round(b[1] * 100)} /></View>)}</View> : null}
    {a.l?.length ? <View style={{ gap: S.xs }}>{a.l.map((x, i) => <Text key={i} style={T.body}>{`${i + 1}. ${x}`}</Text>)}</View> : null}</View>;
}
const SWATCH = ['#8a1c3b', '#e0b040', '#1638b8', '#2f6bff', '#6a4dff', '#ff6a4d', '#0f766e', '#111827', '#ffffff'];
const Step = ({ name, label, onPress }: { name: string; label: string; onPress: () => void }) => <Pressable accessibilityRole="button" accessibilityLabel={label} onPress={onPress} style={({ pressed }) => ({ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violetSoft, opacity: pressed ? 0.6 : 1 })}><Text style={[T.h3, { color: C.violet }]}>{name}</Text></Pressable>;

/** One box of an answer: a slider with steps and a number to type, a text, a few choices, or a colour. */
export function Box({ x, i, v, onChange }: { x: Handy; i: Inp; v: any; onChange: (v: any) => void }) {
  const label = labelOf(x, i);
  if (i.type === 'c') { const opts = i.opts!.map(o => ({ key: o, label: $t(`${K}o.${o}`, o) })); return <View style={{ gap: S.xs }}><Text style={T.small}>{label}</Text>{i.opts!.length <= 3 && i.opts!.every(o => o.length <= 12) ? <Segmented options={opts} value={v} onChange={onChange} /> : <Choices options={opts} value={v} onChange={onChange} />}</View>; }
  if (i.type === 'col') return <View style={{ gap: S.xs }}><Text style={T.small}>{label}</Text><View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{[...new Set([String(i.def), ...SWATCH])].map(c => <Pressable key={c} accessibilityRole="radio" accessibilityLabel={`${label} ${c}`} accessibilityState={{ checked: v === c }} aria-checked={v === c} onPress={() => onChange(c)} style={{ width: 44, height: 44, borderRadius: 22, borderWidth: v === c ? 4 : 1, borderColor: v === c ? C.violet : C.line, backgroundColor: c }} />)}</View></View>;
  if (i.type === 't') return <Field label={label} value={String(v)} onChangeText={onChange} maxLength={2000} multiline={String(i.def).length > 34} autoCorrect={false} />;
  const lo = i.min!, hi = i.max!, st = i.step ?? 1, n = Number(v), fit = (q: number) => +Math.min(hi, Math.max(lo, Math.round(q / st) * st)).toFixed(4);
  return <View><LevelBar label={label} value={Math.round(((n - lo) / (hi - lo || 1)) * 100)} text={num(n, 3)} onChange={p => onChange(p <= 0 ? lo : p >= 100 ? hi : fit(lo + ((hi - lo) * p) / 100))} />
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Step name="−" label={$t(K + 'less', 'Less')} onPress={() => onChange(fit(n - st))} /><View style={{ flex: 1 }}><NumberBox label={label} v={n} lo={lo} hi={hi} onChange={onChange} /></View><Step name="+" label={$t(K + 'more', 'More')} onPress={() => onChange(fit(n + st))} /></View></View>;
}
/** A number typed by hand: kept as typed until it is left, then put inside the limits. */
function NumberBox({ label, v, lo, hi, onChange }: { label: string; v: number; lo: number; hi: number; onChange: (n: number) => void }) {
  const [typed, setTyped] = React.useState<string | null>(null);
  React.useEffect(() => { setTyped(t => (t !== null && typedNum(t) !== v ? null : t)); }, [v]);      // a step, the slider or the example changed it meanwhile: that one counts, not what was typed before
  return <Field accessibilityLabel={label} value={typed ?? String(v)} keyboardType={lo < 0 ? 'numbers-and-punctuation' : 'decimal-pad'} maxLength={12} onChangeText={s => { setTyped(s); const n = typedNum(s); if (n !== null && n >= lo && n <= hi) onChange(n); }} onBlur={() => { const n = typedNum(typed ?? ''); if (n !== null) onChange(Math.min(hi, Math.max(lo, n))); setTyped(null); }} />;
}
/** One answer in a list. */
export function Line({ x, onPress, right }: { x: Handy; onPress?: () => void; right?: React.ReactNode }) {
  return <Card onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Icon name={ICON[x.sec] ?? 'bulb'} size={22} color={C.violet} /><View style={{ flex: 1, minWidth: 0 }}><Text style={[T.body, { fontWeight: '700' }]}>{nameOf(x)}</Text><Text style={T.small}>{sayOf(x)}</Text></View>{right ?? (onPress ? <Icon name="chevron" size={18} color={C.inkSoft} /> : null)}</Card>;
}

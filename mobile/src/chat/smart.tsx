// Hush "smart messages": rich text, special cards carried as text tokens (so every client & old build can show them),
// slash commands, smart replies, quick replies, and local chat prefs (archive / mark unread).
import { dateTime } from '../lib/locale';
import { vfs } from '../theme/tokens';
import { linkKey } from '../lib/linkKey';
import { t as $t } from '../lib/config';
import { openLinkSafely } from '../lib/linkSafety';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking } from 'react-native';
import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { openLink, openRoute } from '../lib/guard';
import { useTravelOn } from '../lib/travel';
import { openMapApp, type Goal } from '../lib/openMapApp';
import { Ev } from '../lib/motionEvent';
import { CC } from './theme';
import { ChatIcon } from './ChatIcon';
import { areaName } from '../lib/smallRules';
import { MojiInline } from '../components/MojiText';
import { parseEngine, type EngineCard } from '../engines/core';
import { EngineCardView } from '../engines/Touch';
import { BigMoods, useBigMoods } from './MoodText';
import { LiftThere } from './ChatGo';

// ---------- rich text: *bold* _italic_ ~strike~ `code` ||spoiler|| @mention ----------
export function RichText({ text, me, onMention, scale = 1 }: { text: string; me: boolean; onMention?: (h: string) => void; scale?: number }) {
  const [shown, setShown] = useState<Record<string, boolean>>({});   // by place AND words: an edited message hides its new ones again
  const parts = text.split(/(:(?:i_)?[a-z]+-[a-z]+-[a-z]+:|(?:loopvib|vibeloop):\/\/open\/CallLinkOpen\?t=[A-Za-z0-9_-]{8,64}|https?:\/\/[^\s<>"]+[^\s<>".,;:!?)\]]|\*[^*\n]+\*|_[^_\n]+_|~[^~\n]+~|`[^`\n]+`|\|\|[^|\n]+\|\||@[a-z0-9._]{3,20})/gi).filter(Boolean);
  const base = { fontSize: vfs(15) * scale, fontWeight: '500' as const, color: me ? '#fff' : CC.ink, lineHeight: 21 * scale };
  const big = useBigMoods(text, 'hush');      // chatMoodSet (OFF): 1 to 3 emoji alone show big and moving
  if (big) return <BigMoods text={text} color={base.color} />;
  return (
    <Text style={base}>{parts.map((p, i) => {
      if (/^(?:loopvib|vibeloop):\/\/open\/CallLinkOpen/i.test(p)) return <Text key={i} {...linkKey(() => openLink(p))} onPress={() => openLink(p)} accessibilityRole="link" style={{ fontWeight: '700', color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{$t('app.chat.smart.open_call_link', 'Open the call link')}</Text>;
      if (/^https?:\/\//i.test(p)) return <Text key={i} {...linkKey(() => openLinkSafely(p))} onPress={() => openLinkSafely(p)} accessibilityRole="link" accessibilityHint={$t("app.chat.smart.shows_where_the_link_goes_before_opening", "Shows where the link goes before opening")} style={{ color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{p}</Text>;  // curated #016
      if (/^\*[^*]+\*$/.test(p)) return <Text key={i} style={{ fontWeight: '700' }}>{p.slice(1, -1)}</Text>;
      if (/^_[^_]+_$/.test(p)) return <Text key={i} style={{ fontStyle: 'italic' }}>{p.slice(1, -1)}</Text>;
      if (/^~[^~]+~$/.test(p)) return <Text key={i} style={{ textDecorationLine: 'line-through' }}>{p.slice(1, -1)}</Text>;
      if (/^`[^`]+`$/.test(p)) return <Text key={i} style={{ fontFamily: 'monospace', backgroundColor: me ? 'rgba(255,255,255,.18)' : CC.tealSoft }}>{p.slice(1, -1)}</Text>;
      if (/^\|\|[^|]+\|\|$/.test(p)) return shown[i + p] ? <Text key={i}>{p.slice(2, -2)}</Text> : <Text key={i} accessibilityRole="button" onPress={() => setShown(s => ({ ...s, [i + p]: true }))} style={{ fontSize: vfs(13) * scale, backgroundColor: me ? '#fff' : CC.ink, color: me ? '#0B1F24' : CC.surface }}>{` ${$t("app.chat.smart.hidden_words", "Hidden words")} `}</Text>;   // the words aren't there until they're asked for: nothing can read them out or copy them
      if (/^@[a-z0-9._]{3,20}$/i.test(p)) return <Text key={i} accessibilityRole="link" {...linkKey(() => onMention?.(p))} onPress={() => onMention?.(p)} style={{ fontWeight: '700', color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{p}</Text>;
      return <Text key={i}><MojiInline s={p} size={Math.round(19 * scale)} side="hush" /></Text>;
    })}</Text>
  );
}

// ---------- token cards ----------
export type Token = { t: 'mystery'; text: string } | { t: 'timer'; at: number; label: string } | { t: 'place'; lat: number; lng: number; name: string } | { t: 'way'; from: Goal; to: Goal } | { t: 'id'; handle: string; name: string } | EngineCard;
export function parseToken(text: string): Token | null {
  let m = /^\[\[mystery:([\s\S]{1,500})\]\]$/.exec(text); if (m) return { t: 'mystery', text: m[1] };
  m = /^\[\[timer:(\d{10,14})\|([^\]]{0,60})\]\]$/.exec(text); if (m) return { t: 'timer', at: Number(m[1]), label: m[2] };
  m = /^\[\[place:(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)\|([^\]]{0,80})\]\]$/.exec(text); if (m) return { t: 'place', lat: Number(m[1]), lng: Number(m[2]), name: m[3] };
  m = /^\[\[way:(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)\|([^\]|]{0,80})\|([^\]|]{0,80})\]\]$/.exec(text); if (m) return { t: 'way', from: { lat: Number(m[1]), lng: Number(m[2]), name: m[5] }, to: { lat: Number(m[3]), lng: Number(m[4]), name: m[6] } };
  m = /^\[\[id:(@[a-z0-9._]{3,20})\|([^\]]{0,40})\]\]$/i.exec(text); if (m) return { t: 'id', handle: m[1], name: m[2] };
  return parseEngine(text);      // touch, bouncing stickers, a beat, a kolam, a game (engines26)
}
export const tok = {
  mystery: (text: string) => `[[mystery:${text}]]`, timer: (at: number, label: string) => `[[timer:${at}|${label.replace(/[\]|]/g, '')}]]`,
  way: (a: Goal, b: Goal) => `[[way:${a.lat.toFixed(4)},${a.lng.toFixed(4)},${b.lat.toFixed(4)},${b.lng.toFixed(4)}|${(a.name ?? '').replace(/[\]|]/g, '').slice(0, 80)}|${(b.name ?? '').replace(/[\]|]/g, '').slice(0, 80)}]]`,
  place: (lat: number, lng: number, name: string) => `[[place:${lat.toFixed(4)},${lng.toFixed(4)}|${name.replace(/[\]|]/g, '')}]]`, id: (handle: string, name: string) => `[[id:${handle}|${name.replace(/[\]|]/g, '')}]]`,
};
/** R154: what is near a place somebody sent. Asked only on a tap, and only about the area (about 1 km): the exact point stays in the chat. */
function NearPlace({ p, color }: { p: { lat: number; lng: number; name: string }; color: string }) {
  const on = useTravelOn('travel', 'hush'); if (!on) return null;
  return <Pressable onPress={() => openRoute('TravelPlace', { name: p.name || 'Place', lat: Math.round(p.lat * 100) / 100, lng: Math.round(p.lng * 100) / 100 })} accessibilityRole="button" style={{ minHeight: 40, justifyContent: 'center' }}><Text style={{ color, fontWeight: '700' }}>{$t("app.chat.smart.what_s_near", "What’s near")}</Text></Pressable>;
}
/** A way from one place to another: a tap opens VibeMap when that is on for this person, else the phone's own map. */
function WayCard({ tk, me }: { tk: { from: Goal; to: Goal }; me: boolean }) {
  const own = useTravelOn('travelMap', 'hush'), fg = me ? '#fff' : CC.ink, soft = me ? 'rgba(255,255,255,.8)' : CC.inkSoft;
  const go = () => (own ? openRoute('CityMap', { side: 'hush', lat: tk.to.lat, lng: tk.to.lng, routeTo: tk.to }) : openMapApp(tk.to, 'phone'));
  return <Pressable onPress={go} accessibilityRole="button" style={{ minWidth: 200, flexDirection: 'row', gap: 10, alignItems: 'center' }}>
    <View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: me ? 'rgba(255,255,255,.18)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="pin" size={20} color={me ? '#fff' : CC.teal} /></View>
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: fg }}>{$t("app.chat.smart.way", "The way")}</Text><Text style={{ color: soft }}>{$t("app.chat.smart.way_from", "From {p}").replace('{p}', tk.from.name ?? '')}</Text><Text style={{ color: soft }}>{$t("app.chat.smart.way_to", "To {p}").replace('{p}', tk.to.name ?? '')}</Text>
      <Text style={{ color: me ? CC.sun : CC.teal, fontWeight: '700', fontSize: vfs(12) }}>{$t("app.chat.smart.way_open", "Show me the way")}</Text></View></Pressable>;
}
function Countdown({ at }: { at: number }) {
  const [now, setNow] = useState(Date.now()); useEffect(() => { const i = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(i); }, []);
  const d = Math.max(0, at - now); const h = Math.floor(d / 3600000), m = Math.floor((d % 3600000) / 60000), s = Math.floor((d % 60000) / 1000);
  return <Text style={{ fontSize: vfs(26), fontWeight: '700', fontVariant: ['tabular-nums'], color: CC.ink }}>{d ? `${h}h ${String(m).padStart(2, '0')}m ${String(s).padStart(2, '0')}s` : "It's time!"}</Text>;
}
export function TokenCard({ tk, me, onOpenId, fresh, convId }: { tk: Token; me: boolean; onOpenId?: (h: string) => void; /** it came a moment ago: it may move by itself once */ fresh?: boolean; convId?: string }) {
  const [open, setOpen] = useState(false); const fg = me ? '#fff' : CC.ink; const soft = me ? 'rgba(255,255,255,.8)' : CC.inkSoft;
  if (tk.t === 'touch' || tk.t === 'bounce' || tk.t === 'beat' || tk.t === 'kolam' || tk.t === 'game' || tk.t === 'deck' || tk.t === 'swara' || tk.t === 'relay' || tk.t === 'line') return <EngineCardView tk={tk} me={me} fresh={fresh} convId={convId} />;
  if (tk.t === 'mystery') return (
    <Pressable onPress={() => setOpen(true)} style={{ minWidth: 200 }} accessibilityRole="button" accessibilityLabel={$t("app.chat.smart.reveal_mystery_drop", "Reveal Mystery Drop")}>
      <Text style={{ fontWeight: '700', color: fg }}>{$t("app.chat.smart.mystery_drop", "Mystery Drop")}</Text>
      <Ev motionKey="hush.mystery_drop" kind="pop" trigger={open}><Text style={{ color: open ? fg : soft, marginTop: 4, fontSize: vfs(15) }}>{open ? tk.text : 'Tap to reveal'}</Text></Ev>
    </Pressable>);
  if (tk.t === 'timer') return <View style={{ minWidth: 200 }}><Text style={{ fontWeight: '700', color: fg }}>{$t("app.chat.smart.together_timer", "Together Timer ·")} {tk.label}</Text><Ev motionKey="hush.together_timer" kind="pop"><View style={{ marginTop: 4 }}><Text style={{ color: fg }}><Countdown at={tk.at} /></Text></View></Ev><Text style={{ color: soft, fontSize: vfs(11) }}>{dateTime(tk.at, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</Text></View>;
  if (tk.t === 'way') return <><WayCard tk={tk} me={me} /><LiftThere to={tk.to} from={tk.from} color={me ? '#fff' : CC.teal} /></>;
  if (tk.t === 'place') return (<>
    <Pressable onPress={() => Linking.openURL(`https://www.google.com/maps/search/?api=1&query=${tk.lat},${tk.lng}`)} style={{ minWidth: 200, flexDirection: 'row', gap: 10, alignItems: 'center' }} accessibilityRole="link">
      <Ev motionKey="hush.location_message" kind="pop"><View style={{ width: 40, height: 40, borderRadius: 12, backgroundColor: me ? 'rgba(255,255,255,.18)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="globe" size={20} color={me ? '#fff' : CC.teal} /></View></Ev>
      <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: fg }}>{$t("app.chat.smart.place_drop", "Place Drop")}</Text>{areaName(tk.name) ? <Text style={{ color: soft }} numberOfLines={1}>{areaName(tk.name)}</Text> : null}<Text style={{ color: me ? CC.sun : CC.teal, fontWeight: '700', fontSize: vfs(12) }}>{$t("app.chat.smart.open_in_maps", "Open in maps →")}</Text></View>
    </Pressable>
      <NearPlace p={tk} color={me ? '#fff' : CC.teal} /><LiftThere to={tk} color={me ? '#fff' : CC.teal} /></>);
  return (
    <Pressable onPress={() => onOpenId?.(tk.handle)} style={{ minWidth: 200, flexDirection: 'row', gap: 10, alignItems: 'center' }} accessibilityRole="button">
      <View style={{ width: 40, height: 40, borderRadius: 14, backgroundColor: me ? 'rgba(255,255,255,.18)' : CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><ChatIcon name="qr" size={20} color={me ? '#fff' : CC.teal} /></View>
      <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: fg }}>{tk.name}</Text><Text style={{ color: soft }}>{tk.handle} · tap to say hi</Text></View>
    </Pressable>);
}

// ---------- slash commands ----------
export const SLASH = [
  { cmd: '/poll', hint: '/poll Question? | A | B' }, { cmd: '/decide', hint: '/decide Pizza tonight?' }, { cmd: '/mystery', hint: '/mystery your secret text' },
  { cmd: '/timer', hint: '/timer 30m Movie starts' }, { cmd: '/later', hint: '/later 2h your message' }, { cmd: '/shrug', hint: '/shrug' }, { cmd: '/me', hint: '/me is typing a novel' },
];
export type SlashResult = { kind: 'text'; text: string; sendAt?: number } | { kind: 'poll'; q: string; options: string[] } | null;
const dur = (s: string) => { const m = /^(\d+)(m|h|d)$/.exec(s); if (!m) return null; return Number(m[1]) * (m[2] === 'm' ? 60_000 : m[2] === 'h' ? 3_600_000 : 86_400_000); };
export function runSlash(input: string, myName: string): SlashResult {
  const [cmd, ...rest] = input.trim().split(/\s+/); const arg = rest.join(' ');
  switch (cmd) {
    case '/poll': { const [q, ...opts] = arg.split('|').map(x => x.trim()).filter(Boolean); return q && opts.length >= 2 ? { kind: 'poll', q, options: opts.slice(0, 4) } : null; }
    case '/decide': return arg ? { kind: 'poll', q: arg, options: ['Yes', 'No'] } : null;
    case '/mystery': return arg ? { kind: 'text', text: tok.mystery(arg) } : null;
    case '/timer': { const d = dur(rest[0] ?? ''); return d ? { kind: 'text', text: tok.timer(Date.now() + d, rest.slice(1).join(' ') || 'Countdown') } : null; }
    case '/later': { const d = dur(rest[0] ?? ''); return d && rest.length > 1 ? { kind: 'text', text: rest.slice(1).join(' '), sendAt: Date.now() + d } : null; }
    case '/shrug': return { kind: 'text', text: '¯\\_(ツ)_/¯' };
    case '/me': return arg ? { kind: 'text', text: `_${myName} ${arg}_` } : null;
    default: return null;
  }
}

// ---------- smart replies (on-device keyword rules, no AI, nothing leaves the phone) ----------
const RULES: [RegExp, string[]][] = [
  [/\b(thanks|thank you|thx|ty)\b/i, ['Anytime!', 'Ofc', 'Happy to help']], [/\?$/, ['Yes!', 'Not sure', 'Let me check']],
  [/\b(hi|hey|hello|yo|sup)\b/i, ['Hey!', "What's up?", 'Yo']], [/\b(sorry|my bad)\b/i, ['All good', 'No worries']],
  [/\b(congrats|won|got the|passed)\b/i, ['Congrats!!', 'So proud', "Let's celebrate"]], [/\b(meet|tonight|tomorrow|saturday|sunday|plan)\b/i, ["I'm in", 'What time?', "Can't make it"]],
  [/\b(lol|haha|lmao|dead)\b/i, ['Hahaha', 'Stop', "I'm crying"]], [/\b(ok|okay|cool)\b/i, ['Cool cool', 'Bet', 'Done']],
];
/** Curated #089: the person's own off choice counts whatever the admin's switch for showing the choice says. */
export const suggestOn = (admin: boolean, mine: boolean | undefined) => admin && mine !== false;
export const smartReplies = (last?: string) => { if (!last) return []; for (const [re, rs] of RULES) if (re.test(last)) return rs; return []; };

// ---------- local prefs: quick replies, archived & unread chats ----------
type Prefs = { quick: string[]; archived: string[]; unread: string[]; noSort?: string[]; setSort: (id: string, on: boolean) => void; smartFolders?: boolean; setSmartFolders: (on: boolean) => void; suggest?: boolean; setSuggest: (on: boolean) => void; fxPlay?: boolean; setFxPlay: (on: boolean) => void; typingScript?: string | null; setTypingScript: (k: string | null) => void; addQuick: (t: string) => void; removeQuick: (t: string) => void; toggleArchive: (id: string) => void; toggleUnread: (id: string, on?: boolean) => void };
export const useChatPrefs = create<Prefs>()(persist((set) => ({
  quick: ['On my way', 'Call you in 5', 'Can we talk later?', 'Love this'], archived: [], unread: [], noSort: [], setSort: (id, on) => set(s => { const rest = (s.noSort ?? []).filter(x => x !== id); return { noSort: on ? rest : [...rest, id] }; }), smartFolders: true, setSmartFolders: on => set({ smartFolders: on }), suggest: true, setSuggest: on => set({ suggest: on }), fxPlay: true, setFxPlay: on => set({ fxPlay: on }), typingScript: null, setTypingScript: k => set({ typingScript: k }),
  addQuick: t => set(s => ({ quick: Array.from(new Set([t, ...s.quick])).slice(0, 12) })), removeQuick: t => set(s => ({ quick: s.quick.filter(x => x !== t) })),
  toggleArchive: id => set(s => ({ archived: s.archived.includes(id) ? s.archived.filter(x => x !== id) : [...s.archived, id] })),
  toggleUnread: (id, on) => set(s => { const has = s.unread.includes(id); const want = on ?? !has; return { unread: want ? Array.from(new Set([...s.unread, id])) : s.unread.filter(x => x !== id) }; }),
}), { name: 'vibeloop-chat-prefs', storage: createJSONStorage(() => AsyncStorage) }));

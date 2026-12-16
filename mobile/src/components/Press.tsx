// react-native's Pressable and TouchableOpacity for every screen (scripts/babel-press.js puts it in place): a button the admin switched off isn't drawn.
import React, { forwardRef, isValidElement, useContext } from 'react';
import { Pressable as P, TouchableOpacity as TO } from 'react-native';
import { NavigationRouteContext } from '@react-navigation/native';
import { useConfig } from '../lib/config';
import { buttonOff } from '../lib/buttons';
import { canonicalTab } from '../lib/tabNames';

/** The button's words: its label for screen readers, else the first words inside it. */
const words = (n: React.ReactNode, deep = 0): string | undefined => {
  if (typeof n === 'string') return n.trim() || undefined; if (deep > 4) return undefined;
  if (Array.isArray(n)) { for (const x of n) { const w = words(x, deep + 1); if (w) return w; } return undefined; }
  return isValidElement(n) ? words((n.props as any).s ?? (n.props as any).children, deep + 1) : undefined; };
const CHOICE = new Set(['switch', 'checkbox', 'radio', 'tab']);   // a person's own choice, not a way in
const guard = (Base: any) => forwardRef<any, any>(function Press(p, ref) {
  const cfg = useConfig(s => s.cfg.buttons); const screen = canonicalTab(useContext(NavigationRouteContext)?.name ?? null) ?? undefined;
  if (cfg && !CHOICE.has(p.accessibilityRole) && buttonOff(cfg, screen, p.accessibilityLabel ?? words(typeof p.children === 'function' ? null : p.children))) return null;
  return <Base {...p} ref={ref} />;
});
export const Pressable = guard(P), TouchableOpacity = guard(TO);

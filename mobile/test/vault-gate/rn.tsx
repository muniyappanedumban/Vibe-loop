// @ts-nocheck
import React from 'react';
const css = (s: any): any => Object.assign({}, ...(Array.isArray(s) ? s.flat(9) : [s]).filter((x: any) => x && typeof x === 'object'));
export const View = ({ ref, style, children, accessibilityElementsHidden, importantForAccessibility, pointerEvents, ...p }: any) => <div ref={ref} data-hidden={accessibilityElementsHidden ? importantForAccessibility : undefined} style={{ opacity: css(style).opacity, pointerEvents }} aria-hidden={p['aria-hidden']}>{children}</div>;
export const Text = ({ children }: any) => <span>{children}</span>; export const Pressable = ({ children, onPress, accessibilityLabel }: any) => <button aria-label={accessibilityLabel} onClick={onPress}>{children}</button>;
export const StyleSheet = { create: (x: any) => x, absoluteFill: {} }; export const Platform = { OS: 'ios' };
export const dismissed = { n: 0 }; export const Keyboard = { dismiss: () => { dismissed.n++; } };
const subs: any[] = []; export const AppState = { addEventListener: (_: string, f: any) => { subs.push(f); return { remove() {} }; }, emit: (s: string) => subs.forEach(f => f(s)) };
export const backs: any[] = []; export const BackHandler = { addEventListener: (_: string, f: any) => { backs.push(f); return { remove: () => backs.splice(backs.indexOf(f), 1) }; } };

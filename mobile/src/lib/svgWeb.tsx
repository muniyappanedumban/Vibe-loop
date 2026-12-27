// react-native-svg for the web build (metro.config.js puts this file in its place there; phones never see it): the same parts, with the names inside
// each drawing kept apart (svgScope.ts says why). A drawing inside another keeps the outer one's names, because it may use them.
import React, { createContext, forwardRef, useContext, useId, useMemo } from 'react';
import * as Real from 'react-native-svg';
import { scoped } from './svgScope';

const Scope = createContext('');
const part = (name: string, names = false) => { const P: any = (Real as any)[name]; const W: any = forwardRef<any, any>((p, ref) => <P {...scoped(p, useContext(Scope), names)} ref={ref} />); W.displayName = name; return W; };
export const Svg: any = forwardRef<any, any>(({ children, ...p }, ref) => {
  const outer = useContext(Scope), own = useId(), scope = useMemo(() => outer || `s${own.replace(/[^a-zA-Z0-9]/g, '')}-`, [outer, own]); const P: any = (Real as any).Svg;
  return <Scope.Provider value={scope}><P {...scoped(p, scope, false)} ref={ref}>{children}</P></Scope.Provider>;
});
Svg.displayName = 'Svg';
export default Svg;
export * from 'react-native-svg';
export const Circle = part('Circle'), Ellipse = part('Ellipse'), G = part('G', true), Image = part('Image'), Line = part('Line'), Path = part('Path', true), Polygon = part('Polygon'), Polyline = part('Polyline'), Rect = part('Rect'),
  Text = part('Text'), TSpan = part('TSpan'), TextPath = part('TextPath'), Use = part('Use'), ClipPath = part('ClipPath', true), LinearGradient = part('LinearGradient', true), RadialGradient = part('RadialGradient', true),
  Mask = part('Mask', true), Pattern = part('Pattern', true), Marker = part('Marker', true), Symbol = part('Symbol', true), Filter = part('Filter', true), ForeignObject = part('ForeignObject');

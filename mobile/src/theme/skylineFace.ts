// R190 conform (13 Dec): which Skyline face a text takes when it names none. No imports: tested as it is.
/** The family for a text that named none: Manrope from 800 up (the preview's headings), the bold face for 600 and 700, else the text face.
 *  On phones each face is its own file, so the weight is then set back to normal: the phone must not thicken a face that is already bold. */
export function skyFaceFor(weight: unknown, os: string, haveBold = false): { fontFamily: string; fontWeight?: 'normal' } {
  const w = weight === 'bold' ? 700 : Number(weight) || 400;
  if (os === 'web') return { fontFamily: w >= 800 ? "'Manrope', sans-serif" : "'Plus Jakarta Sans', sans-serif" };
  if (w >= 800) return { fontFamily: 'Manrope', fontWeight: 'normal' };
  return w >= 600 && haveBold ? { fontFamily: 'PlusJakartaSans-Bold', fontWeight: 'normal' } : { fontFamily: 'PlusJakartaSans' };
}

const OURS = new WeakMap<object, any>();   // the props we changed -> the props as written
/** Wraps the function that makes every element so that a Text or text box that names no font gets Skyline's. A text that names its own
 *  font (the kit, an icon font, a font the person picked) is passed through untouched. A text INSIDE another text that sets no weight of its
 *  own is given back as written, so it keeps its parent's face (a coloured name inside a bold line stays bold). */
export function withSkyFont<F extends (...a: any[]) => any>(make: F, isText: (type: unknown) => boolean, flatten: (s: unknown) => any, os: string, haveBold: () => boolean = () => false): F {
  const inner = (c: any): any => {
    if (Array.isArray(c)) { let same = true; const out = c.map(x => { const y = inner(x); if (y !== x) same = false; return y; }); return same ? c : out; }
    const was = c && typeof c === 'object' && c.props ? OURS.get(c.props) : undefined;
    return was && (flatten(was.style) || {}).fontWeight == null ? (c.key == null ? make(c.type, was) : make(c.type, { ...was, key: c.key })) : c;   // the key goes in the props: jsx's third argument is a key (null would become "null"), createElement's is a child
  };
  return function (this: unknown, type: unknown, props: any, ...rest: unknown[]) {
    if (props && isText(type)) {
      if (props.children != null && typeof props.children === 'object') { const kids = inner(props.children); if (kids !== props.children) props = { ...props, children: kids }; }
      const f = flatten(props.style) || {};
      if (!f.fontFamily) { const mine = { ...props, style: [props.style, skyFaceFor(f.fontWeight, os, haveBold())] }; OURS.set(mine, props); props = mine; }
    }
    return make.call(this, type, props, ...rest);
  } as F;
}

// R190 conform (13 Dec): which Skyline face a text takes when it names none. No imports: tested as it is.
// The LoopVib letters (features.loopLetters, OFF): two files, text and bold, for every text that would wear Skyline's.
let anek = false;
export const ANEK_WEB = "'LoopVib Anek', 'Plus Jakarta Sans', sans-serif";
export const wearLetters = (on: boolean) => { anek = on; };
export const lettersOn = () => anek;
/** The family for a text that named none: Manrope from 800 up (the preview's headings), the bold face for 600 and 700, else the text face.
 *  On phones each face is its own file, so the weight is then set back to normal: the phone must not thicken a face that is already bold. */
export function skyFaceFor(weight: unknown, os: string, haveBold = false): { fontFamily: string; fontWeight?: 'normal' } {
  const w = weight === 'bold' ? 700 : Number(weight) || 400;
  if (anek) return os === 'web' ? { fontFamily: ANEK_WEB } : { fontFamily: w >= 600 ? 'Anek-Bold' : 'Anek', ...(w >= 600 ? { fontWeight: 'normal' as const } : {}) };
  if (os === 'web') return { fontFamily: w >= 800 ? "'Manrope', sans-serif" : "'Plus Jakarta Sans', sans-serif" };
  if (w >= 800) return { fontFamily: 'Manrope', fontWeight: 'normal' };
  return w >= 600 && haveBold ? { fontFamily: 'PlusJakartaSans-Bold', fontWeight: 'normal' } : { fontFamily: 'PlusJakartaSans' };
}

/** Android puts the empty room at the top of a font file above the first line. Our two faces have much more of it above than below, so every
 *  word without a line height of its own sat 1.4 to 1.9 px too low (at 14 px) in its button, tag, tab or beside its icon, on Android only
 *  (owner 26 Dec, "alignment issues"; measured from the font files in test/evenText.test.ts). A line height already places the words itself. */
export const evenFor = (style: any, os: string): { includeFontPadding: false } | null =>
  os === 'android' && style.lineHeight == null && style.includeFontPadding == null ? { includeFontPadding: false } : null;

const OURS = new WeakMap<object, any>();   // the props we changed -> the props as written
/** Wraps the function that makes every element so that a Text or text box that names no font gets Skyline's. A text that names its own
 *  font (the kit, an icon font, a font the person picked) keeps it. A text INSIDE another text that sets no weight of its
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
      const f = flatten(props.style) || {}, even = evenFor(f, os);
      if (!f.fontFamily || even) { const mine = { ...props, style: [props.style, f.fontFamily ? null : skyFaceFor(f.fontWeight, os, haveBold()), even] }; OURS.set(mine, props); props = mine; }
    }
    return make.call(this, type, props, ...rest);
  } as F;
}

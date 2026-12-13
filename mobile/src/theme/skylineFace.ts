// R190 conform (13 Dec): which Skyline face a text takes when it names none. No imports: tested as it is.
/** The family for a text that named none: Manrope from 800 up (the preview's headings), the bold face for 600 and 700, else the text face.
 *  On phones each face is its own file, so the weight is then set back to normal: the phone must not thicken a face that is already bold. */
export function skyFaceFor(weight: unknown, os: string, haveBold = false): { fontFamily: string; fontWeight?: 'normal' } {
  const w = weight === 'bold' ? 700 : Number(weight) || 400;
  if (os === 'web') return { fontFamily: w >= 800 ? "'Manrope', sans-serif" : "'Plus Jakarta Sans', sans-serif" };
  if (w >= 800) return { fontFamily: 'Manrope', fontWeight: 'normal' };
  return w >= 600 && haveBold ? { fontFamily: 'PlusJakartaSans-Bold', fontWeight: 'normal' } : { fontFamily: 'PlusJakartaSans' };
}

/** Wraps the function that makes every element so that a Text or text box that names no font gets Skyline's. A text that names its own
 *  font (the kit, an icon font, a font the person picked) is passed through untouched. Returns the same function for anything else. */
export function withSkyFont<F extends (...a: any[]) => any>(make: F, isText: (type: unknown) => boolean, flatten: (s: unknown) => any, os: string, haveBold: () => boolean = () => false): F {
  return function (this: unknown, type: unknown, props: any, ...rest: unknown[]) {
    if (props && isText(type)) { const f = flatten(props.style) || {}; if (!f.fontFamily) props = { ...props, style: [props.style, skyFaceFor(f.fontWeight, os, haveBold())] }; }
    return make.call(this, type, props, ...rest);
  } as F;
}

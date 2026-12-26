// U22 (owner, 26 Dec): "Until 5 pm" is one sentence, and other languages put the time first ("5 बजे तक"). The text holds the place of
// the value: sayWith($t(key, 'Until {x}'), time). With two values {y} is the one that comes first in English: sayWith($t(key, '{y} of {x}'), total, done).
// A translation made before the text had a place for the value still works: the parts are joined in the old order.
type V = string | number | null | undefined;
export const sayWith = (text: string, x: V, y?: V): string => (text.includes('{x}')
  ? text.replace(/\{([xy])\}/g, (_, w) => String((w === 'x' ? x : y) ?? ''))
  : [y, text, x].filter(v => v !== undefined && v !== null && v !== '').join(' '));

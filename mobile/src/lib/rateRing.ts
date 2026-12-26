/** The next number after a tap on the rating ring: 1 to 5, then 1 again. Never back to 0: a rating of nothing can't be sent. */
export const nextRate = (v: number): number => (v >= 1 && v < 5 ? Math.floor(v) + 1 : 1);

/** What each round of a row of steps shows. The last step is a finished one as soon as it is reached. */
export const stepLook = (i: number, reached: number, n: number): 'done' | 'now' | 'later' => (i < reached || (i === reached && i === n - 1) ? 'done' : i === reached ? 'now' : 'later');

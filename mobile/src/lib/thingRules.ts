/** "2 people, 1 ball": each kind once with its number, in the order the server gave (surest first). */
export const counted = (keys: string[]): [string, number][] => [...new Set(keys)].map(k => [k, keys.filter(x => x === k).length]);

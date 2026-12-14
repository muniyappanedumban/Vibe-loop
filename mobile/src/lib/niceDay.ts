// Server day keys as people write them: 2026-12-12 -> 12 Dec 2026, 12-13 -> 13 Dec, 2026-12 -> Dec 2026. Anything else comes back unchanged.
const M = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const niceDay = (k: string, year = true): string => {
  let m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(k); if (m && M[+m[2] - 1]) return `${+m[3]} ${M[+m[2] - 1]}${year ? ` ${m[1]}` : ''}`;
  m = /^(\d{4})-(\d\d)$/.exec(k); if (m && M[+m[2] - 1]) return `${M[+m[2] - 1]} ${m[1]}`;
  m = /^(\d\d)-(\d\d)$/.exec(k); return m && M[+m[1] - 1] ? `${+m[2]} ${M[+m[1] - 1]}` : k;
};

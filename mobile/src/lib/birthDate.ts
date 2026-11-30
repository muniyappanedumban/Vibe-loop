/** Date of birth: asked once, kept by the server. What is typed is checked only for its form; who is old enough is the server's answer. */
export const birthProblem = (v: string): string | null => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v.trim()); if (!m) return 'Write it as YYYY-MM-DD, for example 1998-04-12';
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])); return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3] ? null : 'That date doesn’t exist';
};

/** Creator stories of the website as rows of a form and as the lines the server keeps (backend/app/site_look.py: one story on a line, "Name | story"). */
export const storyRows = (t: string | undefined): [string, string][] => (t ?? '').split('\n').filter(l => l !== '').map(l => { const i = l.indexOf('|'); return i < 0 ? [l.trim(), ''] : [l.slice(0, i).trim(), l.slice(i + 1).replace(/^ /, '')]; });
export const storyText = (rows: [string, string][]) => rows.map(([n, s]) => `${n.replace(/[|\n]/g, ' ')} | ${s.replace(/\|/g, '/').replace(/\s*\n\s*/g, ' ')}`).join('\n');

/* UX 43: "What changes" under every settings form, while something in it is changed and not saved: the field's own words, what it was, what it will be.
   Save stays one press. Mounted once in App; formWatch.ts finds the forms. */
import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { watchForms } from './formWatch';
import type { Row } from './formMemory';

const MOST = 20;
export function FormChanges() {
  const [open, setOpen] = useState<{ root: HTMLElement; box: HTMLElement; rows: Row[] }[]>([]);
  useEffect(() => {
    const boxes = new Map<HTMLElement, HTMLElement>();
    const stop = watchForms((root, rows) => {
      let box = boxes.get(root);
      if (!rows.length) { if (box) { boxes.delete(root); setOpen(o => o.filter(x => x.root !== root)); const b = box; setTimeout(() => b.remove(), 0); } return; }
      if (!box) { box = document.createElement('div'); box.className = 'livechanges'; root.append(box); boxes.set(root, box); }
      const b = box; setOpen(o => [...o.filter(x => x.root !== root), { root, box: b, rows }]);
    });
    return () => { stop(); boxes.forEach(b => b.remove()); };
  }, []);
  return <>{open.map(({ box, rows }, i) => createPortal(<details className="changes live" open={rows.length <= 3}>
    <summary>What changes: {rows.length} {rows.length === 1 ? 'setting' : 'settings'}. Not saved yet.</summary>
    <table><thead><tr><th>Setting</th><th>Was</th><th>Now</th></tr></thead><tbody>{rows.slice(0, MOST).map((r, j) => <tr key={j}><td>{r.label}</td><td className="muted">{r.was}</td><td><b>{r.now}</b></td></tr>)}</tbody></table>
    {rows.length > MOST ? <p className="small muted">And {rows.length - MOST} more.</p> : null}</details>, box, String(i)))}</>;
}

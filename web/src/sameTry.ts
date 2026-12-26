/** The same try sent twice is one draft: when the answer got lost, the next press sends the same key and the server gives the draft it already made.
 *  Changed words are a new try. `skip` names what changes by itself (the start is "now"). */
export function sameTry(rnd: () => number = Math.random, now: () => number = Date.now) {
  let last = { sig: '', key: '' };
  return <B extends object>(body: B, skip: string[] = []): B & { key: string } => {
    const sig = JSON.stringify(Object.entries(body).filter(([k]) => !skip.includes(k)));
    if (sig !== last.sig) last = { sig, key: `t${now().toString(36)}${rnd().toString(36).slice(2, 12).padEnd(8, '0')}` };
    return { ...body, key: last.key };
  };
}

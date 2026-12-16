// RAJI website helper (owner 16 Dec, sample 8; features.rjiSites, OFF). Pure rules, tested in test/rajiSites.test.ts.
export type Box = { name: string; value: string };
export const homeOf = (url: string): string => { const m = /^https:\/\/([a-z0-9.-]+)(?::443)?(?:[/?#]|$)/i.exec(url ?? ''); return m ? m[1].toLowerCase().replace(/\.$/, '').replace(/^www\./, '') : ''; };

/** May the window open this address? Only the one website, over https. A part inside the page (top false) may be any https address. */
export function mayOpen(url: string, host: string, top = true): boolean {
  if (url === 'about:blank') return true;
  if (!top) return /^https:\/\//i.test(url) || url.startsWith('about:');
  return !!host && homeOf(url) === host;
}

const safe = (x: unknown) => JSON.stringify(x).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
/** The one script that runs on the page: types the agreed words into the named boxes and says how many. It presses nothing, sends nothing and reads nothing back. */
export function fillScript(host: string, boxes: Box[]): string {
  return `(function(){try{
if(location.protocol!=='https:'||location.hostname.toLowerCase().replace(/^www\\./,'')!==${safe(host)})return;
var b=${safe(boxes)},ok={text:1,email:1,tel:1,number:1,date:1,search:1,url:1,textarea:1},n=0;
b.forEach(function(x){var all=document.getElementsByName(x.name),e=null;
for(var i=0;i<all.length;i++){var c=all[i],a=(c.getAttribute('autocomplete')||'').toLowerCase();
if((c.tagName==='INPUT'||c.tagName==='TEXTAREA')&&ok[c.type]&&!c.disabled&&!c.readOnly&&c.offsetParent&&!/^(cc-|one-time|current-p|new-p)/.test(a)){e=c;break}}
if(!e)return;var p=e.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:HTMLInputElement.prototype;
Object.getOwnPropertyDescriptor(p,'value').set.call(e,x.value);e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));n++});
window.ReactNativeWebView.postMessage(JSON.stringify({filled:n}))}catch(_){window.ReactNativeWebView.postMessage('{"filled":0}')}})();true;`;
}
/** The page could write to us too: only a whole number from 0 to the number of agreed boxes counts. */
export function filledOf(msg: unknown, most: number): number | null {
  try { const n = JSON.parse(String(msg))?.filled; return Number.isInteger(n) && n >= 0 && n <= most ? n : null; } catch { return null; }
}

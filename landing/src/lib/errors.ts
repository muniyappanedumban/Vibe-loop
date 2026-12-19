// A fault on the website reaches the team's error desk (Admin, Vitals). The address without its question part, the fault and its place in the code; nothing about the visitor. Five a visit at most.
export function watchErrors(api: string): void {
  let left = 5;
  const tell = (e: unknown) => {
    if (left-- <= 0) return; const err = e instanceof Error ? e : new Error(String(e));
    void fetch(`${api}/client-errors`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ source: 'website', message: `${err.name}: ${err.message}`.slice(0, 2000), stack: (err.stack ?? '').slice(0, 20000), route: location.pathname.slice(0, 200), platform: 'web' }) }).catch(() => {});
  };
  window.addEventListener('error', ev => { if (ev.error) tell(ev.error); });
  window.addEventListener('unhandledrejection', ev => tell(ev.reason));
}

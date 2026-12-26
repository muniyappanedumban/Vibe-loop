import { Component, type ReactNode } from 'react';
import { isGone, loadAgain } from './brokenPage';

/** One part that breaks never leaves an empty white page: the menu stays and the page says what to do. A page whose file is gone after a release loads the new
 *  version by itself. at: where the person is; going somewhere else always starts clean. */
export class PageGuard extends Component<{ at?: string; children: ReactNode }, { error: unknown; at?: string }> {
  state = { error: null as unknown, at: this.props.at };
  static getDerivedStateFromProps(p: { at?: string }, s: { at?: string }) { return p.at !== s.at ? { at: p.at, error: null } : null; }
  static getDerivedStateFromError(error: unknown) { return { error: error || new Error('unknown') }; }
  componentDidCatch(error: unknown) { if (isGone(error)) void loadAgain(); else reportError(error); }      // main.tsx tells the server
  render() {
    const { error } = this.state; if (!error) return this.props.children;
    const gone = isGone(error);
    return <section className="page narrow" role="alert"><h1>{gone ? 'This page did not load' : 'This page stopped'}</h1>
      <p className="muted">{gone ? 'LoopVib was updated while you had it open, or the connection broke. Load it again to go on.' : 'Something on it went wrong. The other pages work, and everything you saved is safe.'}</p>
      <p><button className="btn" onClick={() => { if (gone) location.reload(); else this.setState({ error: null }); }}>{gone ? 'Load again' : 'Open the page again'}</button>{gone ? null : <> <a className="btn btn--link" href="#/">Go to Overview</a></>}</p></section>;
  }
}
